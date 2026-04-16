from __future__ import annotations

import json
import logging
import sqlite3
import traceback
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

from inv.dashboard.goals import classify_status, expected_amount, required_monthly_contribution_if_behind
from inv.dashboard.settings import default_thresholds, load_dashboard_settings
from inv.config import load_configs
from inv.dashboard.evaluation_state import EVALUATION_FULL, evaluation_context
from inv.dashboard.totals import consolidated_total_assets
from inv.db.connect import connect

logger = logging.getLogger(__name__)


def _insert_refresh_run(con: sqlite3.Connection, *, asof: str) -> int:
    con.execute(
        """
        INSERT INTO dashboard_refresh_run(asof_date, started_at, status, stats_json)
        VALUES (?, datetime('now'), 'running', '{}');
        """,
        (asof,),
    )
    row = con.execute("SELECT last_insert_rowid() AS id;").fetchone()
    assert row is not None
    return int(row[0])


def _finish_refresh_run(con: sqlite3.Connection, *, refresh_run_id: int, status: str, stats: Dict[str, Any], error: Optional[str]) -> None:
    con.execute(
        """
        UPDATE dashboard_refresh_run
        SET finished_at = datetime('now'),
            status = ?,
            stats_json = ?,
            error = ?
        WHERE refresh_run_id = ?;
        """,
        (status, json.dumps(stats, sort_keys=True), error, refresh_run_id),
    )


def _upsert_settings_kv(con: sqlite3.Connection, key: str, value: Dict[str, Any]) -> None:
    con.execute(
        """
        INSERT INTO settings_kv(key, value_json)
        VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET
          value_json=excluded.value_json,
          updated_at=datetime('now');
        """,
        (key, json.dumps(value, sort_keys=True)),
    )


def _load_thresholds(con: sqlite3.Connection, root: Path) -> Dict[str, float]:
    try:
        cfg = load_dashboard_settings(root)
        th = cfg.get("goal_status_thresholds", {}) or {}
        merged = default_thresholds()
        merged.update({k: float(v) for k, v in th.items() if isinstance(v, (int, float))})
        _upsert_settings_kv(con, "goal_status_thresholds", merged)
        return merged
    except Exception:
        merged = default_thresholds()
        _upsert_settings_kv(con, "goal_status_thresholds", merged)
        return merged


def _load_pmt_annual_rate(con: sqlite3.Connection, root: Path) -> float:
    try:
        cfg = load_dashboard_settings(root)
        pmt = cfg.get("pmt", {}) or {}
        return float(pmt.get("annual_rate", 0.0))
    except Exception:
        return 0.0


def _materialize_goal_evals(con: sqlite3.Connection, *, root: Path, asof: date) -> int:
    thresholds = _load_thresholds(con, root)
    pmt_rate = _load_pmt_annual_rate(con, root)

    totals = consolidated_total_assets(con, asof=asof)
    actual_total = float(totals["total"])
    tz = load_configs(root=root).app.timezone
    ctx = evaluation_context(totals=totals, asof=asof, root=root, timezone=tz)
    trust_assets = ctx["evaluation_state"] == EVALUATION_FULL

    goals = con.execute(
        """
        SELECT goal_id, name, plan_kind, start_date, target_date, start_amount, target_amount, annual_assumed_return
        FROM financial_goal
        WHERE active = 1;
        """
    ).fetchall()

    n = 0
    for goal_id, name, plan_kind, start_date, target_date, start_amount, target_amount, annual_assumed_return in goals:
        g0 = date.fromisoformat(str(start_date))
        g1 = date.fromisoformat(str(target_date))
        exp = expected_amount(
            plan_kind=str(plan_kind),
            start_date=g0,
            target_date=g1,
            start_amount=float(start_amount),
            target_amount=float(target_amount),
            asof=asof,
            annual_assumed_return=float(annual_assumed_return) if annual_assumed_return is not None else None,
        )
        if trust_assets:
            status = classify_status(actual=actual_total, expected=exp, thresholds=thresholds)
            gap = float(actual_total - exp)
            progress_pct = float((actual_total / exp) * 100.0) if exp > 0 else 0.0
            req = required_monthly_contribution_if_behind(
                status=status,
                actual=actual_total,
                expected=exp,
                target_amount=float(target_amount),
                asof=asof,
                target_date=g1,
                annual_rate_for_pmt=pmt_rate,
            )
        else:
            status = "unavailable"
            gap = 0.0
            progress_pct = 0.0
            req = None

        inputs: Dict[str, Any] = {
            "goal": {
                "goal_id": int(goal_id),
                "name": str(name),
                "plan_kind": str(plan_kind),
                "start_date": str(start_date),
                "target_date": str(target_date),
                "start_amount": float(start_amount),
                "target_amount": float(target_amount),
                "annual_assumed_return": annual_assumed_return,
            },
            "thresholds": thresholds,
            "pmt_annual_rate": pmt_rate,
            "totals": totals,
            "metrics_trusted": trust_assets,
            "evaluation_state": ctx["evaluation_state"],
        }

        con.execute(
            """
            INSERT INTO goal_eval_daily(
              goal_id, asof_date, expected_amount, actual_total_assets, progress_pct, gap_amount, status, required_monthly_contribution, inputs_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(goal_id, asof_date) DO UPDATE SET
              expected_amount=excluded.expected_amount,
              actual_total_assets=excluded.actual_total_assets,
              progress_pct=excluded.progress_pct,
              gap_amount=excluded.gap_amount,
              status=excluded.status,
              required_monthly_contribution=excluded.required_monthly_contribution,
              inputs_json=excluded.inputs_json;
            """,
            (
                int(goal_id),
                asof.isoformat(),
                float(exp),
                float(actual_total),
                float(progress_pct),
                float(gap),
                status,
                req,
                json.dumps(inputs, sort_keys=True),
            ),
        )
        n += 1

    return n


