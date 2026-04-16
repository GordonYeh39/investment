from __future__ import annotations

from inv.signals.aggregate import aggregate_score, classify_state
from inv.signals.config_models import SignalRulesConfig
from inv.signals.rules import evaluate_signals
from inv.signals.types import MacroMetrics, MarketMetrics


def test_market_discount_rule() -> None:
    rules = SignalRulesConfig.model_validate({})
    spy = MarketMetrics(close=100.0, ma50=104.0, ma200=120.0, dev_ma50_pct=-3.85, dev_ma200_pct=-16.67, dd_pct=-2.0)
    vix = MarketMetrics(close=22.0, ma50=None, ma200=None, dev_ma50_pct=None, dev_ma200_pct=None, dd_pct=None)
    soxx = MarketMetrics(close=50.0, ma50=None, ma200=None, dev_ma50_pct=None, dev_ma200_pct=None, dd_pct=-1.0)
    macro = MacroMetrics(us10y=4.0, us2y=None, d10y_change_pp=None)

    trace = evaluate_signals(rules=rules, spy=spy, vix=vix, soxx=soxx, macro=macro)
    assert trace.signals.market_discount is True


def test_high_stress_does_not_double_count_stress_in_score() -> None:
    rules = SignalRulesConfig.model_validate({})
    signals = evaluate_signals(
        rules=rules,
        spy=MarketMetrics(close=100.0, ma50=100.0, ma200=100.0, dev_ma50_pct=0.0, dev_ma200_pct=0.0, dd_pct=0.0),
        vix=MarketMetrics(close=35.0, ma50=None, ma200=None, dev_ma50_pct=None, dev_ma200_pct=None, dd_pct=None),
        soxx=MarketMetrics(close=50.0, ma50=None, ma200=None, dev_ma50_pct=None, dev_ma200_pct=None, dd_pct=0.0),
        macro=MacroMetrics(us10y=None, us2y=None, d10y_change_pp=None),
    ).signals

    bd = aggregate_score(rules=rules, signals=signals)
    assert bd.contributions.get("stress") is None
    assert bd.contributions.get("high_stress") == 3
    assert bd.total == 3
    assert classify_state(bd.total) == "Aggressive accumulation"
