from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any, Dict, Mapping

from inv.dashboard.settings import load_dashboard_settings
from inv.dashboard.totals import consolidated_liquid_cash, is_ibkr_complete_from_totals
from inv.retirement.calc import (
    coast_fire_age_years,
    future_value,
    months_between,
    solve_required_annual_return,
    solve_required_months_to_target,
    status_explanation,
)

TRAJECTORY_HORIZON_KEYS = ("1y", "5y", "10y", "retirement")


def emergency_cash_floor_usd(*, root: Path) -> float:
    settings = load_dashboard_settings(root)
    opp = settings.get("opportunity") or {}
    raw = opp.get("emergency_cash_floor_usd", 15_000)
    return max(0.0, float(raw))


def compute_deployable_capital(*, total_cash: float, emergency_cash_floor: float) -> float:
    return max(0.0, float(total_cash) - max(0.0, float(emergency_cash_floor)))


def compute_dry_powder_ratio(*, deployable_capital: float, current_assets: float) -> float:
    if current_assets <= 0:
        return 0.0
    return float(deployable_capital) / float(current_assets)


def compute_opportunity_readiness(*, dry_powder_ratio: float) -> str:
    r = float(dry_powder_ratio)
    if r < 0.03:
        return "Low"
    if r < 0.08:
        return "Limited"
    if r < 0.15:
        return "Ready"
    return "Strong"


def build_opportunity_payload(
    *,
    total_cash: float,
    current_assets: float,
    emergency_cash_floor: float,
) -> Dict[str, Any]:
    deployable = compute_deployable_capital(total_cash=total_cash, emergency_cash_floor=emergency_cash_floor)
    ratio = compute_dry_powder_ratio(deployable_capital=deployable, current_assets=current_assets)
    readiness = compute_opportunity_readiness(dry_powder_ratio=ratio)
    return {
        "deployable_capital": round(float(deployable), 2),
        "dry_powder_ratio": round(float(ratio), 6),
        "readiness": readiness,
    }


def strong_market_signal(*, engine_state: str) -> bool:
    """Deterministic rule: which signal engine states count as a strong accumulation context for opportunity copy."""
    return engine_state in ("Aggressive accumulation", "Gradual accumulation")


def opportunity_guidance_for_ui(*, engine_state: str, readiness: str) -> str:
    """
    Short UI line combining signal domain state + opportunity readiness (retirement extension).
    Keep in retirement domain so view models only shape data.
    """
    if not strong_market_signal(engine_state=engine_state):
        return "No strong signal — continue periodic ETF investing"
    if readiness in ("Low", "Limited"):
        return "Strong signal but low deployable capital"
    return "Strong signal with deployable capital available"


def opportunity_json_for_eval(*, con, root: Path, asof: date, current_assets: float) -> str:
    cash = consolidated_liquid_cash(con, asof=asof)
    floor = emergency_cash_floor_usd(root=root)
    payload = build_opportunity_payload(
        total_cash=float(cash["total_cash"]),
        current_assets=float(current_assets),
        emergency_cash_floor=floor,
    )
    return json.dumps(payload, sort_keys=True)


def retirement_eval_complete_from_inputs(inputs: Mapping[str, Any]) -> bool:
    if "eval_complete" in inputs:
        return bool(inputs["eval_complete"])
    totals = inputs.get("totals")
    if isinstance(totals, dict):
        return is_ibkr_complete_from_totals(totals)
    return True


def retirement_metrics_full_from_inputs(inputs: Mapping[str, Any]) -> bool:
    """True only when persisted eval is allowed to expose full retirement metrics (evaluation_state FULL)."""
    es = inputs.get("evaluation_state")
    if es is not None:
        return str(es) == "FULL"
    return retirement_eval_complete_from_inputs(inputs)


