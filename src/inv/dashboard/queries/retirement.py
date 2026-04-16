from __future__ import annotations

import sqlite3
from datetime import date
from typing import Optional


def fetch_retirement_eval_daily(con: sqlite3.Connection, *, plan_name: str, asof: date) -> Optional[sqlite3.Row]:
    return con.execute(
        """
        SELECT p.name, e.asof_date, e.current_assets, e.target_net_worth, e.expected_assets_today,
               e.track_ratio, e.progress_pct, e.delta_assets, e.status,
               e.required_monthly_contribution, e.horizons_json, e.inputs_json, e.opportunity_json
        FROM retirement_eval_daily e
        JOIN retirement_plan p ON p.plan_id = e.plan_id
        WHERE p.name = ? AND e.asof_date = ?;
        """,
        (plan_name, asof.isoformat()),
    ).fetchone()


def fetch_retirement_opportunity_json(con: sqlite3.Connection, *, plan_name: str, asof: date) -> Optional[str]:
    row = con.execute(
        """
        SELECT e.opportunity_json
        FROM retirement_eval_daily e
        JOIN retirement_plan p ON p.plan_id = e.plan_id
        WHERE p.name = ? AND e.asof_date = ?;
        """,
        (plan_name, asof.isoformat()),
    ).fetchone()
    if row is None or row["opportunity_json"] is None:
        return None
    return str(row["opportunity_json"])


def fetch_cashflow_sums(con: sqlite3.Connection, *, start_exclusive: str, end_inclusive: str) -> dict[str, float]:
    row = con.execute(
        """
        SELECT
          SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END) AS inflows,
          SUM(CASE WHEN amount < 0 THEN amount ELSE 0 END) AS outflows
        FROM cashflow_entry
        WHERE entry_date > ? AND entry_date <= ?;
        """,
        (start_exclusive, end_inclusive),
    ).fetchone()
    if row is None:
        return {"inflows": 0.0, "outflows": 0.0}
    return {"inflows": float(row["inflows"] or 0.0), "outflows": float(row["outflows"] or 0.0)}

