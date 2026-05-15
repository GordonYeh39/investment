from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, Optional


def _months_between(start: date, end: date) -> int:
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(months, 0)


def expected_amount(*, plan_kind: str, start_date: date, target_date: date, start_amount: float, target_amount: float, asof: date, annual_assumed_return: Optional[float]) -> float:
    if asof <= start_date:
        return float(start_amount)
    if asof >= target_date:
        return float(target_amount)

    if plan_kind == "linear":
        total_months = max(_months_between(start_date, target_date), 1)
        elapsed_months = min(_months_between(start_date, asof), total_months)
        t = elapsed_months / total_months
        return float(start_amount + (target_amount - start_amount) * t)

    if plan_kind == "compound":
        # Validation kept for caller contract; the on-track curve is geometric
        # interpolation between (start_amount, target_amount) over the plan window,
        # which is independent of the assumed annual return.
        if annual_assumed_return is None:
            raise ValueError("annual_assumed_return is required for compound goals")
        total_days = max((target_date - start_date).days, 1)
        elapsed_days = min(max((asof - start_date).days, 0), total_days)
        growth = (target_amount / max(start_amount, 1e-9)) ** (elapsed_days / total_days)
        return float(max(start_amount, 1e-9) * growth)

    raise ValueError(f"Unknown plan_kind: {plan_kind}")


def classify_status(*, actual: float, expected: float, thresholds: Dict[str, float]) -> str:
    if expected <= 0:
        return "On Track"
    ratio = actual / expected
    if ratio >= float(thresholds["ahead_min"]):
        return "Ahead"
    if ratio >= float(thresholds["on_track_min"]):
        return "On Track"
    if ratio >= float(thresholds["slightly_behind_min"]):
        return "Slightly Behind"
    if ratio >= float(thresholds["behind_min"]):
        return "Behind"
    return "Critical"


def pmt_monthly(*, present_value: float, future_value: float, annual_rate: float, months: int) -> float:
    """
    Monthly payment needed to reach future_value in `months` months from present_value.
    annual_rate=0 => linear savings requirement.
    """
    n = max(int(months), 1)
    if annual_rate == 0.0:
        return float((future_value - present_value) / n)

    r = (1.0 + float(annual_rate)) ** (1.0 / 12.0) - 1.0
    if abs(r) < 1e-12:
        return float((future_value - present_value) / n)

    # Future value of annuity + lump sum:
    # FV = PV*(1+r)^n + PMT * (((1+r)^n - 1) / r)
    fv_pv = present_value * ((1.0 + r) ** n)
    growth = (((1.0 + r) ** n) - 1.0) / r
    return float((future_value - fv_pv) / growth)


def required_monthly_contribution_if_behind(
    *,
    status: str,
    actual: float,
    expected: float,
    target_amount: float,
    asof: date,
    target_date: date,
    annual_rate_for_pmt: float,
) -> Optional[float]:
    if status not in {"Slightly Behind", "Behind", "Critical"}:
        return None
    months_left = max(_months_between(asof, target_date), 1)
    return pmt_monthly(
        present_value=float(actual),
        future_value=float(target_amount),
        annual_rate=float(annual_rate_for_pmt),
        months=months_left,
    )


@dataclass(frozen=True)
class GoalEval:
    goal_id: int
    asof_date: str
    expected_amount: float
    actual_total_assets: float
    progress_pct: float
    gap_amount: float
    status: str
    required_monthly_contribution: Optional[float]
    inputs: Dict[str, Any]
