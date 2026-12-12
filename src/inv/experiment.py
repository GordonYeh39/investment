"""EXP-002: daily index proxy, no account or execution interfaces."""

import argparse
import hashlib
import io
import json
import subprocess
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import exchange_calendars as xc
import httpx
import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

START = "2020-01-02"
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
COST = (2 + 8) / 10000  # half spread and slippage, each side
HOLDS = {"combined-v1": 5, "combined-v2": 20}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, indent=2).encode()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp-" + uuid.uuid4().hex)
    tmp.write_bytes(data)
    tmp.replace(path)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(max=4),
    retry=retry_if_exception_type(httpx.HTTPError),
    reraise=True,
)
def download(series):
    return httpx.get(URL + series, timeout=25, follow_redirects=True).raise_for_status().content


def sessions(end):
    return xc.get_calendar("XNYS", start=START, end=end).sessions


def prices(raw, end):
    days = sessions(end)
    frame = pd.DataFrame(index=days)
    for series, column in [("SP500", "close"), ("VIXCLS", "vix")]:
        f = pd.read_csv(io.BytesIO(raw[series]))
        dates = pd.to_datetime(f.observation_date, format="%Y-%m-%d", errors="raise")
        if dates.isna().any() or dates.duplicated().any():
            raise ValueError("invalid dates " + series)
        values = pd.to_numeric(f[series], errors="raise").set_axis(dates)
        if series == "SP500" and len(
            values.loc[dates.between(START, end).values].dropna().index.difference(days)
        ):
            raise ValueError("unexpected index session")
        # CBOE publishes some US equity holidays. Only XNYS closes are signals.
        frame[column] = values.reindex(days)
        bad = ~frame[column].between(0, float("inf"), inclusive="neither")
        if bad.any():
            raise ValueError(f"{series} missing or invalid {days[bad][0].date()}")
    if len(frame) < 76:
        raise ValueError("insufficient history")
    return frame


def simulate(frame, version, anchor=None):
    hold = HOLDS[version]
    close = frame.close.to_numpy()
    flags = ((frame.close <= frame.close.rolling(75).max() * 0.90) & (frame.vix > 30)).to_numpy()
    dates = frame.index.strftime("%Y-%m-%d")
    cash, units, benchmark = 1000.0, 0.0, 1000.0
    peak, worst, exit_at = cash, 0.0, None
    trades, curve = [], []
    for i in range(75, len(frame)):
        if anchor and dates[i] <= anchor:
            continue
        if not curve:
            benchmark = benchmark / (1 + COST) / close[i]
        if units and i == exit_at:
            cash, units = units * close[i] * (1 - COST), 0.0
            trades.append([dates[i], "sell"])
        elif not units and flags[i - 1] and (not anchor or dates[i - 1] >= anchor):
            units, cash = cash / (1 + COST) / close[i], 0.0
            exit_at = i + hold
            trades.append([dates[i], "buy"])
        # Net liquidation marks include hypothetical exit costs without closing positions.
        nav = cash + units * close[i] * (1 - COST)
        peak = max(peak, nav)
        worst = min(worst, nav / peak - 1)
        benchmark_nav = benchmark * close[i] * (1 - COST)
        curve.append([dates[i], round(nav, 8), round(benchmark_nav, 8)])
    return dict(
        nav=round(curve[-1][1], 2) if curve else 1000,
        benchmark=round(curve[-1][2], 2) if curve else 1000,
        position="long" if units else "cash",
        fills=len(trades),
        drawdown=round(worst, 6),
        sessions=len(curve),
        trajectory=digest(encode([curve, trades])),
    )


def evaluate(frame, version, anchor, previous=None):
    if previous:
        if previous["end"] > str(frame.index[-1].date()):
            raise ValueError("clock regression")
        prior = frame.loc[: previous["end"]]
        if (
            digest(prior.to_csv().encode()) != previous["data"]
            or simulate(prior, version, anchor) != previous["paper"]
        ):
            raise ValueError("history or replay mismatch")
    return dict(
        end=str(frame.index[-1].date()),
        data=digest(frame.to_csv().encode()),
        historical=simulate(frame, version),
        paper=simulate(frame, version, anchor),
    )


def run(root, version, replay=None):
    archive = Path(".research/raw")
    engine = digest(Path(__file__).read_bytes())
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("America/New_York")).date()
    record = dict(
        version=version,
        engine=engine,
        utc=now.isoformat(),
        sources={},
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    )
    path = root / (now.strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex + ".json")
    stage = "registry"
    try:
        prior = None
        if replay:
            original = json.loads(replay.read_text())
            if original["engine"] != engine or original["version"] != version:
                raise ValueError("checkout recorded engine and version")
            anchor = original["anchor"]
            end = original["result"]["end"]
            record["replay"] = replay.name
        else:
            for file in sorted(root.glob("*.json"), reverse=True):
                old = json.loads(file.read_text())
                if old["version"] == version and "result" in old and "replay" not in old:
                    if old["engine"] != engine:
                        raise ValueError("new engine requires new version")
                    prior = old["result"]
                    break
            anchor = old["anchor"] if prior else str(today)
            end = str(sessions(str(today - timedelta(days=1)))[-1].date())
        record["anchor"] = anchor
        raw = {}
        for stage in ("SP500", "VIXCLS"):
            if replay:
                key = original["sources"][stage]
                cached = archive / key
                if cached.exists():
                    data = cached.read_bytes()
                    if digest(data) != key:
                        raise ValueError("snapshot corrupt")
                else:
                    data = download(stage)
            else:
                data = download(stage)
            key = digest(data)
            record["sources"][stage] = key
            save(archive / key, data)
            raw[stage] = data
        stage = "validation"
        frame = prices(raw, end)
        stage = "simulation"
        result = evaluate(frame, version, anchor, prior)
        if replay and original["result"] != result:
            raise ValueError("replay mismatch")
        record["result"] = result
        print(encode(result).decode())
    except Exception as exc:
        record["failure"] = [stage, type(exc).__name__]
        if isinstance(exc, httpx.HTTPStatusError):
            record["failure"].append(exc.response.status_code)
        raise
    finally:
        save(path, encode(record))
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("version", choices=HOLDS)
    parser.add_argument("--registry", type=Path, default=Path(".research/registry"))
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    path = run(args.registry, args.version, args.replay)
    if not args.replay:
        run(args.registry, args.version, path)
