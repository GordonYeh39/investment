from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

from inv.config import load_configs
from inv.dashboard.evaluation_state import EVALUATION_FULL, evaluation_context
from inv.dashboard.totals import consolidated_total_assets
from inv.db.connect import connect
from inv.dashboard.queries.overview import (
    fetch_cashflow_sums,
    fetch_goal_eval_rows,
    fetch_important_events,
    fetch_latest_signal_daily,
)
from inv.dashboard.queries.retirement import fetch_retirement_opportunity_json
from inv.dashboard.services.retirement_overview_service import get_retirement_overview
from inv.dashboard.viewmodels.overview_vm import build_overview_response


def get_overview(*, root: Path, db_path: Path, asof: date) -> object:
    con: sqlite3.Connection = connect(db_path)
    try:
        totals = consolidated_total_assets(con, asof=asof)
        cfg = load_configs(root=root)
        ctx = evaluation_context(totals=totals, asof=asof, root=root, timezone=cfg.app.timezone)
        goal_rows = fetch_goal_eval_rows(con, asof=asof)

        window = 30
        start = asof - timedelta(days=window)
        cf = fetch_cashflow_sums(con, start_exclusive=start, end_inclusive=asof)

        important_rows = fetch_important_events(con, asof=asof, limit=25)
        sig_row = fetch_latest_signal_daily(con, asof=asof)
        opportunity_json = fetch_retirement_opportunity_json(con, plan_name="Primary", asof=asof)

        if ctx["evaluation_state"] == EVALUATION_FULL:
            retirement = get_retirement_overview(db_path=db_path, asof=asof, plan_name="Primary", root=root)
        else:
            retirement = {
                "available": False,
                "reason": "missing_ibkr" if ctx["evaluation_state"] == "PARTIAL_NO_IBKR" else "stale",
                "flag": "partial_data",
                "status_explanation": (
                    "Retirement progress unavailable: add an IBKR snapshot for this date."
                    if ctx["evaluation_state"] == "PARTIAL_NO_IBKR"
                    else "Retirement progress unavailable: evaluation date is outside the configured freshness window."
                ),
            }

        return build_overview_response(
            root=root,
            asof_date=asof.isoformat(),
            totals=totals,
            evaluation_state=ctx["evaluation_state"],
            data_freshness=dict(ctx["data_freshness"]),
            retirement=retirement,
            goal_rows=goal_rows,
            cashflow_window_days=window,
            inflows=float(cf["inflows"]),
            outflows=float(cf["outflows"]),
            important_rows=important_rows,
            signal_row=sig_row,
            opportunity_json=opportunity_json,
        )
    finally:
        con.close()

