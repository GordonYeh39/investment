from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any, Dict, List, Optional, Tuple


def manual_snapshot_row(con: sqlite3.Connection, *, asof: date) -> Optional[Dict[str, Any]]:
    row = con.execute(
        """
        -- `ibkr_total` is legacy/deprecated. IBKR equity comes only from ibkr_snapshot_daily.
        SELECT robinhood_total, managed_total, boa_cash, chase_cash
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


def ibkr_snapshot_row_count(con: sqlite3.Connection, *, asof: date) -> int:
    row = con.execute(
        "SELECT COUNT(*) AS n FROM ibkr_snapshot_daily WHERE asof_date = ?;",
        (asof.isoformat(),),
    ).fetchone()
    return int(row["n"] if row is not None else 0)


def is_ibkr_complete(con: sqlite3.Connection, *, asof: date) -> bool:
    """
    Canonical IBKR completeness for an as-of date: at least one `ibkr_snapshot_daily` row for `asof`.
    All other checks should derive from this (via consolidation) or call `is_ibkr_complete_from_totals`
    on the output of `consolidated_total_assets` for the same date.
    """
    return ibkr_snapshot_row_count(con, asof=asof) > 0


def is_ibkr_complete_from_totals(totals: Dict[str, Any]) -> bool:
    """True when ``totals`` came from ``consolidated_total_assets`` with IBKR rows present for that date."""
    return str(totals.get("ibkr_snapshot_status", "ok")) == "ok"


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


def consolidated_total_assets(con: sqlite3.Connection, *, asof: date) -> Dict[str, Any]:
    """
    Source-of-truth (V1):

    - IBKR: ONLY `ibkr_snapshot_daily.total_equity` rows for this as-of date (summed by account).
      If there are no IBKR snapshot rows for this date, IBKR contributes 0 and `ibkr_snapshot_status`
      is `missing_for_asof` (never substitute `manual_snapshot_daily.ibkr_total`).

    - Non-IBKR: Robinhood / managed / bank cash from `manual_snapshot_daily` when present; else
      legacy `manual_balance` for that date.
    """
    snap = manual_snapshot_row(con, asof=asof)

    ibkr_total_from_ibkr, ibkr_breakdown_from_ibkr = latest_ibkr_total_equity(con, asof=asof)
    if is_ibkr_complete(con, asof=asof):
        ibkr_total = float(ibkr_total_from_ibkr)
        ibkr_breakdown = ibkr_breakdown_from_ibkr
        ibkr_snapshot_status = "ok"
    else:
        ibkr_total = 0.0
        ibkr_breakdown = {}
        ibkr_snapshot_status = "missing_for_asof"

    if snap is not None:
        manual_total, manual_breakdown = manual_snapshot_non_ibkr_totals(snap=snap)
    else:
        manual_total, manual_breakdown = latest_manual_total(con, asof=asof)

    data_gaps: List[str] = []
    if ibkr_snapshot_status == "missing_for_asof":
        data_gaps.append("ibkr_snapshot_missing")

    return {
        "total": float(ibkr_total + manual_total),
        "ibkr_total": float(ibkr_total),
        "manual_total": float(manual_total),
        "ibkr_breakdown": ibkr_breakdown,
        "manual_breakdown": manual_breakdown,
        "ibkr_snapshot_status": ibkr_snapshot_status,
        "data_gaps": data_gaps,
    }
