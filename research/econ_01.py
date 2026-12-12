"""ECON-01 fixed paths. Private caches only, aggregate results for review."""

import json
from pathlib import Path
from hashlib import sha256

import empyrical as ep
import numpy as np
import pandas as pd
from discovery_01 import CAL, END, growth
from inv import core
from inv.daily.economics import Operations, compare
from inv.performance.evaluation import _interval

CACHE = Path(".research/econ")
START = "2018-12-31"
ARMS = {k: (k,) for k in ["VTI", "SPY", "QQQ", "MTUM", "QUAL", "IWD", "SP500TR"]}
ARMS.update(bills=(), trend=("SPY",), balanced=("SPY", "IEF"), factor=("MTUM", "QUAL", "IWD"))


def panel():
    days = CAL.sessions_in_range("2018-01-02", END)
    df = pd.DataFrame({k: growth(k)[0] for k in ("SPY", "IEF", "MTUM", "QUAL", "IWD")}, index=days)
    for k in ("VTI", "QQQ"):
        df[k] = core.fund(CACHE / k, days)[0]
    data = json.loads((CACHE / "SP500TR").read_bytes())["chart"]["result"][0]
    if data["meta"]["symbol"] != "^SP500TR" or not core.dates(data["timestamp"]).equals(days):
        raise ValueError("index identity")
    levels = core.valid(pd.Series(data["indicators"]["quote"][0]["close"], index=days), days)
    df["SP500TR"] = levels.pct_change(fill_method=None) + 1
    df["cash"] = core.cash(
        days, pd.read_csv(".research/agent1/DTB3", index_col=0, parse_dates=True).DTB3
    )
    df.iloc[0] = 1.0
    if not (df > 0).all().all() or not np.isfinite(df.values).all():
        raise ValueError("incomplete panel")
    return df


def targets(arm, month_ends, first, january):
    if arm == "trend":
        if len(month_ends) < 10:
            raise ValueError("insufficient history")
        average = month_ends[-10:].mean()
        return [float(month_ends[-1] > average)] if month_ends[-1] != average else None
    if arm == "balanced":
        return [0.6, 0.4]
    if arm == "factor":
        return [1 / 3] * 3 if first or january else None
    return [1.0] if first and arm != "bills" else None


def path(g, arm, cost):
    assets = list(ARMS[arm])
    signals = g.SPY.cumprod()
    sample = g.loc[START:]
    values = np.array([0.0, 0.0, 0.0, 0.0, 1000.0])
    marks = [1000.0]
    fees = volume = 0.0
    exposure = []
    peak = 0.0
    months = signals.loc[:START].resample("ME").last().tolist()[:-1]
    for i, (d, r) in enumerate(
        zip(sample.index[1:], sample[assets + ["cash"]].to_numpy()[1:], strict=True), 1
    ):
        exposure.append(1 - values[-1] / values.sum())
        values[: len(assets)] *= r[:-1]
        values[-1] *= r[-1]
        prev = sample.index[i - 1]
        if arm == "SP500TR":
            values[0] = marks[-1] * r[0]
            values[-1] = 0
        elif prev.month != d.month:
            months.append(signals.loc[prev])
            w = targets(arm, np.array(months), i == 1, d.month == 1)
            if w is not None:
                before = values.sum()
                values, v = core.trade(values, np.pad(w, (0, 4 - len(w))), cost)
                if abs(before - cost * v - values.sum()) > 1e-8 or values.min() < -1e-9:
                    raise ArithmeticError("unfunded")
                fees += v * cost
                volume += v / before
        marks.append(values.sum())
        peak = max(peak, max(values[:-1]) / marks[-1])
    if arm == "SP500TR":
        exposure[0] = 1.0
    if arm in ("bills", "VTI", "SPY", "QQQ", "SP500TR", "QUAL", "MTUM", "IWD"):
        col = assets[0] if assets else "cash"
        exact = 1000 * sample[col].iloc[1:].prod()
        if arm not in ("bills", "SP500TR"):
            exact *= sample.cash.iloc[1] / sample[col].iloc[1] / (1 + cost)
        np.testing.assert_allclose(marks[-1], exact, rtol=1e-10)
    return np.array(marks), fees, volume, np.mean(exposure), peak


def compute():
    g = panel()
    dates = g.loc[START:].index
    years = (dates[-1] - dates[0]).days / 365.2425
    paths = {k: path(g, k, 0.001) for k in ARMS}
    ret = {k: np.diff(x[0]) / x[0][:-1] for k, x in paths.items()}
    cash = ret["bills"]
    results = {}
    for k, (nav, fees, volume, exp, peak) in paths.items():
        r = ret[k]
        cagr = (nav[-1] / 1000) ** (1 / years) - 1
        beta = np.cov(r - cash, ret["SP500TR"] - cash)[0, 1] / np.var(ret["SP500TR"] - cash, ddof=1)
        # Exposure diagnostics only. These correlated fund spreads are not independent factors.
        spreads = np.column_stack(
            [ret["SP500TR"] - cash, *[ret[name] - ret["VTI"] for name in ("MTUM", "QUAL", "IWD")]]
        )
        loadings = np.linalg.lstsq(
            spreads - spreads.mean(axis=0), r - cash - (r - cash).mean(), rcond=None
        )[0]
        comparisons = {}
        for base in ("VTI", "SP500TR", "MTUM", "trend"):
            if base == k:
                continue
            delta = r - ret[base]
            gap = nav[-1] - paths[base][0][-1]
            # Sensitivity, not an operating-cost observation or actual subscription charge.
            comparisons[base] = dict(
                extra_15min_week_at_50usd_hour=compare(
                    1000,
                    years,
                    gap,
                    Operations(0, 0, 0, 0, 13 * years),
                    Operations(0, 0, 0, 0, 0),
                    50,
                ),
                cagr_gap=cagr - ((paths[base][0][-1] / 1000) ** (1 / years) - 1),
                terminal_gap=nav[-1] - paths[base][0][-1],
                annual_mean_gap_ci95=_interval(delta, 21),
            )
        results[k] = dict(
            nav=nav[-1],
            cagr=cagr,
            vol=r.std(ddof=1) * np.sqrt(252),
            drawdown=ep.max_drawdown(r),
            es05=ep.conditional_value_at_risk(r),
            beta=beta,
            proxy_loadings=dict(
                zip(["market", "momentum", "quality", "value"], loadings, strict=True)
            ),
            sharpe=None if k == "bills" else ep.sharpe_ratio(r - cash),
            fees=fees,
            turnover=volume / years,
            exposure=exp,
            peak_instrument_weight=peak,
            stressed_nav=path(g, k, 0.0025)[0][-1],
            relative=comparisons,
        )
    return dict(
        start=START,
        end=END,
        returns=len(dates) - 1,
        years=years,
        panel_sha256=sha256(g.to_csv().encode()).hexdigest(),
        results=results,
    )


if __name__ == "__main__":
    print(json.dumps(compute(), indent=2, allow_nan=False))
