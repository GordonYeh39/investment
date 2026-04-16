from __future__ import annotations

from pathlib import Path
from typing import Dict

from pydantic import BaseModel, Field

from inv.yamlutil import read_yaml_mapping


class OptionalTicker(BaseModel):
    symbol: str = "TSM"
    enabled: bool = False


class MarketSymbols(BaseModel):
    spy: str
    qqq: str
    soxx: str
    vix: str
    tsm: OptionalTicker = Field(default_factory=OptionalTicker)


class FredSeriesKeys(BaseModel):
    us10y: str = Field(default="US10Y")
    us2y: str = Field(default="US2Y")


class SignalInputsConfig(BaseModel):
    market_symbols: MarketSymbols
    fred_series_keys: FredSeriesKeys = Field(default_factory=FredSeriesKeys)


class Windows(BaseModel):
    ma_fast: int = 50
    ma_slow: int = 200
    dd_high_days: int = 75
    yield_change_days: int = 20


class MarketDiscountRule(BaseModel):
    spy_below_ma50_pct: float = 3.0
    vix_gt: float = 20.0


class StrongDiscountRule(BaseModel):
    spy_below_ma200_pct: float = 5.0
    spy_dd_pct: float = 10.0


class OverheatRule(BaseModel):
    spy_above_ma50_pct: float = 8.0
    vix_lt: float = 13.0


class LiquidityTighteningRule(BaseModel):
    d10y_min_increase_pp: float = 0.5


class VolatilityStressRule(BaseModel):
    vix_stress: float = 25.0
    vix_high_stress: float = 30.0


class SemiOpportunityRule(BaseModel):
    soxx_dd_pct: float = 12.0
    spy_dd_max_pct: float = 5.0


def _default_agg_weights() -> Dict[str, int]:
    return {
        "market_discount": 2,
        "strong_discount": 3,
        "stress": 2,
        "high_stress": 3,
        "overheat": -2,
        "tightening": -2,
    }


class Aggregation(BaseModel):
    weights: Dict[str, int] = Field(default_factory=_default_agg_weights)


class SignalRulesConfig(BaseModel):
    windows: Windows = Field(default_factory=Windows)
    market_discount: MarketDiscountRule = Field(default_factory=MarketDiscountRule)
    strong_discount: StrongDiscountRule = Field(default_factory=StrongDiscountRule)
    overheat: OverheatRule = Field(default_factory=OverheatRule)
    liquidity_tightening: LiquidityTighteningRule = Field(default_factory=LiquidityTighteningRule)
    volatility_stress: VolatilityStressRule = Field(default_factory=VolatilityStressRule)
    semi_opportunity: SemiOpportunityRule = Field(default_factory=SemiOpportunityRule)
    aggregation: Aggregation = Field(default_factory=Aggregation)


def load_signal_inputs(root: Path) -> SignalInputsConfig:
    return SignalInputsConfig.model_validate(read_yaml_mapping(root / "configs/signals/inputs.yaml"))


def load_signal_rules(root: Path) -> SignalRulesConfig:
    return SignalRulesConfig.model_validate(read_yaml_mapping(root / "configs/signals/rules.yaml"))
