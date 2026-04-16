from __future__ import annotations

from typing import Dict, List

from inv.signals.types import MacroMetrics, MarketMetrics, ScoreBreakdown, SignalBools


def build_interpretation(
    *,
    state: str,
    score: ScoreBreakdown,
    signals: SignalBools,
    spy: MarketMetrics,
    vix: MarketMetrics,
    soxx: MarketMetrics,
    macro: MacroMetrics,
    reasons: Dict[str, str],
) -> List[str]:
    """
    Deterministic, template-like explanation lines (not free-form narrative).
    """
    lines: List[str] = []

    lines.append(f"State: {state}")
    lines.append(f"Score: {score.total:+d}")

    if signals.strong_discount:
        lines.append("Backdrop: strong discount conditions are present (long-horizon risk/reward tilt).")
    elif signals.market_discount:
        lines.append("Backdrop: mild discount conditions are present (short/intermediate weakness).")
    elif signals.overheat:
        lines.append("Backdrop: overheat conditions are present (reduce aggressiveness).")
    else:
        lines.append("Backdrop: no major discount/overheat regime flags.")

    if signals.tightening:
        lines.append("Liquidity: Treasury yields suggest tightening pressure (favor patience).")

    if signals.high_stress:
        lines.append("Volatility: high stress regime (prioritize risk control over accumulation pace).")
    elif signals.stress:
        lines.append("Volatility: elevated stress (favor gradualism).")
    else:
        lines.append("Volatility: not in a stress regime by VIX thresholds.")

    if signals.semi_opportunity:
        lines.append("Sector: semiconductors lagging SPY drawdown profile (context only; still long-term).")

    # Concrete numbers (audit-friendly)
    lines.append(
        "Levels: "
        f"SPY close={spy.close:.2f}, VIX={vix.close:.2f}, SOXX close={soxx.close:.2f}"
        + (
            f", 10Y={macro.us10y:.2f}%"
            if macro.us10y is not None
            else ", 10Y=(missing)"
        )
    )

    if reasons:
        lines.append("Triggered rule evidence:")
        for k in sorted(reasons.keys()):
            lines.append(f"- {k}: {reasons[k]}")

    return lines
