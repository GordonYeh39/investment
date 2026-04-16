from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

from inv.dashboard.totals import consolidated_total_assets
from inv.db.connect import connect
from inv.dashboard.queries.overview import (
    fetch_cashflow_sums,
    fetch_goal_eval_rows,
    fetch_important_events,
    fetch_latest_signal_daily,
)
from inv.dashboard.queries.retirement import fetch_retirement_opportunity_json
from inv.dashboard.viewmodels.overview_vm import build_overview_response


def get_overview(*, root: Path, db_path: Path, asof: date) -> object:
    con: sqlite3.Connection = connect(db_path)
    try:
        totals = consolidated_total_assets(con, asof=asof)
        goal_rows = fetch_goal_eval_rows(con, asof=asof)

        window = 30
        start = asof - timedelta(days=window)
        cf = fetch_cashflow_sums(con, start_exclusive=start, end_inclusive=asof)

        important_rows = fetch_important_events(con, asof=asof, limit=25)
        sig_row = fetch_latest_signal_daily(con, asof=asof)
        opportunity_json = fetch_retirement_opportunity_json(con, plan_name="Primary", asof=asof)

        return build_overview_response(
            root=root,
            asof_date=asof.isoformat(),
            totals=totals,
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

