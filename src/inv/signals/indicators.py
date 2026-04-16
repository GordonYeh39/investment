from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from inv.signals.types import MacroMetrics, MarketMetrics


def _asof_slice(df: pd.DataFrame, asof: date) -> pd.DataFrame:
    if df.empty:
        return df
    asof_ts = pd.Timestamp(asof)
    d = df.loc[df["date"] <= asof_ts].copy()
    return d


def compute_market_metrics(
    df: pd.DataFrame,
    *,
    asof: date,
    ma_fast: int,
    ma_slow: int,
    dd_high_days: int,
) -> MarketMetrics:
    d = _asof_slice(df, asof)
    if d.empty:
        raise ValueError("No market rows available for requested asof window")

    close = float(d["close"].iloc[-1])

    ma50 = float(d["close"].rolling(ma_fast).mean().iloc[-1]) if len(d) >= ma_fast else None
    ma200 = float(d["close"].rolling(ma_slow).mean().iloc[-1]) if len(d) >= ma_slow else None

    dev50 = ((close / ma50) - 1.0) * 100.0 if ma50 not in (None, 0.0) and not np.isnan(ma50) else None
    dev200 = ((close / ma200) - 1.0) * 100.0 if ma200 not in (None, 0.0) and not np.isnan(ma200) else None

    w = d.tail(dd_high_days).copy()
    rolling_max = float(w["close"].max()) if not w.empty else float("nan")
    dd_pct = ((close / rolling_max) - 1.0) * 100.0 if rolling_max not in (0.0, float("nan")) else None

    return MarketMetrics(
        close=close,
        ma50=ma50 if ma50 is not None and not np.isnan(ma50) else None,
        ma200=ma200 if ma200 is not None and not np.isnan(ma200) else None,
        dev_ma50_pct=dev50 if dev50 is not None and not np.isnan(dev50) else None,
        dev_ma200_pct=dev200 if dev200 is not None and not np.isnan(dev200) else None,
        dd_pct=dd_pct if dd_pct is not None and not np.isnan(dd_pct) else None,
    )


def compute_macro_metrics(
    d10y: pd.DataFrame,
    *,
    asof: date,
    yield_change_days: int,
) -> MacroMetrics:
    d = _asof_slice(d10y, asof)
    if d.empty:
        return MacroMetrics(us10y=None, us2y=None, d10y_change_pp=None)

    us10y = float(d["value"].iloc[-1])

    # Need (yield_change_days) prior *trading* observations; series is already trading-day sparse.
    hist = d.tail(yield_change_days + 1)
    if len(hist) < yield_change_days + 1:
        return MacroMetrics(us10y=us10y, us2y=None, d10y_change_pp=None)

    prev = float(hist["value"].iloc[0])
    chg_pp = us10y - prev
    return MacroMetrics(us10y=us10y, us2y=None, d10y_change_pp=chg_pp)
