from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from inv.dashboard.totals import consolidated_liquid_cash
from inv.db.connect import connect
from inv.db.migrate import migrate
from inv.retirement.refresh import refresh_retirement, seed_example_retirement_plan
from inv.retirement.service import (
    build_opportunity_payload,
    compute_deployable_capital,
    compute_dry_powder_ratio,
    compute_opportunity_readiness,
)


def test_compute_opportunity_thresholds() -> None:
    assert compute_opportunity_readiness(dry_powder_ratio=0.0) == "Low"
    assert compute_opportunity_readiness(dry_powder_ratio=0.029) == "Low"
    assert compute_opportunity_readiness(dry_powder_ratio=0.03) == "Limited"
    assert compute_opportunity_readiness(dry_powder_ratio=0.079) == "Limited"
    assert compute_opportunity_readiness(dry_powder_ratio=0.08) == "Ready"
    assert compute_opportunity_readiness(dry_powder_ratio=0.149) == "Ready"
    assert compute_opportunity_readiness(dry_powder_ratio=0.15) == "Strong"


def test_deployable_and_ratio() -> None:
    d = compute_deployable_capital(total_cash=20_000.0, emergency_cash_floor=15_000.0)
    assert d == 5_000.0
    assert compute_deployable_capital(total_cash=10_000.0, emergency_cash_floor=15_000.0) == 0.0
    r = compute_dry_powder_ratio(deployable_capital=5_000.0, current_assets=100_000.0)
    assert abs(r - 0.05) < 1e-9
    assert compute_dry_powder_ratio(deployable_capital=1.0, current_assets=0.0) == 0.0


def test_build_opportunity_payload_rounding() -> None:
    p = build_opportunity_payload(total_cash=22_222.226, current_assets=99_999.0, emergency_cash_floor=15_000.0)
    assert p["readiness"] == "Limited"
    assert p["deployable_capital"] == 7222.23


def test_consolidated_liquid_cash_manual_plus_ibkr(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "cash.sqlite3"
    migrate(db_path, root / "migrations")
    con = connect(db_path)
    try:
        asof = "2026-04-15"
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, 0, 0, 0, 1000, 2000, 0);
            """,
            (asof,),
        )
        con.execute("INSERT INTO ibkr_account(account_alias, base_currency) VALUES ('MAIN','USD');")
        ibkr_id = con.execute("SELECT ibkr_account_id FROM ibkr_account WHERE account_alias='MAIN';").fetchone()["ibkr_account_id"]
        con.execute(
            "INSERT INTO ibkr_snapshot_daily(ibkr_account_id, asof_date, total_equity, cash, raw_json) VALUES (?, ?, ?, ?, ?);",
            (ibkr_id, asof, 50_000.0, 7_500.0, "{}"),
        )
        con.commit()
        out = consolidated_liquid_cash(con, asof=date.fromisoformat(asof))
        assert out["bank_cash"] == 3_000.0
        assert out["ibkr_cash"] == 7_500.0
        assert out["total_cash"] == 10_500.0
    finally:
        con.close()


def test_refresh_retirement_writes_opportunity_json(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "ret.sqlite3"
    migrate(db_path, root / "migrations")
    asof_d = date(2026, 4, 15)
    asof = asof_d.isoformat()
    con = connect(db_path)
    try:
        con.execute(
            """
            INSERT INTO manual_snapshot_daily(asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash, monthly_contribution_actual)
            VALUES (?, 0, 0, 0, 20000, 5000, 0);
            """,
            (asof,),
        )
        con.execute("INSERT INTO ibkr_account(account_alias, base_currency) VALUES ('MAIN','USD');")
        ibkr_id = con.execute("SELECT ibkr_account_id FROM ibkr_account WHERE account_alias='MAIN';").fetchone()["ibkr_account_id"]
        con.execute(
            "INSERT INTO ibkr_snapshot_daily(ibkr_account_id, asof_date, total_equity, cash, raw_json) VALUES (?, ?, ?, ?, ?);",
            (ibkr_id, asof, 100_000.0, 5_000.0, "{}"),
        )
        con.commit()
    finally:
        con.close()

    seed_example_retirement_plan(db_path=db_path, asof=asof_d)
    refresh_retirement(root=root, db_path=db_path, asof=asof_d)

    con = connect(db_path)
    try:
        row = con.execute(
            """
            SELECT opportunity_json, current_assets
            FROM retirement_eval_daily e
            JOIN retirement_plan p ON p.plan_id = e.plan_id
            WHERE p.name = 'Primary' AND e.asof_date = ?;
            """,
            (asof,),
        ).fetchone()
        assert row is not None
        payload = json.loads(str(row["opportunity_json"]))
        assert set(payload.keys()) == {"deployable_capital", "dry_powder_ratio", "readiness"}
        assert float(payload["deployable_capital"]) >= 0.0
        ca = float(row["current_assets"])
        assert ca > 0
        assert abs(float(payload["dry_powder_ratio"]) - float(payload["deployable_capital"]) / ca) < 1e-5
    finally:
        con.close()
