from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any, Dict, Optional, Tuple


def manual_snapshot_row(con: sqlite3.Connection, *, asof: date) -> Optional[Dict[str, Any]]:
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
    return dict(row)

def manual_snapshot_non_ibkr_totals(*, snap: Dict[str, Any]) -> Tuple[float, Dict[str, float]]:
    robinhood = float(snap["robinhood_total"])
    managed = float(snap["managed_total"])
    boa = float(snap["boa_cash"])
    chase = float(snap["chase_cash"])
    total = robinhood + managed + boa + chase
    return (
        float(total),
        {
            "Robinhood": float(robinhood),
            "Managed": float(managed),
            "BoA cash": float(boa),
            "Chase cash": float(chase),
        },
    )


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


def latest_ibkr_cash(con: sqlite3.Connection, *, asof: date) -> Tuple[float, Dict[str, float]]:
    rows = con.execute(
        """
        SELECT a.account_alias, s.cash
        FROM ibkr_snapshot_daily s
        JOIN ibkr_account a ON a.ibkr_account_id = s.ibkr_account_id
        WHERE s.asof_date = ?
        ORDER BY a.account_alias ASC;
        """,
        (asof.isoformat(),),
    ).fetchall()

    by_alias: Dict[str, float] = {str(r[0]): float(r[1] or 0.0) for r in rows}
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


def consolidated_liquid_cash(con: sqlite3.Connection, *, asof: date) -> Dict[str, Any]:
    """
    V1 liquid cash (opportunity readiness):
    - Bank cash: BoA + Chase from manual_snapshot_daily when a row exists; otherwise 0.
    - IBKR cash: sum(ibkr_snapshot_daily.cash) for the as-of date when snapshots exist; otherwise 0.
    """
    snap = manual_snapshot_row(con, asof=asof)
    bank_cash = 0.0
    if snap is not None:
        bank_cash = float(snap["boa_cash"] or 0.0) + float(snap["chase_cash"] or 0.0)

    ibkr_cash_total, ibkr_cash_by_alias = latest_ibkr_cash(con, asof=asof)
    total_cash = float(bank_cash + ibkr_cash_total)
    return {
        "total_cash": total_cash,
        "bank_cash": float(bank_cash),
        "ibkr_cash": float(ibkr_cash_total),
        "ibkr_cash_breakdown": ibkr_cash_by_alias,
    }


def consolidated_total_assets(con: sqlite3.Connection, *, asof: date) -> Dict[str, float]:
    """
    V1 (HYBRID mode) explicit source-of-truth rules:

    - IBKR total: prefer `ibkr_snapshot_daily` for the as-of date.
      Fallback: `manual_snapshot_daily.ibkr_total` if no IBKR snapshot exists for that date.

    - Non-IBKR balances (Robinhood/Managed/BoA/Chase): prefer `manual_snapshot_daily` for the as-of date.
      Fallback: legacy `manual_balance` rows for that date.
    """
    snap = manual_snapshot_row(con, asof=asof)

    ibkr_total_from_ibkr, ibkr_breakdown_from_ibkr = latest_ibkr_total_equity(con, asof=asof)
    if ibkr_total_from_ibkr > 0:
        ibkr_total = float(ibkr_total_from_ibkr)
        ibkr_breakdown = ibkr_breakdown_from_ibkr
    elif snap is not None:
        ibkr_total = float(snap["ibkr_total"])
        ibkr_breakdown = {"IBKR": float(ibkr_total)}
    else:
        ibkr_total = 0.0
        ibkr_breakdown = {}

    if snap is not None:
        manual_total, manual_breakdown = manual_snapshot_non_ibkr_totals(snap=snap)
    else:
        manual_total, manual_breakdown = latest_manual_total(con, asof=asof)

    return {
        "total": float(ibkr_total + manual_total),
        "ibkr_total": float(ibkr_total),
        "manual_total": float(manual_total),
        "ibkr_breakdown": ibkr_breakdown,
        "manual_breakdown": manual_breakdown,
    }
