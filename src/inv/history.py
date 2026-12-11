"""Long-window SPY total-return study with immutable local inputs."""

import argparse
import io
import json
import re
import subprocess
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

import exchange_calendars as xc
import httpx
import numpy as np
import pandas as pd
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from inv.experiment import HOLDS, START, digest, download, encode, prices, save

ROOT = Path(".research/history")


def urls(end):
    until = int((pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)).timestamp())
    return {
        "SPY": "https://query1.finance.yahoo.com/v8/finance/chart/SPY?"
        f"period1=946684800&period2={until}&interval=1d&events=div%2Csplits",
        **{
            s: f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{s}_History.csv"
            for s in ("SPX", "VIX")
        },
    }


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(max=5),
    retry=retry_if_exception_type(httpx.HTTPError),
    reraise=True,
)
def fetch(url):
    return (
        httpx.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; InvestmentResearch/1.0)"},
            timeout=35,
            follow_redirects=True,
        )
        .raise_for_status()
        .content
    )


def valid(s, days):
    if s.index.has_duplicates or s.index.hasnans:
        raise ValueError("duplicate or missing timestamps")
    aligned = s.reindex(days)
    if not aligned.between(0, np.inf, inclusive="neither").all():
        raise ValueError("missing or invalid session")
    return aligned


def spy(raw, days):
    r = json.loads(raw)["chart"]["result"][0]
    meta = r["meta"]
    if (meta["symbol"], meta["dataGranularity"], meta["currency"]) != ("SPY", "1d", "USD"):
        raise ValueError("unexpected instrument")

    def dates(ts):
        return (
            pd.to_datetime(ts, unit="s", utc=True)
            .tz_convert("America/New_York")
            .tz_localize(None)
            .normalize()
        )

    index = dates(r["timestamp"])
    if not index.equals(days):
        raise ValueError("SPY calendar mismatch")
    series = r["indicators"]
    close = valid(pd.Series(series["quote"][0]["close"], index=index), days)
    adj = valid(pd.Series(series["adjclose"][0]["adjclose"], index=index), days)
    events = r["events"]
    if events.get("splits"):
        raise ValueError("unsupported split requires review")
    divs = list(events["dividends"].values())
    dividends = pd.Series([e["amount"] for e in divs], index=dates([e["date"] for e in divs]))
    if dividends.empty or not dividends.index.isin(days).all() or not (dividends > 0).all():
        raise ValueError("invalid dividend history")
    expected = close / (close.shift() - dividends.reindex(days, fill_value=0)) - 1
    if not np.allclose(adj.pct_change().iloc[1:], expected.iloc[1:], rtol=0, atol=0.00001):
        raise ValueError("adjustment mismatch")
    # Construct a stable reinvested series. Vendor adjustment rounding varies across requests.
    # Reinvest distributions at the ex-date close with fractional shares.
    gross = (close + dividends.reindex(days, fill_value=0)) / close.shift()
    growth = gross.fillna(1).cumprod()
    return valid(growth, days), len(divs)


def market(raw, end):
    days = xc.get_calendar("XNYS", start="2000-01-01", end=end).sessions
    f = pd.DataFrame(index=days)
    f["adj"], count = spy(raw["SPY"], days)
    audit = {"dividends": count, "sessions": len(days)}
    for name, column in [("SPX", "SPX"), ("VIX", "CLOSE")]:
        data = pd.read_csv(io.BytesIO(raw[name]))
        dates = pd.DatetimeIndex(pd.to_datetime(data.DATE, format="%m/%d/%Y"))
        f[name] = valid(data[column].set_axis(dates), days)
        audit[name + "_excluded"] = len(
            dates[(dates >= days[0]) & (dates <= days[-1])].difference(days)
        )
    reference = prices(raw, end)
    for key, col in [("SPX", "close"), ("VIX", "vix")]:
        delta = (f.loc[reference.index, key] - reference[col]).abs()
        audit[key + "_max_difference"] = round(float(delta.max()), 6)
        if delta.max() > 0.100001:
            raise ValueError(key + " disagreement since " + START)
    audit["cross_checked"] = len(reference)
    audit["data"] = digest(f.to_csv().encode())
    return f, audit


