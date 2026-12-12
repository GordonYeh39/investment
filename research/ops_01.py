"""OPS-01. Fixed realized fund paths, paired geometric gap in percentage points."""

import math
import json
import numpy as np
import empyrical as ep
from econ_01 import CACHE, START, panel, path, ARMS
from inv.core import trade
from discovery_01 import growth
from inv.performance.evaluation import _interval


def geometric(a, b, years):
    # Same draws as evaluation._interval. Transform each path before differencing.
    n = len(a)
    rng = np.random.default_rng(0)
    logs = np.log1p(np.stack([a, b]))
    estimates = []
    for _ in range(32):
        starts = rng.integers(n, size=(64, math.ceil(n / 21), 1))
        i = ((starts + np.arange(21)) % n).reshape(64, -1)[:, :n]
        c = np.expm1(logs[:, i].sum(axis=2) / years)
        estimates.extend(c[0] - c[1])
    return np.quantile(estimates, [0.025, 0.975]).tolist()


def main():
    g = panel()
    for k in ("MGC", "MGK", "XLG"):
        g[k] = growth(k, CACHE / "ops")[0]
    years = (g.index[-1] - g.loc[START:].index[0]).days / 365.2425
    ret = {}
    results = {}
    for k in ("VTI", "QQQ", "SPY", "MTUM", "MGC", "MGK", "XLG"):
        # All buy once. No sales, no financing from same-close proceeds.
        sample = g.loc[START:]
        funding = 1000 * sample.cash.iloc[1]
        values, volume = trade(
            np.array([0.0, 0.0, 0.0, 0.0, funding]), np.array([1.0, 0.0, 0.0, 0.0]), 0.001
        )
        fee = volume * 0.001
        nav = np.r_[
            1000,
            values.sum(),
            values[0] * sample[k].iloc[2:].cumprod() + values[-1] * sample.cash.iloc[2:].cumprod(),
        ]
        if k in ARMS:
            np.testing.assert_allclose(nav, path(g, k, 0.001)[0], rtol=1e-12)
        r = ret[k] = np.diff(nav) / nav[:-1]
        cash = g.loc[START:, "cash"].values[1:] - 1
        cagr = (nav[-1] / 1000) ** (1 / years) - 1
        results[k] = dict(
            nav=nav[-1],
            fee=fee,
            cagr=cagr,
            vol=np.std(r, ddof=1) * np.sqrt(252),
            dd=ep.max_drawdown(r),
            sharpe=ep.sharpe_ratio(r - cash),
        )
    for k, row in results.items():
        for b in ("VTI", "QQQ"):
            if k != b:
                row[b] = dict(
                    cagr_gap=row["cagr"] - results[b]["cagr"],
                    geometric_ci95=geometric(ret[k], ret[b], years),
                    annual_mean_gap=(ret[k] - ret[b]).mean() * 252,
                    annual_mean_ci95=_interval(ret[k] - ret[b], 21),
                )
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