def _materialize_important_events(con: sqlite3.Connection, *, asof: date) -> int:
    inserted = 0

    # IBKR large day-over-day change (deterministic, rare)
    rows = con.execute(
        """
        SELECT SUM(s.total_equity) AS total
        FROM ibkr_snapshot_daily s
        WHERE s.asof_date = ?;
        """,
        (asof.isoformat(),),
    ).fetchone()
    today_total = float(rows[0] or 0.0)

    prev = asof
    for _i in range(10):
        prev = prev - timedelta(days=1)
        r = con.execute(
            """
            SELECT SUM(s.total_equity) AS total
            FROM ibkr_snapshot_daily s
            WHERE s.asof_date = ?;
            """,
            (prev.isoformat(),),
        ).fetchone()
        if r is None or r[0] is None:
            continue
        prev_total = float(r[0])
        if prev_total <= 0:
            continue

        delta = today_total - prev_total
        rel = abs(delta) / prev_total
        if rel >= 0.02 and abs(delta) >= 5000:
            title = "Large IBKR equity change vs prior snapshot"
            details = {"prev_asof": prev.isoformat(), "delta": delta, "rel_change": rel}
            dedupe_key = "ibkr_large_change_vs_prev_snapshot"
            con.execute(
                """
                INSERT INTO important_event(asof_date, kind, severity, title, details_json, source, dedupe_key)
                VALUES (?, 'portfolio', ?, ?, ?, 'dashboard_rule', ?)
                ON CONFLICT(asof_date, dedupe_key) DO UPDATE SET
                  severity=excluded.severity,
                  title=excluded.title,
                  details_json=excluded.details_json,
                  kind=excluded.kind,
                  source=excluded.source;
                """,
                (
                    asof.isoformat(),
                    "major" if rel >= 0.05 else "notice",
                    title,
                    json.dumps(details, sort_keys=True),
                    dedupe_key,
                ),
            )
            inserted += 1
            break

    # Rule engine findings (keep only warn/alert; cap count)
    row = con.execute(
        """
        SELECT rr.rule_run_id
        FROM rule_run rr
        WHERE rr.asof_date = ? AND rr.status = 'success'
        ORDER BY rr.finished_at DESC
        LIMIT 1;
        """,
        (asof.isoformat(),),
    ).fetchone()
    if row is not None:
        rule_run_id = int(row["rule_run_id"])
        findings = con.execute(
            """
            SELECT severity, category, label, details_json
            FROM rule_finding
            WHERE rule_run_id = ?
              AND severity IN ('warn','alert')
            ORDER BY severity DESC, finding_key ASC
            LIMIT 25;
            """,
            (rule_run_id,),
        ).fetchall()

        for sev, cat, label, details_json in findings:
            title = f"{str(cat)}: {str(label)}"
            kind = (
                "macro"
                if str(cat) == "macro"
                else "market_regime"
                if str(cat) == "news"
                else "portfolio"
            )
            dedupe_key = f"rule:{str(cat)}:{str(label)}"
            try:
                details_obj: Any = json.loads(str(details_json))
                details_out = json.dumps(details_obj, sort_keys=True)
            except Exception:
                details_out = json.dumps({"raw": str(details_json)}, sort_keys=True)

            con.execute(
                """
                INSERT INTO important_event(asof_date, kind, severity, title, details_json, source, dedupe_key)
                VALUES (?, ?, ?, ?, ?, 'rule_engine', ?)
                ON CONFLICT(asof_date, dedupe_key) DO UPDATE SET
                  severity=excluded.severity,
                  title=excluded.title,
                  details_json=excluded.details_json,
                  kind=excluded.kind,
                  source=excluded.source;
                """,
                (
                    asof.isoformat(),
                    kind,
                    "major" if str(sev) == "alert" else "notice",
                    title,
                    details_out,
                    dedupe_key,
                ),
            )
            inserted += 1

    return inserted


