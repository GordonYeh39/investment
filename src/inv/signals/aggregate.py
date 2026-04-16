from __future__ import annotations

from inv.signals.config_models import SignalRulesConfig
from inv.signals.types import ScoreBreakdown, SignalBools


def aggregate_score(*, rules: SignalRulesConfig, signals: SignalBools) -> ScoreBreakdown:
    w = dict(rules.aggregation.weights)
    contrib: dict[str, int] = {}

    def add(name: str, cond: bool) -> None:
        if not cond:
            return
        weight = int(w.get(name, 0))
        if weight == 0:
            return
        contrib[name] = weight

    add("market_discount", signals.market_discount)
    add("strong_discount", signals.strong_discount)
    if signals.high_stress:
        add("high_stress", True)
    elif signals.stress:
        add("stress", True)
    add("overheat", signals.overheat)
    add("tightening", signals.tightening)

    total = int(sum(contrib.values()))
    return ScoreBreakdown(weights=w, contributions=contrib, total=total)


def classify_state(score: int) -> str:
    if score >= 3:
        return "Aggressive accumulation"
    if score in (1, 2):
        return "Gradual accumulation"
    if score == 0:
        return "Neutral (normal DCA)"
    return "Slow down / risk control"
