from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict

from inv.retirement.calc import (
    coast_fire_age_years,
    future_value,
    months_between,
    solve_required_annual_return,
    solve_required_months_to_target,
)


def retirement_status_explanation(*, status: str, age: float) -> str:
    a = float(age)
    if status == "Ahead":
        return "You are ahead. Keep your routine and avoid overreacting to markets."
    if status == "On Track":
        if a < 35:
            return "You are building your base. At your age, this is within normal range."
        return "You are on track. Consistency matters more than short-term returns."
    if status == "Slightly Behind":
        return "Slightly behind. Small monthly increases can make a big long-term difference."
    if status == "Behind":
        return "Behind. Consider increasing contributions or adjusting the retirement age."
    return "Critical. Focus on savings rate and steady contributions first."


def build_retirement_overview(
    *,
    row,
    asof_d: date,
    cashflow_window_days: int,
    inflows: float,
    outflows: float,
) -> Dict[str, Any]:
    horizons = json.loads(str(row["horizons_json"]))
    inputs = json.loads(str(row["inputs_json"]))

    age = float(inputs.get("plan", {}).get("age_years", 0.0))
    plan_start_date = date.fromisoformat(str(inputs.get("plan", {}).get("plan_start_date")))
    plan_start_assets = float(inputs.get("plan", {}).get("plan_start_assets", 0.0))
    assumed_annual_return = float(inputs.get("plan", {}).get("assumed_annual_return", 0.0))
    target_retirement_age = float(inputs.get("plan", {}).get("target_retirement_age", 0.0))
    status = str(row["status"])
    explanation = retirement_status_explanation(status=status, age=age)

    current_assets = float(row["current_assets"])
    target_net_worth = float(row["target_net_worth"])
    required_monthly = float(row["required_monthly_contribution"])
    current_monthly = float(inputs.get("plan", {}).get("monthly_contribution_effective", 0.0))

    years_to_retirement = max(0.0, target_retirement_age - age)
    months_to_retirement = int(round(years_to_retirement * 12.0))

    # Action layer: (A) contribution delta, (B) retirement age adjustment.
    required_increase = max(0.0, required_monthly - current_monthly)
    months_needed = solve_required_months_to_target(
        current_assets=current_assets,
        monthly_contribution=current_monthly,
        annual_return=assumed_annual_return,
        target_value=target_net_worth,
        max_months=2000,
    )
    if months_needed is None:
        age_adjust = None
    else:
        new_age = age + (months_needed / 12.0)
        age_adjust = {
            "months_needed": int(months_needed),
            "years_needed": float(months_needed / 12.0),
            "new_retirement_age": float(new_age),
            "delta_years": float(max(0.0, (months_needed - months_to_retirement) / 12.0)),
        }
    primary = "keep" if required_increase <= 0.0 else "increase_contribution"
    action_layer = {
        "primary": primary,
        "increase_contribution": {
            "current_monthly": current_monthly,
            "required_monthly": required_monthly,
            "required_increase": required_increase,
        },
        "adjust_retirement_age": age_adjust,
    }

    # Horizons: add pct gap vs expected-from-plan and a simple trend read.
    months_since_start = months_between(plan_start_date, asof_d)
    horizon_keys = ["1y", "5y", "10y", "20y", "retirement"]
    gaps: list[float] = []
    for hk in horizon_keys:
        h = horizons.get(hk)
        if not isinstance(h, dict):
            continue
        m = int(float(h.get("months", 0)))
        expected_from_plan = future_value(
            current_assets=plan_start_assets,
            monthly_contribution=current_monthly,
            annual_return=assumed_annual_return,
            months=months_since_start + m,
        )
        projected = float(h.get("projected_value", 0.0))
        gap_pct = (projected / expected_from_plan - 1.0) if expected_from_plan > 0 else 0.0
        h["expected_value"] = float(expected_from_plan)
        h["gap_pct"] = float(gap_pct)
        gaps.append(float(gap_pct))

    direction = "mixed"
    if len(gaps) >= 3:
        deltas = [gaps[i + 1] - gaps[i] for i in range(len(gaps) - 1)]
        neg = sum(1 for d in deltas if d < -1e-6)
        pos = sum(1 for d in deltas if d > 1e-6)
        if neg >= len(deltas) - 1:
            direction = "worsening"
        elif pos >= len(deltas) - 1:
            direction = "improving"
    horizons_trend = {"direction": direction, "gaps": {k: float(horizons[k]["gap_pct"]) for k in horizon_keys if k in horizons}}

    # Growth velocity
    months_since_start = max(0, months_since_start)
    if plan_start_assets > 0 and months_since_start > 0:
        current_cagr = (current_assets / plan_start_assets) ** (12.0 / months_since_start) - 1.0
    else:
        current_cagr = None
    req_return = solve_required_annual_return(
        current_assets=current_assets,
        monthly_contribution=current_monthly,
        months_to_target=months_to_retirement,
        target_value=target_net_worth,
        lo=-0.25,
        hi=0.50,
        iters=80,
    )
    growth_velocity = {
        "current_cagr": float(current_cagr) if current_cagr is not None else None,
        "required_annual_return": float(req_return) if req_return is not None else None,
        "assumed_annual_return": assumed_annual_return,
    }

    scenario_rows: list[dict[str, Any]] = []
    for r in (0.05, 0.07, 0.09):
        pv = future_value(
            current_assets=current_assets,
            monthly_contribution=current_monthly,
            annual_return=r,
            months=months_to_retirement,
        )
        scenario_rows.append(
            {
                "annual_return": float(r),
                "projected_value": float(pv),
                "pct_of_target": float(pv / target_net_worth) if target_net_worth > 0 else 0.0,
            }
        )

    coast_age = coast_fire_age_years(
        age_years_now=age,
        current_assets=current_assets,
        annual_return=assumed_annual_return,
        target_value=target_net_worth,
    )

    return {
        "asof_date": str(row["asof_date"]),
        "current_assets": current_assets,
        "target_net_worth": target_net_worth,
        "progress_pct": float(row["progress_pct"]),
        "status": status,
        "status_explanation": explanation,
        "required_monthly_contribution": required_monthly,
        "monthly_contribution": current_monthly,
        "horizons": horizons,
        "horizons_trend": horizons_trend,
        "action_layer": action_layer,
        "growth_velocity": growth_velocity,
        "scenario_analysis": {"months_to_retirement": months_to_retirement, "rows": scenario_rows},
        "coast_fire_age": float(coast_age) if coast_age is not None else None,
        "cashflow_summary": {"window_days": cashflow_window_days, "inflows": inflows, "outflows": outflows, "net": inflows + outflows},
    }

