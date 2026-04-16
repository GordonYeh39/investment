from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any, Dict, List, Optional


def fetch_latest_snapshot_meta(con: sqlite3.Connection) -> Optional[Dict[str, Any]]:
    row = con.execute(
        """
        SELECT asof_date, updated_at
        FROM manual_snapshot_daily
        ORDER BY asof_date DESC
        LIMIT 1;
        """
    ).fetchone()
    return dict(row) if row is not None else None


def fetch_goal_eval_rows(con: sqlite3.Connection, *, asof: date) -> List[sqlite3.Row]:
    return con.execute(
        """
        SELECT g.goal_id, g.name, g.target_amount, e.expected_amount, e.actual_total_assets, e.progress_pct, e.status, e.gap_amount, e.required_monthly_contribution
        FROM goal_eval_daily e
        JOIN financial_goal g ON g.goal_id = e.goal_id
        WHERE e.asof_date = ?
        ORDER BY g.goal_id ASC;
        """,
        (asof.isoformat(),),
    ).fetchall()


def fetch_cashflow_sums(con: sqlite3.Connection, *, start_exclusive: date, end_inclusive: date) -> Dict[str, float]:
    row = con.execute(
        """
        SELECT
          SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END) AS inflows,
          SUM(CASE WHEN amount < 0 THEN amount ELSE 0 END) AS outflows
        FROM cashflow_entry
        WHERE entry_date > ? AND entry_date <= ?;
        """,
        (start_exclusive.isoformat(), end_inclusive.isoformat()),
    ).fetchone()
    if row is None:
        return {"inflows": 0.0, "outflows": 0.0}
    return {"inflows": float(row["inflows"] or 0.0), "outflows": float(row["outflows"] or 0.0)}


def fetch_important_events(con: sqlite3.Connection, *, asof: date, limit: int = 25) -> List[sqlite3.Row]:
    return con.execute(
        """
        SELECT asof_date, kind, severity, title, details_json
        FROM important_event
        WHERE asof_date = ?
        ORDER BY CASE severity WHEN 'major' THEN 0 WHEN 'notice' THEN 1 ELSE 2 END ASC, event_id ASC
        LIMIT ?;
        """,
        (asof.isoformat(), int(limit)),
    ).fetchall()


def fetch_latest_signal_daily(con: sqlite3.Connection, *, asof: date) -> Optional[sqlite3.Row]:
    return con.execute(
        """
        SELECT sd.asof_date, sd.state, sd.score, sd.triggered_json
        FROM signal_daily sd
        JOIN signal_run sr ON sr.signal_run_id = sd.signal_run_id
        WHERE sd.asof_date = ? AND sr.status = 'success'
        ORDER BY sr.finished_at DESC
        LIMIT 1;
        """,
        (asof.isoformat(),),
    ).fetchone()

