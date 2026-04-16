from __future__ import annotations

import json
import logging
import sqlite3
import traceback
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

from inv.config import load_configs
from inv.dashboard.evaluation_state import (
    EVALUATION_FULL,
    EVALUATION_STALE,
    evaluation_context,
    retirement_metrics_allowed,
)
from inv.dashboard.totals import consolidated_total_assets
from inv.db.connect import connect
from inv.retirement.calc import (
    RetirementEval,
    age_years,
    classify_status,
    expected_assets_today_from_anchor,
    horizons_payload,
    future_value,
    months_between,
    retirement_eval_sanity_check,
    solve_required_monthly_contribution,
    status_explanation,
    target_net_worth,
)
from inv.retirement.service import opportunity_json_for_eval

logger = logging.getLogger(__name__)


def _ensure_default_plan(con: sqlite3.Connection, *, asof: date) -> int:
    row = con.execute("SELECT plan_id FROM retirement_plan WHERE name = 'Primary';").fetchone()
    if row is not None:
        return int(row["plan_id"])

    # Minimal default (user-provided profile)
    dob = "1995-03-30"
    plan_start_date = asof.isoformat()
    con.execute(
        """
        INSERT INTO retirement_plan(
          name, dob, plan_start_date, plan_start_assets,
          target_retirement_age, annual_spending_target, withdrawal_rate,
          assumed_annual_return, monthly_contribution, currency, active
        ) VALUES (
          'Primary', ?, ?, ?,
          55, 150000, 0.04,
          0.07, 0, 'USD', 1
        );
        """,
        (dob, plan_start_date, 0.0),
    )
    row2 = con.execute("SELECT plan_id FROM retirement_plan WHERE name = 'Primary';").fetchone()
    assert row2 is not None
    return int(row2["plan_id"])


def seed_example_retirement_plan(*, db_path: Path, asof: date) -> Dict[str, Any]:
    con = connect(db_path)
    try:
        plan_id = _ensure_default_plan(con, asof=asof)
        # If the plan start assets are 0, set them to current consolidated assets for a clean baseline.
        totals = consolidated_total_assets(con, asof=asof)
        if str(totals.get("ibkr_snapshot_status")) != "ok":
            con.commit()
            return {"seeded": True, "plan_id": plan_id, "asof": asof.isoformat(), "plan_start_updated": False}
        current_assets = float(totals["total"])
        con.execute(
            """
            UPDATE retirement_plan
            SET plan_start_date = ?,
                plan_start_assets = ?
            WHERE plan_id = ?
              AND (plan_start_assets = 0 OR plan_start_assets IS NULL);
            """,
            (asof.isoformat(), current_assets, plan_id),
        )
        con.commit()
        return {"seeded": True, "plan_id": plan_id, "asof": asof.isoformat(), "plan_start_updated": True}
    finally:
        con.close()


