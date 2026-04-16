from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Any, Iterable, Optional


def upsert_asset(con: sqlite3.Connection, *, symbol: str, asset_type: str, name: Optional[str]) -> int:
    con.execute(
        """
        INSERT INTO asset(symbol, asset_type, name)
        VALUES (?, ?, ?)
        ON CONFLICT(symbol) DO UPDATE SET
          asset_type=excluded.asset_type,
          name=COALESCE(excluded.name, asset.name);
        """,
        (symbol.upper(), asset_type, name),
    )
    row = con.execute("SELECT asset_id FROM asset WHERE symbol = ?;", (symbol.upper(),)).fetchone()
    assert row is not None
    return int(row[0])


def ensure_portfolio(con: sqlite3.Connection, *, name: str, base_currency: str = "USD") -> int:
    con.execute(
        """
        INSERT INTO portfolio(name, base_currency)
        VALUES (?, ?)
        ON CONFLICT(name) DO NOTHING;
        """,
        (name, base_currency),
    )
    row = con.execute("SELECT portfolio_id FROM portfolio WHERE name = ?;", (name,)).fetchone()
    assert row is not None
    return int(row[0])


def ensure_news_source(con: sqlite3.Connection, *, name: str, rss_url: str, trust_tier: int) -> int:
    con.execute(
        """
        INSERT INTO news_source(name, rss_url, trust_tier)
        VALUES (?, ?, ?)
        ON CONFLICT(rss_url) DO UPDATE SET
          name=excluded.name,
          trust_tier=excluded.trust_tier;
        """,
        (name, rss_url, trust_tier),
    )
    row = con.execute("SELECT source_id FROM news_source WHERE rss_url = ?;", (rss_url,)).fetchone()
    assert row is not None
    return int(row[0])


def insert_ingest_run_start(con: sqlite3.Connection, *, job_name: str) -> int:
    con.execute(
        """
        INSERT INTO ingest_run(job_name, started_at, status, stats_json)
        VALUES (?, datetime('now'), 'running', '{}');
        """,
        (job_name,),
       )
    row = con.execute("SELECT last_insert_rowid() AS id;").fetchone()
    assert row is not None
    return int(row[0])


def finish_ingest_run(
    con: sqlite3.Connection,
    *,
    ingest_run_id: int,
    status: str,
    stats: dict[str, Any],
    error: Optional[str] = None,
) -> None:
    con.execute(
        """
        UPDATE ingest_run
        SET finished_at = datetime('now'),
            status = ?,
            stats_json = ?,
            error = ?
        WHERE ingest_run_id = ?;
        """,
        (status, json.dumps(stats, sort_keys=True), error, ingest_run_id),
    )


@dataclass(frozen=True)
class RuleFinding:
    finding_key: str
    severity: str
    category: str
    horizon: str
    label: str
    details: dict[str, Any]


def insert_rule_run_start(con: sqlite3.Connection, *, asof_date: str, config_version: str) -> int:
    con.execute(
        """
        INSERT INTO rule_run(asof_date, config_version, started_at, status)
        VALUES (?, ?, datetime('now'), 'running');
        """,
        (asof_date, config_version),
    )
    row = con.execute("SELECT last_insert_rowid() AS id;").fetchone()
    assert row is not None
    return int(row[0])


def finish_rule_run(
    con: sqlite3.Connection,
    *,
    rule_run_id: int,
    status: str,
    error: Optional[str] = None,
) -> None:
    con.execute(
        """
        UPDATE rule_run
        SET finished_at = datetime('now'),
            status = ?,
            error = ?
        WHERE rule_run_id = ?;
        """,
        (status, error, rule_run_id),
    )


def replace_rule_findings(con: sqlite3.Connection, *, rule_run_id: int, findings: Iterable[RuleFinding]) -> None:
    con.execute("DELETE FROM rule_finding WHERE rule_run_id = ?;", (rule_run_id,))
    for f in findings:
        con.execute(
            """
            INSERT INTO rule_finding(
              rule_run_id, finding_key, severity, category, horizon, label, details_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                rule_run_id,
                f.finding_key,
                f.severity,
                f.category,
                f.horizon,
                f.label,
                json.dumps(f.details, sort_keys=True),
            ),
        )
