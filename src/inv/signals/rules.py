from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from inv.signals.config_models import SignalRulesConfig
from inv.signals.types import MacroMetrics, MarketMetrics, SignalBools


@dataclass(frozen=True)
class RuleTrace:
    signals: SignalBools
    reasons: Dict[str, str]


def evaluate_signals(
    *,
    rules: SignalRulesConfig,
    spy: MarketMetrics,
    vix: MarketMetrics,
    soxx: MarketMetrics,
    macro: MacroMetrics,
) -> RuleTrace:
    md = rules.market_discount
    sd = rules.strong_discount
    oh = rules.overheat
    liq = rules.liquidity_tightening
    vs = rules.volatility_stress
    semi = rules.semi_opportunity

    market_discount = False
    if spy.dev_ma50_pct is not None and vix.close is not None:
        market_discount = (spy.dev_ma50_pct <= -md.spy_below_ma50_pct) and (vix.close > md.vix_gt)

    strong_discount = False
    if spy.dev_ma200_pct is not None:
        strong_discount = strong_discount or (spy.dev_ma200_pct <= -sd.spy_below_ma200_pct)
    if spy.dd_pct is not None:
        strong_discount = strong_discount or (spy.dd_pct <= -sd.spy_dd_pct)

    overheat = False
    if spy.dev_ma50_pct is not None and vix.close is not None:
        overheat = (spy.dev_ma50_pct >= oh.spy_above_ma50_pct) and (vix.close < oh.vix_lt)

    tightening = False
    if macro.d10y_change_pp is not None:
        tightening = macro.d10y_change_pp > liq.d10y_min_increase_pp

    stress = False
    high_stress = False
    if vix.close is not None:
        stress = vix.close > vs.vix_stress
        high_stress = vix.close > vs.vix_high_stress

    semi_opportunity = False
    if soxx.dd_pct is not None and spy.dd_pct is not None:
        semi_opportunity = (soxx.dd_pct <= -semi.soxx_dd_pct) and (spy.dd_pct > -semi.spy_dd_max_pct)

    signals = SignalBools(
        market_discount=market_discount,
        strong_discount=strong_discount,
        overheat=overheat,
        tightening=tightening,
        stress=stress,
        high_stress=high_stress,
        semi_opportunity=semi_opportunity,
    )

    reasons: Dict[str, str] = {}
    if market_discount:
        reasons["market_discount"] = (
            f"SPY/SPY-proxy dev vs MA{rules.windows.ma_fast} is {spy.dev_ma50_pct:.2f}% "
            f"(threshold: <= -{md.spy_below_ma50_pct:.2f}%) and VIX is {vix.close:.2f} (> {md.vix_gt:.2f})"
        )
    if strong_discount:
        parts = []
        if spy.dev_ma200_pct is not None:
            parts.append(f"dev vs MA{rules.windows.ma_slow} is {spy.dev_ma200_pct:.2f}%")
        if spy.dd_pct is not None:
            parts.append(f"drawdown from {rules.windows.dd_high_days}d high is {spy.dd_pct:.2f}%")
        reasons["strong_discount"] = " OR ".join(parts) + f" (thresholds: MA200 <= -{sd.spy_below_ma200_pct:.2f}% OR DD <= -{sd.spy_dd_pct:.2f}%)"

    if overheat:
        reasons["overheat"] = (
            f"SPY/SPY-proxy dev vs MA{rules.windows.ma_fast} is {spy.dev_ma50_pct:.2f}% "
            f"(threshold: >= {oh.spy_above_ma50_pct:.2f}%) and VIX is {vix.close:.2f} (< {oh.vix_lt:.2f})"
        )

    if tightening and macro.d10y_change_pp is not None:
        reasons["tightening"] = (
            f"10Y moved by {macro.d10y_change_pp:.2f}pp over {rules.windows.yield_change_days} trading days "
            f"(threshold: > {liq.d10y_min_increase_pp:.2f}pp)"
        )

    if high_stress:
        reasons["high_stress"] = f"VIX is {vix.close:.2f} (> {vs.vix_high_stress:.2f})"
    elif stress:
        reasons["stress"] = f"VIX is {vix.close:.2f} (> {vs.vix_stress:.2f})"

    if semi_opportunity:
        reasons["semi_opportunity"] = (
            f"SOXX drawdown {soxx.dd_pct:.2f}% (threshold: <= -{semi.soxx_dd_pct:.2f}%) "
            f"while SPY drawdown {spy.dd_pct:.2f}% (threshold: SPY DD > -{semi.spy_dd_max_pct:.2f}%)"
        )

    return RuleTrace(signals=signals, reasons=reasons)