def _compute_eval(con: sqlite3.Connection, *, plan_id: int, asof: date, root: Path, timezone: str) -> RetirementEval:
    row = con.execute(
        """
        SELECT
          name, dob, plan_start_date, plan_start_assets,
          target_retirement_age, annual_spending_target, withdrawal_rate,
          assumed_annual_return, monthly_contribution
        FROM retirement_plan
        WHERE plan_id = ? AND active = 1;
        """,
        (plan_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Active retirement_plan not found: {plan_id}")

    dob = date.fromisoformat(str(row["dob"]))
    plan_start_date = date.fromisoformat(str(row["plan_start_date"]))
    plan_start_assets = float(row["plan_start_assets"])
    assumed_annual_return = float(row["assumed_annual_return"])
    monthly_contribution_plan = float(row["monthly_contribution"])
    annual_spending = float(row["annual_spending_target"])
    withdrawal_rate = float(row["withdrawal_rate"])
    target_age = int(row["target_retirement_age"])

    totals = consolidated_total_assets(con, asof=asof)
    ctx = evaluation_context(totals=totals, asof=asof, root=root, timezone=timezone)
    metrics_full = retirement_metrics_allowed(ctx["evaluation_state"])
    current_assets = float(totals["total"])

    # Effective planned monthly contribution:
    # - If the retirement plan sets it, use it.
    # - Otherwise, fall back to the latest manual snapshot's actual contribution (V1 manual-first workflow).
    srow = con.execute(
        """
        SELECT monthly_contribution_actual
        FROM manual_snapshot_daily
        WHERE asof_date = ?;
        """,
        (asof.isoformat(),),
    ).fetchone()
    monthly_contribution_actual = float(srow["monthly_contribution_actual"] or 0.0) if srow is not None else 0.0
    monthly_contribution = monthly_contribution_plan if monthly_contribution_plan > 0 else monthly_contribution_actual

    tgt = target_net_worth(annual_spending_target=annual_spending, withdrawal_rate=withdrawal_rate)
    cur_age = age_years(dob=dob, asof=asof)
    years_to_retirement = max(0.0, float(target_age) - cur_age)
    months_to_retirement = int(round(years_to_retirement * 12.0))

    # 1M behavior horizon (manual contribution only; valid even when IBKR equity is missing)
    srow_1m = con.execute(
        """
        SELECT monthly_contribution_actual
        FROM manual_snapshot_daily
        WHERE asof_date = ?;
        """,
        (asof.isoformat(),),
    ).fetchone()
    actual_1m = float(srow_1m["monthly_contribution_actual"] or 0.0) if srow_1m is not None else 0.0
    expected_1m = float(monthly_contribution)
    ratio_1m = (actual_1m / expected_1m) if expected_1m > 0 else 1.0
    if ratio_1m >= 1.2:
        st_1m = "Ahead"
    elif ratio_1m >= 0.9:
        st_1m = "On Track"
    elif ratio_1m >= 0.7:
        st_1m = "Slightly Behind"
    else:
        st_1m = "Behind"
    horizon_1m: Dict[str, Any] = {"expected": expected_1m, "actual": actual_1m, "status": st_1m}

    if not metrics_full:
        if ctx["evaluation_state"] == EVALUATION_STALE:
            expl = (
                "This as-of date is outside the configured freshness window. "
                "Use a more recent date or adjust data_integrity.evaluation_stale_if_asof_older_than_days."
            )
        else:
            expl = (
                "Waiting for an IBKR snapshot for this date. Totals shown elsewhere may include non-IBKR balances only."
            )
        inputs_incomplete: Dict[str, Any] = {
            "plan": {
                "plan_id": plan_id,
                "name": str(row["name"]),
                "dob": str(row["dob"]),
                "plan_start_date": str(row["plan_start_date"]),
                "plan_start_assets": plan_start_assets,
                "target_retirement_age": target_age,
                "annual_spending_target": annual_spending,
                "withdrawal_rate": withdrawal_rate,
                "assumed_annual_return": assumed_annual_return,
                "monthly_contribution_plan": monthly_contribution_plan,
                "monthly_contribution_effective": monthly_contribution,
                "monthly_contribution_actual": monthly_contribution_actual,
                "age_years": cur_age,
            },
            "totals": totals,
            "asof": asof.isoformat(),
            "eval_complete": False,
            "eval_incomplete_reason": "ibkr_snapshot_missing"
            if ctx["evaluation_state"] != EVALUATION_STALE
            else "evaluation_stale",
            "evaluation_state": ctx["evaluation_state"],
            "data_freshness": dict(ctx["data_freshness"]),
            "partial_data": True,
        }
        return RetirementEval(
            target_net_worth=tgt,
            current_assets=current_assets,
            expected_assets_today=0.0,
            track_ratio=1.0,
            progress_pct=0.0,
            delta_assets=0.0,
            status="unavailable",
            status_explanation=expl,
            required_monthly_contribution=0.0,
            horizons={},
            inputs=inputs_incomplete,
        )

    expected_today = expected_assets_today_from_anchor(
        plan_start_assets=plan_start_assets,
        plan_start_date=plan_start_date,
        asof=asof,
        monthly_contribution=monthly_contribution,
        annual_return=assumed_annual_return,
    )
    track_ratio = float(current_assets / expected_today) if expected_today > 0 else 1.0
    progress_pct = float(current_assets / tgt) if tgt > 0 else 0.0
    delta_assets = float(current_assets - expected_today)
    status = classify_status(ratio=track_ratio, age=cur_age)
    expl = status_explanation(status=status, age=cur_age)

    required = solve_required_monthly_contribution(
        current_assets=current_assets,
        annual_return=assumed_annual_return,
        months_to_target=months_to_retirement,
        target_value=tgt,
    )

    base_horizons = horizons_payload(
        current_assets=current_assets,
        monthly_contribution=monthly_contribution,
        annual_return=assumed_annual_return,
        target_value=tgt,
        months_to_retirement=months_to_retirement,
    )

    months_since_start = months_between(plan_start_date, asof)
    horizons_out = {}
    for key in ("1y", "5y", "10y", "retirement"):
        h = base_horizons.get(key, {})
        projected = float(h.get("projected_value", 0.0))
        m = int(h.get("months", 0))
        expected_from_plan = future_value(
            current_assets=plan_start_assets,
            monthly_contribution=monthly_contribution,
            annual_return=assumed_annual_return,
            months=months_since_start + m,
        )
        ratio = projected / expected_from_plan if expected_from_plan > 0 else 1.0
        horizons_out[key] = {
            "months": m,
            "projected_value": projected,
            "status": classify_status(ratio=ratio, age=cur_age),
        }

    horizons_out["1m"] = horizon_1m

    inputs: Dict[str, Any] = {
        "plan": {
            "plan_id": plan_id,
            "name": str(row["name"]),
            "dob": str(row["dob"]),
            "plan_start_date": str(row["plan_start_date"]),
            "plan_start_assets": plan_start_assets,
            "target_retirement_age": target_age,
            "annual_spending_target": annual_spending,
            "withdrawal_rate": withdrawal_rate,
            "assumed_annual_return": assumed_annual_return,
            "monthly_contribution_plan": monthly_contribution_plan,
            "monthly_contribution_effective": monthly_contribution,
            "monthly_contribution_actual": monthly_contribution_actual,
            "age_years": cur_age,
        },
        "totals": totals,
        "asof": asof.isoformat(),
        "eval_complete": True,
        "evaluation_state": EVALUATION_FULL,
        "data_freshness": dict(ctx["data_freshness"]),
        "partial_data": False,
    }

    horizons = horizons_out

    return RetirementEval(
        target_net_worth=tgt,
        current_assets=current_assets,
        expected_assets_today=expected_today,
        track_ratio=track_ratio,
        progress_pct=progress_pct,
        delta_assets=delta_assets,
        status=status,
        status_explanation=expl,
        required_monthly_contribution=float(required),
        horizons=horizons,
        inputs=inputs,
    )


def refresh_retirement(*, root: Path, db_path: Path, asof: date, plan_name: str = "Primary") -> Dict[str, Any]:
    con = connect(db_path)
    try:
        row = con.execute("SELECT plan_id FROM retirement_plan WHERE name = ? AND active = 1;", (plan_name,)).fetchone()
        if row is None:
            plan_id = _ensure_default_plan(con, asof=asof)
        else:
            plan_id = int(row["plan_id"])

        cfg = load_configs(root=root)
        ev = _compute_eval(con, plan_id=plan_id, asof=asof, root=root, timezone=cfg.app.timezone)
        ev, sanity_warnings = retirement_eval_sanity_check(ev)
        inputs_out = dict(ev.inputs) if isinstance(ev.inputs, dict) else {}
        inputs_out["status_explanation"] = ev.status_explanation
        ev = replace(ev, inputs=inputs_out)
        inp_eval = ev.inputs if isinstance(ev.inputs, dict) else {}
        opportunity_json: str | None
        if str(inp_eval.get("evaluation_state")) != "FULL":
            opportunity_json = None
        else:
            opportunity_json = opportunity_json_for_eval(
                con=con, root=root, asof=asof, current_assets=float(ev.current_assets)
            )
        con.execute(
            """
            INSERT INTO retirement_eval_daily(
              plan_id, asof_date,
              current_assets, target_net_worth, expected_assets_today,
              track_ratio, progress_pct, delta_assets,
              status, required_monthly_contribution,
              horizons_json, inputs_json, opportunity_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(plan_id, asof_date) DO UPDATE SET
              current_assets=excluded.current_assets,
              target_net_worth=excluded.target_net_worth,
              expected_assets_today=excluded.expected_assets_today,
              track_ratio=excluded.track_ratio,
              progress_pct=excluded.progress_pct,
              delta_assets=excluded.delta_assets,
              status=excluded.status,
              required_monthly_contribution=excluded.required_monthly_contribution,
              horizons_json=excluded.horizons_json,
              inputs_json=excluded.inputs_json,
              opportunity_json=excluded.opportunity_json;
            """,
            (
                plan_id,
                asof.isoformat(),
                ev.current_assets,
                ev.target_net_worth,
                ev.expected_assets_today,
                ev.track_ratio,
                ev.progress_pct,
                ev.delta_assets,
                ev.status,
                ev.required_monthly_contribution,
                json.dumps(ev.horizons, sort_keys=True),
                json.dumps(ev.inputs, sort_keys=True),
                opportunity_json,
            ),
        )
        con.commit()
        return {
            "plan_id": plan_id,
            "asof": asof.isoformat(),
            "status": ev.status,
            "progress_pct": ev.progress_pct,
            "track_ratio": ev.track_ratio,
            "sanity_warnings": sanity_warnings,
        }
    finally:
        con.close()

