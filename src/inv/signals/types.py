from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class MarketMetrics:
    close: float
    ma50: Optional[float]
    ma200: Optional[float]
    dev_ma50_pct: Optional[float]
    dev_ma200_pct: Optional[float]
    dd_pct: Optional[float]


@dataclass(frozen=True)
class MacroMetrics:
    us10y: Optional[float]
    us2y: Optional[float]
    d10y_change_pp: Optional[float]  # vs N trading days ago


@dataclass(frozen=True)
class SignalBools:
    market_discount: bool
    strong_discount: bool
    overheat: bool
    tightening: bool
    stress: bool
    high_stress: bool
    semi_opportunity: bool


@dataclass(frozen=True)
class ScoreBreakdown:
    weights: Dict[str, int]
    contributions: Dict[str, int]
    total: int
