"""Historical only. Read frozen EXP-003 inputs. No prospective receipts or ledger writes."""

import json
from pathlib import Path
from unittest.mock import patch

import exchange_calendars as xc
import numpy as np
import pandas as pd

from inv import core, core_forward
from inv.experiment import encode


def curves(panel, schedule, delay):
    # Match prospective marking (reserve a one-way sale cost at every close).
    start = min(schedule) + delay - 1
    books = {name: np.array([0.0, 0.0, 0.0, 0.0, 1000.0]) for name in core_forward.NAMES}
    rows = []
    for i, growth in enumerate(panel.to_numpy()[start:], start):
        targets = schedule.get(i - delay + 1, {})
        row = {}
        for name, values in books.items():
            if i > start:
                values *= growth
            if name in targets and (i == start or name != "spy"):
                values, _ = core.trade(values, np.array(targets[name]))
                books[name] = values
            reserve = values[:4].sum() * core.COST if delay == 2 or i == len(panel) - 1 else 0
            row[name] = values.sum() - reserve
        rows.append(row)
    return pd.DataFrame(rows, index=panel.index[start:])


def audit():
    frozen = Path("evidence/exp003.json").read_bytes()
    if encode(core.audit(core.ROOT)) + b"\n" != frozen:
        raise ValueError("original report mismatch")
    panel, _ = core.panel(core.ROOT)
    # Each decision sees only data ending with its signal month.
    schedule = {}
    calendar = xc.get_calendar("XNYS", start=panel.index[0], end=panel.index[-1])
    if not calendar.sessions.equals(panel.index):
        raise ValueError("panel calendar mismatch")
    with patch.object(core_forward.p, "CAL", calendar):
        for first, weight in core.targets(panel).items():
            schedule[first] = core_forward.weights(panel.iloc[:first])
            np.testing.assert_array_equal(schedule[first]["trend"], weight)
    check = curves(panel, schedule, 1)
    for name in ("core", "trend", "equal", "spy", "cash"):
        expected = core.simulate(panel, name)[0]
        np.testing.assert_allclose(check[name], expected, rtol=0, atol=1e-8)
    nav = curves(panel, schedule, 2)
    monthly = nav.resample("ME").last()
    returns = monthly / monthly.shift(fill_value=1000) - 1
    excess = returns.sub(returns.cash, axis=0)
    stats = {}
    for name in nav:
        path = np.r_[1000.0, nav[name]]
        stats[name] = {
            "final_usd": round(path[-1], 2),
            "cagr": (path[-1] / 1000) ** (12 / len(monthly)) - 1,
            "drawdown": float((path / np.maximum.accumulate(path) - 1).min()),
            "sharpe": None
            if name == "cash"
            else excess[name].mean() / excess[name].std() * np.sqrt(12),
            "since_2016_cagr": (path[-1] / monthly.loc["2015", name].iloc[-1])
            ** (12 / len(monthly.loc["2016":]))
            - 1,
        }
    tests = core.inference(returns[["equal", "trend"]].sub(returns.core, axis=0).to_numpy())
    return {
        "scope": "historical timing sensitivity only",
        "source": "evidence/exp003.json",
        "start": str(nav.index[0].date()),
        "end": str(nav.index[-1].date()),
        "months": len(monthly),
        "cost_per_side": core.COST,
        "signal_to_close_sessions": 2,
        "results": stats,
        "vs_core": dict(zip(("equal", "trend"), tests)),
        "trend_minus_matched_annual_mean": 12 * (returns.trend - returns.matched).mean(),
    }


if __name__ == "__main__":
    with pd.option_context("compute.use_bottleneck", False):
        print(json.dumps(audit(), indent=2, allow_nan=False))
