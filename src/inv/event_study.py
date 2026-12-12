"""Exploratory event study, no brokerage access."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

HORIZONS = (5, 20, 60)
COST = 0.002  # illustrative round-trip cost, not calibrated

def study(frame: pd.DataFrame) -> dict:
    required = ["date", "open", "close", "vix"]
    if not set(required).issubset(frame):
        raise ValueError("missing required columns")
    f = frame[required].copy()
    f["date"] = pd.to_datetime(f["date"], errors="raise")
    if f["date"].isna().any() or not f["date"].is_monotonic_increasing or f["date"].duplicated().any():
        raise ValueError("invalid session ordering")
    for c in required[1:]:
        f[c] = pd.to_numeric(f[c], errors="raise")
    if not np.isfinite(f[required[1:]].to_numpy()).all() or (f[required[1:]] <= 0).any().any():
        raise ValueError("missing or invalid market observations")
    if len(f) < 136:
        raise ValueError("insufficient history")
    # Prior 75-session high, inclusive of the signal close.
    dd = f.close / f.close.rolling(75, min_periods=75).max() - 1
    flags = {"drawdown": dd <= -0.10, "vix": f.vix > 30,
             "combined": (dd <= -0.10) & (f.vix > 30),
             "baseline": pd.Series(True, index=f.index)}
    results = {}
    for h in HORIZONS:
        out = {}
        for name, flag in flags.items():
            events = []
            next_allowed = 74
            for i in range(74, len(f) - h):
                if i < next_allowed or not bool(flag.iloc[i]):
                    continue
                entry = float(f.open.iloc[i + 1])
                exit_price = float(f.close.iloc[i + h])
                net = exit_price / entry * (1 - COST) - 1
                events.append({"signal_date": f.date.iloc[i].date().isoformat(),
                               "entry_date": f.date.iloc[i+1].date().isoformat(),
                               "exit_date": f.date.iloc[i+h].date().isoformat(),
                               "net_return": net})
                next_allowed = i + h
            returns = [e["net_return"] for e in events]
            out[name] = {"n": len(returns), "mean": float(np.mean(returns)) if returns else None,
                         "median": float(np.median(returns)) if returns else None,
                         "events": events}
        results[str(h)] = out
    return {"status": "EXPLORATORY", "cost_assumption": COST, "horizons": results,
            "limitations": ["Input calendar and price adjustments require independent verification",
                            "Not a portfolio backtest; baseline samples different dates",
                            "No inference of alpha or independent observations"]}

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("csv", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    raw = a.csv.read_bytes()
    result = study(pd.read_csv(a.csv))
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("x", encoding="utf-8") as fp:
        json.dump(result, fp, sort_keys=True, indent=2, allow_nan=False)

if __name__ == "__main__":
    main()
