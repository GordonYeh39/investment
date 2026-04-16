from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

from jinja2 import Environment, PackageLoader, select_autoescape


@dataclass(frozen=True)
class ReportPaths:
    daily: Path
    weekly: Path
    portfolio_drift: Path


def _jinja_env() -> Environment:
    return Environment(
        loader=PackageLoader("inv.report", "templates"),
        autoescape=select_autoescape(enabled_extensions=()),
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _connect(db_path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON;")
    return con


def _latest_rule_run(con: sqlite3.Connection, asof: date) -> Optional[Dict[str, Any]]:
    row = con.execute(
        """
        SELECT rule_run_id, asof_date, config_version, started_at, finished_at, status
        FROM rule_run
        WHERE asof_date = ? AND status = 'success'
        ORDER BY finished_at DESC
        LIMIT 1;
        """,
        (asof.isoformat(),),
    ).fetchone()
    if row is None:
        return None
    return dict(row)


def _findings(con: sqlite3.Connection, rule_run_id: int) -> list[dict[str, Any]]:
    rows = con.execute(
        """
        SELECT finding_key, severity, category, horizon, label, details_json
        FROM rule_finding
        WHERE rule_run_id = ?
        ORDER BY finding_key ASC;
        """,
        (rule_run_id,),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        try:
            d["details"] = json.loads(str(d.pop("details_json")))
        except json.JSONDecodeError:
            d["details"] = {"raw": str(r["details_json"])}
        out.append(d)
    return out


def _macro_latest_table(con: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = con.execute(
        """
        SELECT s.key, s.name, o.date, o.value
        FROM macro_series s
        JOIN macro_observation o ON o.series_id = s.series_id
        WHERE (s.key, o.date) IN (
          SELECT s2.key, MAX(o2.date)
          FROM macro_observation o2
          JOIN macro_series s2 ON s2.series_id = o2.series_id
          GROUP BY s2.key
        )
        ORDER BY s.key ASC;
        """
    ).fetchall()
    return [dict(r) for r in rows]


def _upcoming_econ(con: sqlite3.Connection, *, start: date, days: int) -> list[dict[str, Any]]:
    end = start + timedelta(days=days)
    rows = con.execute(
        """
        SELECT e.title, e.category, i.scheduled_at, i.importance, i.period, i.source
        FROM econ_event_instance i
        JOIN econ_event e ON e.event_id = i.event_id
        WHERE date(i.scheduled_at) BETWEEN date(?) AND date(?)
        ORDER BY i.scheduled_at ASC;
        """,
        (start.isoformat(), end.isoformat()),
    ).fetchall()
    return [dict(r) for r in rows]


def render_daily_report(*, db_path: Path, reports_dir: Path, asof: date) -> Path:
    con = _connect(db_path)
    try:
        run = _latest_rule_run(con, asof)
        findings = _findings(con, int(run["rule_run_id"])) if run else []

        env = _jinja_env()
        tmpl = env.get_template("daily.md.j2")
        text = tmpl.render(
            asof=asof.isoformat(),
            rule_run=run,
            findings=findings,
            macro_latest=_macro_latest_table(con),
            econ_next_7d=_upcoming_econ(con, start=asof, days=7),
        )
    finally:
        con.close()

    out_dir = (reports_dir / asof.isoformat()).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "daily.md"
    out_path.write_text(text, encoding="utf-8")
    return out_path


def render_weekly_report(*, db_path: Path, reports_dir: Path, week_end: date) -> Path:
    start = week_end - timedelta(days=6)
    con = _connect(db_path)
    try:
        env = _jinja_env()
        tmpl = env.get_template("weekly.md.j2")

        # Aggregate counts only (deterministic, lightweight)
        news_rows = con.execute(
            """
            SELECT date(COALESCE(published_at, fetched_at)) AS d, COUNT(*) AS c
            FROM news_item
            WHERE date(COALESCE(published_at, fetched_at)) BETWEEN date(?) AND date(?)
            GROUP BY d
            ORDER BY d ASC;
            """,
            (start.isoformat(), week_end.isoformat()),
        ).fetchall()

        text = tmpl.render(
            week_start=start.isoformat(),
            week_end=week_end.isoformat(),
            news_counts_by_day=[dict(r) for r in news_rows],
            econ_next_14d=_upcoming_econ(con, start=week_end, days=14),
            macro_latest=_macro_latest_table(con),
        )
    finally:
        con.close()

    out_dir = (reports_dir / week_end.isoformat()).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "weekly.md"
    out_path.write_text(text, encoding="utf-8")
    return out_path


def render_portfolio_drift_report(*, db_path: Path, reports_dir: Path, asof: date) -> Path:
    con = _connect(db_path)
    try:
        run = _latest_rule_run(con, asof)
        findings = _findings(con, int(run["rule_run_id"])) if run else []
        pf = [f for f in findings if f.get("category") == "portfolio"]

        env = _jinja_env()
        tmpl = env.get_template("portfolio_drift.md.j2")
        text = tmpl.render(asof=asof.isoformat(), rule_run=run, portfolio_findings=pf)
    finally:
        con.close()

    out_dir = (reports_dir / asof.isoformat()).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "portfolio_drift.md"
    out_path.write_text(text, encoding="utf-8")
    return out_path
