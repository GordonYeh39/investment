from __future__ import annotations

from datetime import date
from pathlib import Path

from inv.db.connect import connect
from inv.db.migrate import migrate
from inv.db.repo import ensure_portfolio, upsert_asset
from inv.rules.engine import load_rules_bundle
from inv.rules.portfolio_rules import portfolio_findings


def test_portfolio_rules_are_deterministic(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]

    root = tmp_path / "investment"
    (root / "migrations").mkdir(parents=True)
    for mig in sorted((repo_root / "migrations").glob("*.sql")):
        (root / "migrations" / mig.name).write_text(mig.read_text(encoding="utf-8"), encoding="utf-8")

    db_path = root / "db.sqlite"
    migrate(db_path, root / "migrations")

    bundle = load_rules_bundle(repo_root)

    con = connect(db_path)
    try:
        portfolio_id = ensure_portfolio(con, name=bundle.rules.portfolio_name)

        # Minimal holdings: heavy tilt to one ETF to trigger concentration + drift findings
        spy = upsert_asset(con, symbol="SPY", asset_type="ETF", name=None)
        vti = upsert_asset(con, symbol="VTI", asset_type="ETF", name=None)
        cash = upsert_asset(con, symbol="CASH", asset_type="CASH", name=None)

        con.execute(
            """
            INSERT INTO asset_bucket_map(portfolio_id, asset_id, bucket)
            VALUES
              (?, ?, 'CORE_US_EQUITY'),
              (?, ?, 'CORE_US_EQUITY'),
              (?, ?, 'CASH');
            """,
            (
                portfolio_id,
                spy,
                portfolio_id,
                vti,
                portfolio_id,
                cash,
            ),
        )

        con.execute(
            """
            INSERT INTO allocation_target(portfolio_id, bucket, min_pct, target_pct, max_pct)
            VALUES
              (?, 'CORE_US_EQUITY', 0.45, 0.60, 0.75),
              (?, 'CASH', 0.00, 0.03, 0.10);
            """,
            (portfolio_id, portfolio_id),
        )

        con.execute(
            """
            INSERT INTO position_snapshot(portfolio_id, asof_date, source, notes)
            VALUES (?, '2026-04-10', 'test', 'fixture');
            """,
            (portfolio_id,),
        )
        snap_id = int(con.execute("SELECT last_insert_rowid() AS id;").fetchone()[0])

        con.execute(
            """
            INSERT INTO position_snapshot_line(snapshot_id, asset_id, quantity, market_value, cost_basis_total, currency)
            VALUES
              (?, ?, NULL, 85000, NULL, 'USD'),
              (?, ?, NULL, 10000, NULL, 'USD'),
              (?, ?, NULL, 5000, NULL, 'USD');
            """,
            (snap_id, spy, snap_id, vti, snap_id, cash),
        )

        con.commit()

        asof = date(2026, 4, 15)
        a = portfolio_findings(con, asof=asof, cfg=bundle.rules)
        b = portfolio_findings(con, asof=asof, cfg=bundle.rules)

        assert [f.finding_key for f in a] == [f.finding_key for f in b]
    finally:
        con.close()