def stats(nav):
    values = np.r_[1000.0, nav]
    returns = values[1:] / values[:-1] - 1
    downside = np.sqrt(np.mean(np.minimum(returns, 0) ** 2))
    cagr = (nav[-1] / 1000) ** (252 / len(nav)) - 1
    drawdown = (values / np.maximum.accumulate(values) - 1).min()
    return {
        "sortino_zero": round(float(returns.mean() / downside * np.sqrt(252)), 4)
        if downside
        else None,
        "calmar": round(float(cagr / -drawdown), 4) if drawdown else None,
        "nav": round(float(nav[-1]), 2),
        "cagr": round(float(cagr), 6),
        "max_drawdown": round(float(drawdown), 6),
        "sharpe_zero": round(float(returns.mean() / returns.std(ddof=1) * np.sqrt(252)), 4)
        if returns.std(ddof=1) > 0
        else None,
    }


def portfolio(adj, signals, hold, bps):
    cost = bps / 10000
    cash, units, exit_at = 1000.0, 0.0, None
    curve = []
    exposure = 0
    entry = 0.0
    closed = []
    fills = []
    for i in range(75, len(adj)):
        if units and i == exit_at:
            cash, units = units * adj[i] * (1 - cost), 0.0
            closed.append(cash - entry)
            fills.append([i, "sell"])
        elif not units and signals[i - 1]:
            entry = cash
            units, cash = cash / (adj[i] * (1 + cost)), 0.0
            exit_at = i + hold
            fills.append([i, "buy"])
        exposure += int(units > 0)
        curve.append(cash + units * adj[i] * (1 - cost))
    gains = sum(x for x in closed if x > 0)
    losses = -sum(x for x in closed if x < 0)
    return {
        **stats(curve),
        "exposure": round(exposure / len(curve), 6),
        "closed": len(closed),
        "win_rate": round(sum(x > 0 for x in closed) / len(closed), 6) if closed else None,
        "profit_factor": round(float(gains / losses), 4) if losses else None,
        "fills": len(fills),
        "trajectory": digest(encode([curve, fills])),
    }


def study(raw, end):
    f, audit = market(raw, end)
    signal = ((f.SPX <= f.SPX.rolling(75).max() * 0.9) & (f.VIX > 30)).to_numpy()
    adj = f.adj.to_numpy()
    results = {}
    for cost in (0, 10, 25):
        results[str(cost)] = {
            name: portfolio(adj, signal, hold, cost) for name, hold in HOLDS.items()
        }
        results[str(cost)]["benchmark"] = portfolio(adj, np.ones(len(adj), bool), len(adj), cost)
    windows = {}
    for year in (2000, 2010, 2020):
        start = max(75, int(f.index.searchsorted(pd.Timestamp(year, 1, 1))))
        stop = int(f.index.searchsorted(pd.Timestamp(year + 10, 1, 1)))
        segment = adj[start - 75 : stop]
        flags = signal[start - 75 : stop]
        windows[str(year)] = {
            name: portfolio(segment, flags, hold, 10) for name, hold in HOLDS.items()
        }
        windows[str(year)]["benchmark"] = portfolio(
            segment, np.ones(len(segment), bool), len(segment), 10
        )
    return {"audit": audit, "per_side_bps": results, "independent_windows": windows}


def run(end, replay=None, root=ROOT):
    key = uuid.uuid4().hex
    record = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "engine": digest(Path(__file__).read_bytes()),
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "sources": {},
    }
    stage = "manifest"
    path = root / "runs" / (key + ".json")
    try:
        if replay:
            original = json.loads(replay.read_bytes())
            if original["engine"] != record["engine"]:
                raise ValueError("restore original engine before replay")
            end = original["end"]
            record["replay"] = replay.name
        if date.fromisoformat(end) < date(2020, 6, 30):
            raise ValueError("need overlap with FRED starting in 2020")
        record.update(end=end, urls=urls(end))
        raw = {}
        for stage in [*urls(end), "SP500", "VIXCLS"]:
            if replay:
                sha = original["sources"][stage]
                if not re.fullmatch("[0-9a-f]{64}", sha):
                    raise ValueError("invalid snapshot id")
                data = (root / "raw" / sha).read_bytes()
                if digest(data) != sha:
                    raise ValueError("snapshot corrupt")
            else:
                data = fetch(urls(end)[stage]) if stage in urls(end) else download(stage)
                save(root / "raw" / digest(data), data)
            raw[stage] = data
            record["sources"][stage] = digest(data)
        stage = "audit and simulation"
        result = study(raw, end)
        if replay and result != original["result"]:
            raise ValueError("replay mismatch")
        record["result"] = result
    except Exception as exc:
        record["failure"] = [stage, type(exc).__name__]
        raise
    finally:
        save(path, encode(record))
        print(path)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--end")
    group.add_argument("--replay", type=Path)
    args = parser.parse_args()
    path = run(args.end, args.replay)
    if not args.replay:
        run(None, path)
    print(encode(json.loads(path.read_bytes())["result"]).decode())
