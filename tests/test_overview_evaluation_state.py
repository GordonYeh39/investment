from __future__ import annotations

from datetime import date
from pathlib import Path

from inv.dashboard.services.overview_service import get_overview
from inv.dashboard.services.retirement_overview_service import get_retirement_overview
from inv.db.connect import connect
from inv.db.migrate import migrate
from inv.retirement.refresh import refresh_retirement, seed_example_retirement_plan


def _migrate(db_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    migrate(db_path, root / "migrations")


def test_overview_partial_no_ibkr_retirement_unavailable(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "ov1.sqlite3"
    _migrate(db_path)
    asof_d = date(2026, 4, 15)
    asof = asof_d.isoformat()
    con = connect(db_path)
    try:
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, 0, 1000, 0, 0, 0, 0);
            """,
            (asof,),
        )
        con.commit()
    finally:
        con.close()

    o = get_overview(root=root, db_path=db_path, asof=asof_d)
    assert o.evaluation_state == "PARTIAL_NO_IBKR"
    assert o.has_ibkr is False
    assert o.data_freshness.has_ibkr is False
    assert o.retirement["available"] is False
    assert o.retirement["reason"] == "missing_ibkr"
    assert o.retirement.get("flag") == "partial_data"

    r = get_retirement_overview(db_path=db_path, asof=asof_d, root=root)
    assert r["available"] is False
    assert r["reason"] == "missing_ibkr"


def test_overview_full_when_ibkr_present(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "ov2.sqlite3"
    _migrate(db_path)
    asof_d = date(2026, 4, 15)
    asof = asof_d.isoformat()
    con = connect(db_path)
    try:
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, 0, 1000, 0, 0, 0, 500);
            """,
            (asof,),
        )
        con.execute("INSERT INTO ibkr_account(account_alias, base_currency) VALUES ('MAIN','USD');")
        ibkr_id = con.execute("SELECT ibkr_account_id FROM ibkr_account WHERE account_alias='MAIN';").fetchone()["ibkr_account_id"]
        con.execute(
            "INSERT INTO ibkr_snapshot_daily(ibkr_account_id, asof_date, total_equity, cash, raw_json) VALUES (?, ?, ?, ?, ?);",
            (ibkr_id, asof, 50_000.0, 1_000.0, "{}"),
        )
        con.commit()
    finally:
        con.close()

    seed_example_retirement_plan(db_path=db_path, asof=asof_d)
    refresh_retirement(root=root, db_path=db_path, asof=asof_d)

    o = get_overview(root=root, db_path=db_path, asof=asof_d)
    assert o.evaluation_state == "FULL"
    assert o.has_ibkr is True
    assert o.data_freshness.has_ibkr is True
    assert o.data_freshness.ibkr_date == asof
    assert o.retirement.get("available") is True
    assert o.retirement.get("progress_pct") is not None