def enrich_behavior_horizon_ytd(
    con: sqlite3.Connection,
    *,
    asof: date,
    horizons: Mapping[str, Any],
    expected_monthly_behavior: float,
) -> Dict[str, Any]:
    """Augment copy of horizons so 1m includes YTD contribution and consistency (manual snapshots)."""
    out: Dict[str, Any] = dict(horizons)
    h1 = dict(out.get("1m", {})) if isinstance(out.get("1m"), dict) else {}
    year = asof.year
    months_total = asof.month
    ytd_total = 0.0
    on_target = 0
    for mo in range(1, months_total + 1):
        prefix = f"{year:04d}-{mo:02d}"
        s = con.execute(
            """
            SELECT monthly_contribution_actual
            FROM manual_snapshot_daily
            WHERE asof_date LIKE ? || '%'
            ORDER BY asof_date DESC
            LIMIT 1;
            """,
            (prefix,),
        ).fetchone()
        actual = float(s["monthly_contribution_actual"] or 0.0) if s is not None else 0.0
        ytd_total += actual
        if expected_monthly_behavior > 0 and actual >= expected_monthly_behavior * 0.9:
            on_target += 1
    consistency = (on_target / months_total) if months_total > 0 else 1.0
    h1["ytd_contribution"] = float(ytd_total)
    h1["consistency"] = {
        "months_on_target": int(on_target),
        "months_total": int(months_total),
        "score": float(consistency),
    }
    out["1m"] = h1
    return out


def build_retirement_dashboard_payload(
    *,
    row: Mapping[str, Any],
    asof_d: date,
    cashflow_window_days: int,
    inflows: float,
    outflows: float,
) -> Dict[str, Any]:
    """
    Deterministic retirement API payload: action, trajectory gaps/trend, growth velocity, scenarios.
    Call after eval row is loaded; respects eval_complete / partial IBKR state.
    """
    horizons = json.loads(str(row["horizons_json"]))
    inputs = json.loads(str(row["inputs_json"]))
    metrics_full = retirement_metrics_full_from_inputs(inputs)

    age = float(inputs.get("plan", {}).get("age_years", 0.0))
    plan_start_date = date.fromisoformat(str(inputs.get("plan", {}).get("plan_start_date")))
    plan_start_assets = float(inputs.get("plan", {}).get("plan_start_assets", 0.0))
    assumed_annual_return = float(inputs.get("plan", {}).get("assumed_annual_return", 0.0))
    target_retirement_age = float(inputs.get("plan", {}).get("target_retirement_age", 0.0))
    status = str(row["status"])
    if not metrics_full:
        explanation = str(
            inputs.get("status_explanation")
            or "Retirement progress is unavailable until evaluation data is complete for this date."
        )
    else:
        explanation = str(inputs.get("status_explanation") or status_explanation(status=status, age=age))

    current_assets = float(row["current_assets"])
    target_net_worth = float(row["target_net_worth"])
    required_monthly = float(row["required_monthly_contribution"])
    current_monthly = float(inputs.get("plan", {}).get("monthly_contribution_effective", 0.0))

    years_to_retirement = max(0.0, target_retirement_age - age)
    months_to_retirement = int(round(years_to_retirement * 12.0))

    cashflow_summary = {
        "window_days": cashflow_window_days,
        "inflows": inflows,
        "outflows": outflows,
        "net": inflows + outflows,
    }

    if not metrics_full:
        return {
            "asof_date": str(row["asof_date"]),
            "available": False,
            "flag": "partial_data",
            "eval_complete": False,
            "eval_incomplete_reason": str(inputs.get("eval_incomplete_reason") or "ibkr_snapshot_missing"),
            "current_assets": current_assets,
            "target_net_worth": target_net_worth,
            "progress_pct": None,
            "status": status,
            "status_explanation": explanation,
            "required_monthly_contribution": None,
            "monthly_contribution": current_monthly,
            "horizons": {},
            "horizons_trend": {"direction": "unavailable", "gaps": {}},
            "action_layer": {
                "primary": "unavailable",
                "increase_contribution": None,
                "adjust_retirement_age": None,
            },
            "growth_velocity": None,
            "scenario_analysis": None,
            "coast_fire_age": None,
            "cashflow_summary": cashflow_summary,
        }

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

    months_since_start = months_between(plan_start_date, asof_d)
    gaps: list[float] = []
    for hk in TRAJECTORY_HORIZON_KEYS:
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
    horizons_trend = {
        "direction": direction,
        "gaps": {k: float(horizons[k]["gap_pct"]) for k in TRAJECTORY_HORIZON_KEYS if k in horizons and isinstance(horizons[k], dict)},
    }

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
        "available": True,
        "eval_complete": True,
        "eval_incomplete_reason": None,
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
        "cashflow_summary": cashflow_summary,
    }
