from __future__ import annotations

from datetime import date
from pathlib import Path

from inv.dashboard.services.snapshot_service import is_ibkr_complete_for_date
from inv.dashboard.totals import consolidated_total_assets, is_ibkr_complete
from inv.db.connect import connect
from inv.db.migrate import migrate


def _migrate_tmp(db_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    migrations_dir = root / "migrations"
    migrate(db_path, migrations_dir)


def test_ibkr_equity_from_snapshot_only_manual_ibkr_total_ignored(tmp_path: Path) -> None:
    db_path = tmp_path / "t.sqlite3"
    _migrate_tmp(db_path)
    con = connect(db_path)
    try:
        asof = date(2026, 4, 15).isoformat()

        # IBKR snapshot exists for as-of date
        con.execute("INSERT INTO ibkr_account(account_alias, base_currency) VALUES ('MAIN','USD');")
        ibkr_id = con.execute("SELECT ibkr_account_id FROM ibkr_account WHERE account_alias='MAIN';").fetchone()["ibkr_account_id"]
        con.execute(
            "INSERT INTO ibkr_snapshot_daily(ibkr_account_id, asof_date, total_equity, cash, raw_json) VALUES (?, ?, ?, 0, ?);",
            (ibkr_id, asof, 100.0, "{}"),
        )

        # Manual snapshot also exists; ibkr_total must never affect consolidation when IBKR snapshots exist
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (asof, 999.0, 10.0, 20.0, 1.0, 2.0, 0.0),
        )
        con.commit()

        d = date.fromisoformat(asof)
        assert is_ibkr_complete(con, asof=d) is True
        assert is_ibkr_complete_for_date(db_path=db_path, asof_date=d) is True
        totals = consolidated_total_assets(con, asof=d)
        assert totals["ibkr_total"] == 100.0
        assert totals["manual_total"] == 33.0
        assert totals["total"] == 133.0
        assert totals["ibkr_snapshot_status"] == "ok"
        assert totals["data_gaps"] == []
    finally:
        con.close()


def test_no_ibkr_snapshot_rows_ibkr_zero_and_gap_flag(tmp_path: Path) -> None:
    db_path = tmp_path / "t2.sqlite3"
    _migrate_tmp(db_path)
    con = connect(db_path)
    try:
        asof = date(2026, 4, 15).isoformat()
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (asof, 111.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        )
        con.commit()

        d = date.fromisoformat(asof)
        assert is_ibkr_complete(con, asof=d) is False
        assert is_ibkr_complete_for_date(db_path=db_path, asof_date=d) is False
        totals = consolidated_total_assets(con, asof=d)
        assert totals["ibkr_total"] == 0.0
        assert totals["manual_total"] == 0.0
        assert totals["total"] == 0.0
        assert totals["ibkr_snapshot_status"] == "missing_for_asof"
        assert "ibkr_snapshot_missing" in totals["data_gaps"]
    finally:
        con.close()


def test_ibkr_snapshot_present_allows_zero_equity(tmp_path: Path) -> None:
    db_path = tmp_path / "t3.sqlite3"
    _migrate_tmp(db_path)
    con = connect(db_path)
    try:
        asof = date(2026, 4, 15).isoformat()
        con.execute("INSERT INTO ibkr_account(account_alias, base_currency) VALUES ('MAIN','USD');")
        ibkr_id = con.execute("SELECT ibkr_account_id FROM ibkr_account WHERE account_alias='MAIN';").fetchone()["ibkr_account_id"]
        con.execute(
            "INSERT INTO ibkr_snapshot_daily(ibkr_account_id, asof_date, total_equity, cash, raw_json) VALUES (?, ?, ?, 0, ?);",
            (ibkr_id, asof, 0.0, "{}"),
        )
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, 999.0, 5.0, 0.0, 0.0, 0.0, 0.0);
            """,
            (asof,),
        )
        con.commit()

        totals = consolidated_total_assets(con, asof=date.fromisoformat(asof))
        assert totals["ibkr_total"] == 0.0
        assert totals["manual_total"] == 5.0
        assert totals["total"] == 5.0
        assert totals["ibkr_snapshot_status"] == "ok"
        assert totals["data_gaps"] == []
    finally:
        con.close()

