from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Dict

from inv.db.connect import connect
from inv.dashboard.refresh import refresh_dashboard
from inv.dashboard.totals import is_ibkr_complete as _is_ibkr_complete_sql
from inv.retirement.refresh import refresh_retirement

from inv.dashboard.queries.snapshots import fetch_latest_manual_snapshot, fetch_manual_snapshot_for_asof, upsert_manual_snapshot


def is_ibkr_complete_for_date(*, db_path: Path, asof_date: date) -> bool:
    """
    True when `ibkr_snapshot_daily` has at least one row for `asof_date`.
    Delegates to `inv.dashboard.totals.is_ibkr_complete` (single SQL definition).
    """
    con = connect(db_path)
    try:
        return _is_ibkr_complete_sql(con, asof=asof_date)
    finally:
        con.close()


def get_latest_snapshot(*, db_path: Path) -> Dict[str, Any]:
    con = connect(db_path)
    try:
        row = fetch_latest_manual_snapshot(con)
        if row is None:
            return {"exists": False}
        return {"exists": True, **row}
    finally:
        con.close()


def get_snapshot_for_asof(*, db_path: Path, asof_date: str) -> Dict[str, Any]:
    con = connect(db_path)
    try:
        row = fetch_manual_snapshot_for_asof(con, asof_date=asof_date)
        if row is None:
            return {"exists": False, "asof_date": asof_date}
        return {"exists": True, **row}
    finally:
        con.close()


def upsert_snapshot_and_refresh(
    *,
    root: Path,
    db_path: Path,
    asof_date: str,
    robinhood_total: float,
    managed_total: float,
    boa_cash: float,
    chase_cash: float,
    monthly_contribution_actual: float,
    notes: str | None,
) -> Dict[str, Any]:
    con = connect(db_path)
    try:
        # IBKR totals come only from ingestion (`ibkr_snapshot_daily`). Column `ibkr_total` is legacy NOT NULL; store 0.
        upsert_manual_snapshot(
            con,
            asof_date=asof_date,
            ibkr_total=0.0,
            robinhood_total=robinhood_total,
            managed_total=managed_total,
            boa_cash=boa_cash,
            chase_cash=chase_cash,
            monthly_contribution_actual=monthly_contribution_actual,
            notes=notes,
        )
        con.commit()
    finally:
        con.close()

    # One-shot: materialize everything for this asof (fast + deterministic)
    asof_d = date.fromisoformat(asof_date)
    dash_stats = refresh_dashboard(root=root, db_path=db_path, asof=asof_d)
    ret_stats = refresh_retirement(root=root, db_path=db_path, asof=asof_d)
    return {"status": "ok", "asof_date": asof_date, "dashboard": dash_stats, "retirement": ret_stats}

