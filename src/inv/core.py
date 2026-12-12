"""EXP-003. Total-return sleeves, delayed T-bill accrual and self-financing trades."""

import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from inv.experiment import digest, download, encode, save
from inv.history import fetch, urls, valid
from inv.kernel import COST

ROOT = Path(".research/core")
FUNDS = ("SPY", "EFA", "IEF", "GLD")
END = "2026-11-30"


def chart(symbol: str, start: str, end: str) -> bytes:
    epoch = int(pd.Timestamp(start, tz="UTC").timestamp())
    return fetch(urls(end)["SPY"].replace("SPY", symbol).replace("946684800", str(epoch)))


def acquire(root: Path, end: str) -> None:
    root.mkdir(parents=True, exist_ok=False)
    for s in FUNDS:
        save(root / s, chart(s, "2004-12-31", end))
    save(root / "checkbills", download("DTB3"))


def dates(ts):
    return (
        pd.to_datetime(ts, unit="s", utc=True)
        .tz_convert("America/New_York")
        .tz_localize(None)
        .normalize()
    )


def fund(path: Path, days: pd.DatetimeIndex) -> tuple:
    r = json.loads(path.read_bytes())["chart"]["result"][0]
    meta = r["meta"]
    if (meta["symbol"], meta["currency"], meta["dataGranularity"]) != (
        path.name,
        "USD",
        "1d",
    ) or not dates(r["timestamp"]).equals(days):
        raise ValueError("invalid fund calendar or identity")
    bars = r["indicators"]
    close = valid(pd.Series(bars["quote"][0]["close"], index=days), days)
    adjusted = valid(pd.Series(bars["adjclose"][0]["adjclose"], index=days), days)
    events = r.get("events", {})
    splits = [
        (str(dates([e["date"]])[0].date()), e["splitRatio"])
        for e in events.get("splits", {}).values()
    ]
    if splits != ([("2005-06-09", "3:1")] if path.name == "EFA" else []):
        raise ValueError("review split history")
    payments = list(events.get("dividends", {}).values())
    payouts = pd.Series(
        [x["amount"] for x in payments], index=dates([x["date"] for x in payments]), dtype=float
    )
    if (
        payouts.index.has_duplicates
        or not payouts.index.isin(days).all()
        or not (payouts > 0).all()
    ):
        raise ValueError("bad distribution")
    d = payouts.reindex(days, fill_value=0)
    if not np.allclose(
        (close / (close.shift() - d)).iloc[1:],
        (adjusted / adjusted.shift()).iloc[1:],
        atol=1e-5,
        rtol=0,
    ):
        raise ValueError("distribution mismatch")
    gross = (close + d) / close.shift()
    gross.iloc[0] = 1.0
    return valid(gross, days), len(payments)


def cash(days: pd.DatetimeIndex, rates: pd.Series) -> np.ndarray:
    # Discount quote known at interval START subject to conservative availability lag.
    cutoff = days[:-1] - pd.Timedelta(days=7)
    quotes = rates.dropna().reindex(cutoff, method="ffill", tolerance=pd.Timedelta(days=7))
    if not quotes.between(-10, 50).all():
        raise ValueError("missing or stale DTB3")
    price = 1 - quotes.to_numpy() / 100 * 91 / 360
    return np.r_[1.0, price ** (-np.diff(days.values).astype("timedelta64[D]").astype(float) / 91)]


def panel(root: Path, end: str = END) -> tuple:
    days = xc.get_calendar("XNYS", start="2004-12-31", end=end).sessions
    data = pd.DataFrame(index=days)
    events = {}
    for s in FUNDS:
        data[s], events[s] = fund(root / s, days)
    rates = pd.read_csv(root / "checkbills", index_col=0, parse_dates=True).DTB3
    data["cash"] = cash(days, rates)
    return data, events


def targets(gross: pd.DataFrame) -> dict:
    # Use completed months only. Cash is the residual fifth sleeve.
    idx = gross.index
    pos = np.flatnonzero(idx.month[:-1] != idx.month[1:])
    levels = gross.cumprod().to_numpy()
    out = {}
    for i in range(12, len(pos)):
        j = pos[i]
        momentum = levels[j] / levels[pos[i - 12]]
        out[j + 1] = (momentum[:4] > momentum[4]).astype(float) / 4
    return out


def trade(values: np.ndarray, weights: np.ndarray, cost: float = COST) -> tuple:
    """Solve post-cost NAV, charging purchases and sales once each."""
    total = values.sum()
    net = total
    for _ in range(12):
        risky = weights * net
        volume = np.abs(risky - values[:4]).sum()
        net = total - cost * volume
    return np.r_[risky, net * (1 - weights.sum())], volume


