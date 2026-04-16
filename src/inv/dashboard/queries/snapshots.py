from __future__ import annotations

import sqlite3
from typing import Any, Dict, Optional


def fetch_latest_manual_snapshot(con: sqlite3.Connection) -> Optional[Dict[str, Any]]:
    row = con.execute(
        """
        -- `ibkr_total` is legacy/deprecated. IBKR equity comes only from ibkr_snapshot_daily.
        SELECT asof_date, robinhood_total, managed_total, boa_cash, chase_cash,
               monthly_contribution_actual, updated_at
        FROM manual_snapshot_daily
        ORDER BY asof_date DESC
        LIMIT 1;
        """
    ).fetchone()
    if row is None:
        return None
    return dict(row)


def fetch_manual_snapshot_for_asof(con: sqlite3.Connection, *, asof_date: str) -> Optional[Dict[str, Any]]:
    row = con.execute(
        """
        -- `ibkr_total` is legacy/deprecated. IBKR equity comes only from ibkr_snapshot_daily.
        SELECT asof_date, robinhood_total, managed_total, boa_cash, chase_cash,
               monthly_contribution_actual, updated_at
        FROM manual_snapshot_daily
        WHERE asof_date = ?;
        """,
        (asof_date,),
    ).fetchone()
    if row is None:
        return None
    return dict(row)


def upsert_manual_snapshot(
    con: sqlite3.Connection,
    *,
    asof_date: str,
    ibkr_total: float,
    robinhood_total: float,
    managed_total: float,
    boa_cash: float,
    chase_cash: float,
    monthly_contribution_actual: float,
    notes: Optional[str],
) -> None:
    con.execute(
        """
        INSERT INTO manual_snapshot_daily(
          asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash,
          monthly_contribution_actual, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(asof_date) DO UPDATE SET
          ibkr_total=excluded.ibkr_total,
          robinhood_total=excluded.robinhood_total,
          managed_total=excluded.managed_total,
          boa_cash=excluded.boa_cash,
          chase_cash=excluded.chase_cash,
          monthly_contribution_actual=excluded.monthly_contribution_actual,
          notes=excluded.notes;
        """,
        (
            asof_date,
            float(ibkr_total),
            float(robinhood_total),
            float(managed_total),
            float(boa_cash),
            float(chase_cash),
            float(monthly_contribution_actual),
            notes,
        ),
    )

