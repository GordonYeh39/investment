from __future__ import annotations

import logging
from pathlib import Path

from inv.db.connect import connect, exec_script

logger = logging.getLogger(__name__)


def _ensure_meta_table(con) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
          version TEXT PRIMARY KEY,
          applied_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """
    )


def _applied_versions(con) -> set[str]:
    rows = con.execute("SELECT version FROM schema_migrations;").fetchall()
    return {r[0] for r in rows}


def migrate(db_path: Path, migrations_dir: Path) -> list[str]:
    """
    Apply pending SQL migrations in lexicographic order.

    Each migration file should be a single `.sql` file containing DDL/DML that is safe to re-run
    when wrapped in a transaction (avoid PRAGMAs that cannot run in transactions).
    """
    if not migrations_dir.is_dir():
        raise FileNotFoundError(f"Migrations directory not found: {migrations_dir}")

    files = sorted([p for p in migrations_dir.glob("*.sql") if p.is_file()])
    if not files:
        raise FileNotFoundError(f"No .sql migrations found in {migrations_dir}")

    con = connect(db_path)
    try:
        _ensure_meta_table(con)
        applied = _applied_versions(con)

        newly_applied: list[str] = []
        for path in files:
            version = path.name
            if version in applied:
                continue

            sql = path.read_text(encoding="utf-8")
            logger.info("Applying migration", extra={"structured": {"migration": version}})
            con.execute("BEGIN IMMEDIATE;")
            try:
                exec_script(con, sql)
                con.execute(
                    "INSERT INTO schema_migrations(version) VALUES (?);",
                    (version,),
                )
                con.execute("COMMIT;")
                newly_applied.append(version)
            except Exception:
                con.execute("ROLLBACK;")
                logger.exception(
                    "Migration failed",
                    extra={"structured": {"migration": version}},
                )
                raise

        return newly_applied
    finally:
        con.close()
