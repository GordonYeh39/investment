from __future__ import annotations

from typing import Tuple


def map_signal_engine_to_ui_copy(
    *,
    engine_state: str,
    default_title: str,
    default_subtitle: str,
) -> Tuple[str, str]:
    """Deterministic dashboard copy from signal engine state (no AI)."""
    if engine_state == "Aggressive accumulation":
        return "Strong accumulation opportunity", "Consider accelerating contributions if your plan allows."
    if engine_state == "Gradual accumulation":
        return "Gradual accumulation opportunity", "Environment supports gradual accumulation."
    if engine_state == "Slow down / risk control":
        return "Risk elevated", "Consider slowing down contributions temporarily."
    return default_title, default_subtitle