def simulate(gross: pd.DataFrame, policy: str, cost: float = COST) -> tuple:
    orders = targets(gross)
    start = min(orders)
    values = np.array([0.0, 0.0, 0.0, 0.0, 1000.0])
    fixed = {
        "core": np.array([0.6, 0, 0.4, 0]),
        "equal": np.full(4, 0.25),
        "spy": np.array([1.0, 0, 0, 0]),
        "cash": np.zeros(4),
    }
    marks = []
    volume = 0.0
    exposure = []
    for i, g in enumerate(gross.to_numpy()[start:], start):
        if i > start:
            values *= g
        if i in orders and (policy != "spy" or i == start):
            values, turn = trade(values, orders[i] if policy == "trend" else fixed[policy], cost)
            volume += turn
        exposure.append(1 - values[-1] / values.sum())
        marks.append(values.sum())
    volume += values[:4].sum()
    marks[-1] -= cost * values[:4].sum()
    return pd.Series(marks, index=gross.index[start:]), float(volume), float(np.mean(exposure))


def inference(diff: np.ndarray) -> list:
    rng = np.random.default_rng(3912)
    n = len(diff)
    starts = rng.integers(n, size=(10000, (n + 11) // 12))
    indexes = ((starts[:, :, None] + np.arange(12)) % n).reshape(10000, -1)[:, :n]
    boot = diff[indexes].mean(axis=1) * 12
    delta = diff.mean(axis=0) * 12
    p = ((boot - delta >= delta).sum(axis=0) + 1) / 10001
    order = np.argsort(p)
    adjusted = np.empty(2)
    adjusted[order] = np.minimum(1, np.maximum.accumulate(p[order] * [2, 1]))
    return [
        {
            "annual_difference": delta[i],
            "ci95": np.quantile(boot[:, i], [0.025, 0.975]).tolist(),
            "p": p[i],
            "holm": adjusted[i],
        }
        for i in range(2)
    ]


def summarize(gross: pd.DataFrame) -> dict:
    results = {}
    monthly = {}
    for policy in ("cash", "spy", "core", "equal", "trend"):
        nav, volume, exposure = simulate(gross, policy)
        m = nav.resample("ME").last()
        r = m / m.shift(fill_value=1000.0) - 1
        monthly[policy] = r
        excess = r - monthly["cash"]
        peak = np.maximum.accumulate(np.r_[1000.0, nav])[1:]
        results[policy] = {
            "nav": round(nav.iloc[-1], 2),
            "cagr": (m.iloc[-1] / 1000) ** (12 / len(m)) - 1,
            "drawdown": (nav / peak - 1).min(),
            "sharpe": excess.mean() / excess.std() * np.sqrt(12) if excess.std() > 0 else None,
            "exposure": exposure,
            "turnover_usd": volume,
            "cost_usd": volume * COST,
            "stress_nav": {
                str(bp): round(simulate(gross, policy, bp / 10000)[0].iloc[-1], 2) for bp in (1, 25)
            },
            "since_2016_cagr": (m.iloc[-1] / m.loc["2015"].iloc[-1]) ** (12 / len(m.loc["2016":]))
            - 1,
        }
    tests = inference(np.column_stack([monthly[k] - monthly["core"] for k in ("equal", "trend")]))
    for name, result in zip(("equal", "trend"), tests):
        results[name]["test"] = result
    w = np.array(list(targets(gross).values()))
    changes = np.diff(w, axis=0)
    return {
        "months": len(w),
        "entries": int((changes > 0).sum()),
        "switches": int((changes != 0).sum()),
        "months_with_2_or_3_entries": int(np.isin((changes > 0).sum(axis=1), [2, 3]).sum()),
        "results": results,
    }


def indices(root: Path) -> dict:
    days = xc.get_calendar("XNYS", start="1976", end="2025-12-31").sessions
    report = {}
    for name, ticker in [("SPX", "%5EGSPC"), ("nasdaq", "%5EIXIC")]:
        x = (
            pd.read_csv(root / ("check" + name), index_col=0, parse_dates=True)
            .iloc[:, 0]
            .dropna()
            .loc["1976":"2025"]
        )
        r = json.loads((root / ticker).read_bytes())["chart"]["result"][0]
        if r["meta"]["symbol"] != ticker.replace("%5E", "^") or not dates(r["timestamp"]).equals(
            days
        ):
            raise ValueError("invalid reference")
        y = valid(pd.Series(r["indicators"]["quote"][0]["close"], index=days), days)
        diff = (x.reindex(days) / y - 1).abs().dropna()
        report[name] = {
            "expected": len(days),
            "paired": len(diff),
            "missing": days.difference(x.index).strftime("%Y-%m-%d").tolist(),
            "excluded": x.index.difference(days).strftime("%Y-%m-%d").tolist(),
            "over_10bp": int((diff > 0.001).sum()),
            "worst": str(diff.idxmax().date()),
            "max_difference": diff.max(),
            "status": "quarantined" if (diff > 0.001).any() else "review",
        }
    return report


def audit(root: Path) -> dict:
    data, events = panel(root)
    return {
        "preregistration": "a884afd",
        "through": END,
        "sessions": len(data),
        "distributions": events,
        "sources": {p.name: digest(p.read_bytes()) for p in sorted(root.iterdir()) if p.is_file()},
        "long_history": indices(root),
        "study": summarize(data),
    }


if __name__ == "__main__":
    print(encode(audit(ROOT)).decode())
