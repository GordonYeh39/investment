"""Optional independent checks, with no download or ledger writes."""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from inv import core, prospective


def scalar_check(root: Path, record: dict) -> int:
    """Diagnostic for vector pow vs scalar libm. Never overrides production checks."""
    f, _ = core.panel(root, record["asof"])
    raw = pd.read_csv(root / "checkbills", index_col=0, parse_dates=True).DTB3.dropna()
    factors = [1.0]
    for start, end in zip(f.index, f.index[1:]):
        rate = raw.asof(start - pd.Timedelta(days=7))
        factors.append(math.pow(1 - rate / 100 * 91 / 360, -(end - start).days / 91))
    count = int(np.count_nonzero(f.cash.to_numpy() != factors))
    np.testing.assert_allclose(f.cash, factors, rtol=0, atol=np.finfo(float).eps)
    f["cash"] = factors
    if prospective.prefix(f) != record["prefix"]:
        raise ValueError("scalar replay mismatch")
    return count


def independent(root: Path) -> dict:
    import QuantLib as ql
    from statsmodels.stats.multitest import multipletests

    f, _ = core.panel(root)
    rates = pd.read_csv(root / "checkbills", index_col=0, parse_dates=True).DTB3.dropna()
    implied = {}
    errors = []
    for i, (start, end) in enumerate(zip(f.index, f.index[1:]), 1):
        quote = rates.asof(start - pd.Timedelta(days=7))
        if quote not in implied:
            # Infer the equivalent annual compounded return of a 91-day discount bill.
            implied[quote] = ql.InterestRate.impliedRate(
                100 / (100 - quote * 91 / 360), ql.Actual360(), ql.Compounded, ql.Annual, 91 / 360
            )
        errors.append(abs(implied[quote].compoundFactor((end - start).days / 360) - f.cash.iloc[i]))
    if max(errors) > 1e-14:
        raise ValueError("cash return mismatch")
    report = core.summarize(f)["results"]
    tests = [report[k]["test"] for k in ("equal", "trend")]
    adjusted = multipletests([t["p"] for t in tests], method="holm")[1]
    np.testing.assert_allclose(adjusted, [t["holm"] for t in tests], rtol=0, atol=1e-14)
    # Verify self-financing rebalance with a bracketed root solve.
    from scipy.optimize import brentq

    worst = 0.0
    orders = core.targets(f)
    for name, weight in [("core", [0.6, 0, 0.4, 0]), ("equal", [0.25] * 4), ("trend", None)]:
        nav, _, _ = core.simulate(f, name)
        assets = np.zeros(4)
        cash = 1000.0
        for i in range(min(orders), len(f)):
            if i > min(orders):
                growth = f.iloc[i].to_numpy()
                assets *= growth[:4]
                cash *= growth[-1]
            value = assets.sum() + cash
            if i in orders:
                w = np.array(weight if weight is not None else orders[i])
                net = brentq(
                    lambda x, w=w, assets=assets, value=value: (
                        x + 0.001 * np.abs(x * w - assets).sum() - value
                    ),
                    0,
                    value,
                )
                cash = net * (1 - w.sum())
                assets = net * w
                value = net
            if i == len(f) - 1:
                value -= assets.sum() * 0.001
            worst = max(worst, abs(nav.iloc[i - min(orders)] - value))
    if worst > 1e-6:
        raise ValueError("fee accounting mismatch")
    return {
        "sessions": len(errors),
        "max_cash_error": float(max(errors)),
        "max_nav_error": float(worst),
        "holm": adjusted.tolist(),
    }


if __name__ == "__main__":
    print(json.dumps(independent(core.ROOT), indent=2))
