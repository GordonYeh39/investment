from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from inv.db.connect import connect
from inv.db.migrate import migrate
from inv.retirement.refresh import refresh_retirement, seed_example_retirement_plan
from inv.retirement.service import build_retirement_dashboard_payload, retirement_eval_complete_from_inputs


def test_refresh_without_ibkr_marks_eval_incomplete_and_nulls_opportunity(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "partial.sqlite3"
    migrate(db_path, root / "migrations")
    asof_d = date(2026, 4, 15)
    asof = asof_d.isoformat()
    con = connect(db_path)
    try:
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, 0, 10, 0, 0, 0, 500);
            """,
            (asof,),
        )
        con.commit()
    finally:
        con.close()

    seed_example_retirement_plan(db_path=db_path, asof=asof_d)
    refresh_retirement(root=root, db_path=db_path, asof=asof_d)

    con = connect(db_path)
    try:
        row = con.execute(
            """
            SELECT e.horizons_json, e.inputs_json, e.opportunity_json, e.status, e.progress_pct, e.required_monthly_contribution
            FROM retirement_eval_daily e
            JOIN retirement_plan p ON p.plan_id = e.plan_id
            WHERE p.name = 'Primary' AND e.asof_date = ?;
            """,
            (asof,),
        ).fetchone()
        assert row is not None
        assert row["opportunity_json"] is None
        assert str(row["status"]) == "unavailable"
        assert float(row["progress_pct"]) == 0.0
        assert float(row["required_monthly_contribution"]) == 0.0
        inputs = json.loads(str(row["inputs_json"]))
        assert inputs.get("eval_complete") is False
        assert inputs.get("partial_data") is True
        assert inputs.get("evaluation_state") == "PARTIAL_NO_IBKR"
        assert retirement_eval_complete_from_inputs(inputs) is False
        hz = json.loads(str(row["horizons_json"]))
        assert hz == {}
    finally:
        con.close()


def test_dashboard_payload_does_not_emit_actionable_progress_when_incomplete(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "partial2.sqlite3"
    migrate(db_path, root / "migrations")
    asof_d = date(2026, 4, 15)
    asof = asof_d.isoformat()
    con = connect(db_path)
    try:
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, 0, 10, 0, 0, 0, 500);
            """,
            (asof,),
        )
        con.commit()
    finally:
        con.close()

    seed_example_retirement_plan(db_path=db_path, asof=asof_d)
    refresh_retirement(root=root, db_path=db_path, asof=asof_d)

    con = connect(db_path)
    try:
        row = con.execute(
            """
            SELECT e.asof_date, e.current_assets, e.target_net_worth, e.progress_pct, e.status,
                   e.required_monthly_contribution, e.horizons_json, e.inputs_json
            FROM retirement_eval_daily e
            JOIN retirement_plan p ON p.plan_id = e.plan_id
            WHERE p.name = 'Primary' AND e.asof_date = ?;
            """,
            (asof,),
        ).fetchone()
        assert row is not None
        out = build_retirement_dashboard_payload(
            row=row,
            asof_d=asof_d,
            cashflow_window_days=30,
            inflows=0.0,
            outflows=0.0,
        )
        assert out["eval_complete"] is False
        assert out["available"] is False
        assert out.get("flag") == "partial_data"
        assert out["progress_pct"] is None
        assert out["required_monthly_contribution"] is None
        assert out["action_layer"]["primary"] == "unavailable"
        assert out["growth_velocity"] is None
        assert out["scenario_analysis"] is None
        assert out["horizons"] == {}
    finally:
        con.close()
