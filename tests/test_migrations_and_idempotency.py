from __future__ import annotations

import sqlite3
from pathlib import Path

from inv.db.migrate import migrate


def test_migrations_apply_and_news_url_is_deduped(tmp_path: Path) -> None:
    root = tmp_path / "investment"
    (root / "migrations").mkdir(parents=True)

    # Minimal migration copied from the real schema (enough to test runner assumptions)
    (root / "migrations" / "0001_init.sql").write_text(
        """
        CREATE TABLE news_source (
          source_id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,
          rss_url TEXT NOT NULL UNIQUE,
          trust_tier INTEGER NOT NULL DEFAULT 2
        );

        CREATE TABLE news_item (
          news_id INTEGER PRIMARY KEY AUTOINCREMENT,
          source_id INTEGER NOT NULL,
          published_at TEXT,
          title TEXT NOT NULL,
          url TEXT NOT NULL UNIQUE,
          summary TEXT,
          content_hash TEXT NOT NULL,
          FOREIGN KEY (source_id) REFERENCES news_source(source_id)
        );
        """,
        encoding="utf-8",
    )

    db_path = root / "db.sqlite"
    applied = migrate(db_path, root / "migrations")
    assert applied == ["0001_init.sql"]

    con = sqlite3.connect(str(db_path))
    try:
        con.execute("INSERT INTO news_source(name, rss_url, trust_tier) VALUES ('t', 'u', 1);")
        con.execute(
            """
            INSERT INTO news_item(source_id, published_at, title, url, summary, content_hash)
            VALUES (1, '2026-04-15T00:00:00+00:00', 'hello', 'https://example.com/a', NULL, 'h');
            """
        )
        con.commit()

        try:
            con.execute(
                """
                INSERT INTO news_item(source_id, published_at, title, url, summary, content_hash)
                VALUES (1, '2026-04-15T00:00:00+00:00', 'hello', 'https://example.com/a', NULL, 'h');
                """
            )
            con.commit()
        except sqlite3.IntegrityError:
            # Expected: second insert violates UNIQUE(url)
            con.rollback()
        else:
            raise AssertionError("expected IntegrityError on duplicate url")

        n = con.execute("SELECT COUNT(*) FROM news_item;").fetchone()[0]
        assert n == 1
    finally:
        con.close()