def refresh_dashboard(*, root: Path, db_path: Path, asof: date) -> Dict[str, Any]:
    cfg_root = root
    con = connect(db_path)
    refresh_run_id = _insert_refresh_run(con, asof=asof.isoformat())
    con.commit()

    stats: Dict[str, Any] = {"asof": asof.isoformat()}
    status = "success"
    err: Optional[str] = None

    try:
        stats["goal_eval_upserts"] = _materialize_goal_evals(con, root=cfg_root, asof=asof)
        stats["important_events_upserts"] = _materialize_important_events(con, asof=asof)
        con.commit()
    except Exception as exc:
        con.rollback()
        status = "error"
        err = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
        logger.exception("dashboard refresh failed", extra={"structured": {"error": str(exc)}})
    finally:
        _finish_refresh_run(con, refresh_run_id=refresh_run_id, status=status, stats=stats, error=err)
        con.commit()
        con.close()

    if status != "success":
        raise RuntimeError(err or "dashboard refresh failed")

    stats["refresh_run_id"] = refresh_run_id
    return stats


def seed_example_dashboard_data(*, db_path: Path, asof: date) -> Dict[str, Any]:
    """
    Inserts a minimal IBKR + manual account + goals if tables are empty enough to be safe for local demos.
    """
    con = connect(db_path)
    try:
        existing_goals = int(con.execute("SELECT COUNT(*) FROM financial_goal;").fetchone()[0])
        if existing_goals == 0:
            d0 = asof
            goals_rows = [
                (
                    "Financial freedom (1y)",
                    (d0 - timedelta(days=300)).isoformat(),
                    (d0 + timedelta(days=65)).isoformat(),
                    250000.0,
                    320000.0,
                ),
                (
                    "Financial freedom (5y)",
                    (d0 - timedelta(days=30)).isoformat(),
                    (d0 + timedelta(days=365 * 5)).isoformat(),
                    300000.0,
                    900000.0,
                ),
                (
                    "Financial freedom (20y)",
                    (d0 - timedelta(days=30)).isoformat(),
                    (d0 + timedelta(days=365 * 20)).isoformat(),
                    300000.0,
                    3000000.0,
                ),
            ]
            for name, sd, td, sa, ta in goals_rows:
                con.execute(
                    """
                    INSERT INTO financial_goal(name, kind, start_date, target_date, start_amount, target_amount, plan_kind, annual_assumed_return, active)
                    VALUES (?, 'net_worth', ?, ?, ?, ?, 'linear', NULL, 1);
                    """,
                    (name, sd, td, sa, ta),
                )

        if int(con.execute("SELECT COUNT(*) FROM ibkr_account;").fetchone()[0]) == 0:
            con.execute(
                """
                INSERT INTO ibkr_account(account_alias, base_currency)
                VALUES ('MAIN', 'USD');
                """
            )

        row = con.execute("SELECT ibkr_account_id FROM ibkr_account WHERE account_alias='MAIN';").fetchone()
        assert row is not None
        ibkr_id = int(row[0])

        con.execute(
            """
            INSERT INTO ibkr_snapshot_daily(ibkr_account_id, asof_date, total_equity, cash, raw_json)
            VALUES (?, ?, 520000, 20000, '{"seed":true}')
            ON CONFLICT(ibkr_account_id, asof_date) DO NOTHING;
            """,
            (ibkr_id, asof.isoformat()),
        )

        if int(con.execute("SELECT COUNT(*) FROM manual_account;").fetchone()[0]) == 0:
            con.execute(
                """
                INSERT INTO manual_account(institution, name, type, currency)
                VALUES ('Chase', 'Checking', 'checking', 'USD');
                """
            )
        acc = con.execute("SELECT account_id FROM manual_account WHERE name='Checking' LIMIT 1;").fetchone()
        assert acc is not None
        acct_id = int(acc[0])
        con.execute(
            """
            INSERT INTO manual_balance(account_id, asof_date, amount, source, notes)
            VALUES (?, ?, 12000, 'seed', 'demo')
            ON CONFLICT(account_id, asof_date) DO NOTHING;
            """,
            (acct_id, asof.isoformat()),
        )

        con.commit()
        return {"seeded": True, "asof": asof.isoformat()}
    finally:
        con.close()
