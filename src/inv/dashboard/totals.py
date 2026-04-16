from __future__ import annotations

import sqlite3
from datetime import date
from typing import Dict, Optional, Tuple


def manual_snapshot_totals(con: sqlite3.Connection, *, asof: date) -> Optional[Dict[str, float]]:
    row = con.execute(
        """
        SELECT ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash
        FROM manual_snapshot_daily
        WHERE asof_date = ?;
        """,
        (asof.isoformat(),),
    ).fetchone()
    if row is None:
        return None

    ibkr = float(row["ibkr_total"])
    robinhood = float(row["robinhood_total"])
    managed = float(row["managed_total"])
    boa = float(row["boa_cash"])
    chase = float(row["chase_cash"])
    total = ibkr + robinhood + managed + boa + chase
    return {
        "total": float(total),
        "ibkr_total": float(ibkr),
        "manual_total": float(robinhood + managed + boa + chase),
        "ibkr_breakdown": {"IBKR": float(ibkr)},
        "manual_breakdown": {
            "Robinhood": float(robinhood),
            "Managed": float(managed),
            "BoA cash": float(boa),
            "Chase cash": float(chase),
        },
    }


def latest_ibkr_total_equity(con: sqlite3.Connection, *, asof: date) -> Tuple[float, Dict[str, float]]:
    rows = con.execute(
        """
        SELECT a.account_alias, s.total_equity
        FROM ibkr_snapshot_daily s
        JOIN ibkr_account a ON a.ibkr_account_id = s.ibkr_account_id
        WHERE s.asof_date = ?
        ORDER BY a.account_alias ASC;
        """,
        (asof.isoformat(),),
    ).fetchall()

    by_alias: Dict[str, float] = {str(r[0]): float(r[1]) for r in rows}
    return float(sum(by_alias.values())), by_alias


def latest_manual_total(con: sqlite3.Connection, *, asof: date) -> Tuple[float, Dict[str, float]]:
    rows = con.execute(
        """
        SELECT m.account_id, m.name, b.amount
        FROM manual_balance b
        JOIN manual_account m ON m.account_id = b.account_id
        WHERE b.asof_date = ?
        ORDER BY m.name ASC;
        """,
        (asof.isoformat(),),
    ).fetchall()

    by_name: Dict[str, float] = {}
    total = 0.0
    for account_id, name, amount in rows:
        _ = account_id
        amt = float(amount)
        by_name[str(name)] = amt
        total += amt
    return float(total), by_name


def consolidated_total_assets(con: sqlite3.Connection, *, asof: date) -> Dict[str, float]:
    # V1: manual snapshot is the source of truth when present.
    snap = manual_snapshot_totals(con, asof=asof)
    if snap is not None:
        return snap

    ibkr_total, ibkr_breakdown = latest_ibkr_total_equity(con, asof=asof)
    manual_total, manual_breakdown = latest_manual_total(con, asof=asof)
    return {
        "total": float(ibkr_total + manual_total),
        "ibkr_total": float(ibkr_total),
        "manual_total": float(manual_total),
        "ibkr_breakdown": ibkr_breakdown,
        "manual_breakdown": manual_breakdown,
    }
