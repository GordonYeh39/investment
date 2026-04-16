from __future__ import annotations

from datetime import date

from inv.dashboard.goals import classify_status, expected_amount, required_monthly_contribution_if_behind


def test_linear_expected_amount_midpoint() -> None:
    start = date(2020, 1, 1)
    end = date(2021, 1, 1)
    asof = date(2020, 7, 1)
    exp = expected_amount(
        plan_kind="linear",
        start_date=start,
        target_date=end,
        start_amount=0.0,
        target_amount=1200.0,
        asof=asof,
        annual_assumed_return=None,
    )
    assert 550 <= exp <= 650


def test_status_thresholds() -> None:
    th = {"ahead_min": 1.05, "on_track_min": 0.97, "slightly_behind_min": 0.93, "behind_min": 0.88}
    assert classify_status(actual=100, expected=100, thresholds=th) == "On Track"
    assert classify_status(actual=106, expected=100, thresholds=th) == "Ahead"
    assert classify_status(actual=95, expected=100, thresholds=th) == "Slightly Behind"


def test_required_monthly_zero_rate() -> None:
    req = required_monthly_contribution_if_behind(
        status="Behind",
        actual=80_000.0,
        expected=100_000.0,
        target_amount=200_000.0,
        asof=date(2026, 1, 1),
        target_date=date(2027, 1, 1),
        annual_rate_for_pmt=0.0,
    )
    assert req is not None
    assert req > 0
