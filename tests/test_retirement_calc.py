from __future__ import annotations

from datetime import date

from inv.retirement.calc import (
    classify_status,
    expected_assets_today_from_anchor,
    future_value,
    solve_required_monthly_contribution,
    target_net_worth,
)


def test_target_net_worth_trinity() -> None:
    assert target_net_worth(annual_spending_target=150000, withdrawal_rate=0.04) == 3750000.0


def test_expected_assets_today_from_anchor_zero_return() -> None:
    exp = expected_assets_today_from_anchor(
        plan_start_assets=100000,
        plan_start_date=date(2026, 1, 1),
        asof=date(2026, 4, 1),
        monthly_contribution=1000,
        annual_return=0.0,
    )
    assert exp >= 100000


def test_required_monthly_contribution_hits_target_zero_return() -> None:
    # If return is 0, required monthly should be linear and should hit the target exactly.
    current = 100000.0
    target = 200000.0
    months = 10
    c = solve_required_monthly_contribution(
        current_assets=current, annual_return=0.0, months_to_target=months, target_value=target
    )
    fv = future_value(current_assets=current, monthly_contribution=c, annual_return=0.0, months=months)
    assert abs(fv - target) < 1e-6


def test_horizon_projection_sanity_with_compounding() -> None:
    # Validation requirement from spec:
    # P=150k, c=4000/mo, r=7% should produce ballpark projections.
    P = 150_000.0
    c = 4_000.0
    r = 0.07

    v1y = future_value(current_assets=P, monthly_contribution=c, annual_return=r, months=12)
    v5y = future_value(current_assets=P, monthly_contribution=c, annual_return=r, months=60)
    v10y = future_value(current_assets=P, monthly_contribution=c, annual_return=r, months=120)
    v20y = future_value(current_assets=P, monthly_contribution=c, annual_return=r, months=240)

    assert v1y >= 200_000.0
    assert 450_000.0 <= v5y <= 600_000.0
    # With monthly compounding at 7%, this is ~979k; use a guardrail that still catches broken logic.
    assert v10y >= 950_000.0
    # At 7% monthly-compounded, this is ~2.61M.
    assert v20y >= 2_500_000.0

    # Ensure we are not accidentally using linear growth (no compounding on principal or contributions).
    linear_10y = P + c * 120
    assert v10y > linear_10y * 1.10


def test_status_thresholds() -> None:
    assert classify_status(ratio=1.20, age=40.0) == "Ahead"
    assert classify_status(ratio=0.95, age=40.0) == "On Track"
    assert classify_status(ratio=0.75, age=40.0) == "Slightly Behind"
    assert classify_status(ratio=0.55, age=40.0) == "Behind"
    assert classify_status(ratio=0.40, age=40.0) == "Critical"


def test_age_under_35_never_below_slightly_behind() -> None:
    assert classify_status(ratio=0.10, age=31.0) == "Slightly Behind"

