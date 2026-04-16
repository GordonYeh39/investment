from __future__ import annotations

from inv.retirement.calc import RetirementEval, retirement_eval_sanity_check
from inv.retirement.service import opportunity_guidance_for_ui


def test_sanity_clamps_negative_required_contribution() -> None:
    ev = RetirementEval(
        target_net_worth=1_000_000.0,
        current_assets=500_000.0,
        expected_assets_today=400_000.0,
        track_ratio=1.25,
        progress_pct=0.5,
        delta_assets=100_000.0,
        status="Ahead",
        status_explanation="ok",
        required_monthly_contribution=-500.0,
        horizons={
            "1y": {"months": 12, "projected_value": 510_000.0},
            "5y": {"months": 60, "projected_value": 600_000.0},
            "10y": {"months": 120, "projected_value": 700_000.0},
            "20y": {"months": 240, "projected_value": 800_000.0},
            "retirement": {"months": 300, "projected_value": 900_000.0},
        },
        inputs={"plan": {"assumed_annual_return": 0.07}},
    )
    adj, warnings = retirement_eval_sanity_check(ev)
    assert adj.required_monthly_contribution == 0.0
    assert "required_monthly_contribution_clamped_to_zero" in warnings


def test_sanity_detects_non_monotone_horizons() -> None:
    ev = RetirementEval(
        target_net_worth=1_000_000.0,
        current_assets=100_000.0,
        expected_assets_today=90_000.0,
        track_ratio=1.1,
        progress_pct=0.1,
        delta_assets=10_000.0,
        status="On Track",
        status_explanation="ok",
        required_monthly_contribution=0.0,
        horizons={
            "1y": {"months": 12, "projected_value": 200_000.0},
            "5y": {"months": 60, "projected_value": 150_000.0},
            "10y": {"months": 120, "projected_value": 300_000.0},
            "20y": {"months": 240, "projected_value": 400_000.0},
            "retirement": {"months": 300, "projected_value": 500_000.0},
        },
        inputs={"plan": {"assumed_annual_return": 0.07}},
    )
    _adj, warnings = retirement_eval_sanity_check(ev)
    assert "horizon_projected_values_not_monotone_by_months" in warnings


def test_sanity_retirement_projection_below_current() -> None:
    ev = RetirementEval(
        target_net_worth=1_000_000.0,
        current_assets=500_000.0,
        expected_assets_today=400_000.0,
        track_ratio=1.1,
        progress_pct=0.5,
        delta_assets=0.0,
        status="On Track",
        status_explanation="ok",
        required_monthly_contribution=0.0,
        horizons={
            "1y": {"months": 12, "projected_value": 510_000.0},
            "5y": {"months": 60, "projected_value": 520_000.0},
            "10y": {"months": 120, "projected_value": 530_000.0},
            "20y": {"months": 240, "projected_value": 540_000.0},
            "retirement": {"months": 120, "projected_value": 100_000.0},
        },
        inputs={"plan": {"assumed_annual_return": 0.07}},
    )
    _adj, warnings = retirement_eval_sanity_check(ev)
    assert "retirement_projected_value_below_current_assets" in warnings


def test_opportunity_guidance_for_ui_deterministic() -> None:
    assert "periodic ETF" in opportunity_guidance_for_ui(engine_state="none", readiness="Strong")
    assert "low deployable" in opportunity_guidance_for_ui(engine_state="Aggressive accumulation", readiness="Low")
    assert "deployable capital available" in opportunity_guidance_for_ui(
        engine_state="Gradual accumulation", readiness="Ready"
    )
