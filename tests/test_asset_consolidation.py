from __future__ import annotations

from datetime import date
from pathlib import Path

from inv.dashboard.totals import consolidated_total_assets
from inv.db.connect import connect
from inv.db.migrate import migrate


def _migrate_tmp(db_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    migrations_dir = root / "migrations"
    migrate(db_path, migrations_dir)


def test_hybrid_prefers_ibkr_snapshot_over_manual_snapshot_ibkr_total(tmp_path: Path) -> None:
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

        # Manual snapshot also exists, but its ibkr_total should NOT override IBKR ingestion in HYBRID mode
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (asof, 999.0, 10.0, 20.0, 1.0, 2.0, 0.0),
        )
        con.commit()

        totals = consolidated_total_assets(con, asof=date.fromisoformat(asof))
        assert totals["ibkr_total"] == 100.0
        assert totals["manual_total"] == 33.0
        assert totals["total"] == 133.0
    finally:
        con.close()


def test_hybrid_falls_back_to_manual_snapshot_ibkr_when_no_ibkr_snapshot(tmp_path: Path) -> None:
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

        totals = consolidated_total_assets(con, asof=date.fromisoformat(asof))
        assert totals["ibkr_total"] == 111.0
        assert totals["manual_total"] == 0.0
        assert totals["total"] == 111.0
    finally:
        con.close()

