from __future__ import annotations

import argparse
import logging
from datetime import date
from pathlib import Path

from inv.config import load_configs
from inv.db.migrate import migrate
from inv.ingest.runner import ingest_daily
from inv.paths import resolve_project_root
from inv.report.render import render_daily_report, render_portfolio_drift_report, render_weekly_report
from inv.rules.engine import run_rules
from inv.runtime_logging import LogFields, configure_logging
from inv.signals.runner import run_signals_daily
from inv.dashboard.refresh import refresh_dashboard, seed_example_dashboard_data
from inv.retirement.refresh import refresh_retirement, seed_example_retirement_plan
from inv.util.timeutil import format_date, today_in_tz


def _parse_date(s: str) -> date:
    return date.fromisoformat(s)


def main() -> None:
    parser = argparse.ArgumentParser(prog="inv")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_migrate = sub.add_parser("db", help="Database commands")
    p_migrate_sub = p_migrate.add_subparsers(dest="db_cmd", required=True)
    p_migrate_sub.add_parser("migrate", help="Apply pending migrations")

    p_ingest = sub.add_parser("ingest", help="Ingestion commands")
    p_ingest_sub = p_ingest.add_subparsers(dest="ingest_cmd", required=True)
    p_ing_daily = p_ingest_sub.add_parser("daily", help="Run daily ingestion")
    p_ing_daily.add_argument("--asof", type=str, default=None, help="YYYY-MM-DD (default: today in app timezone)")
    p_ing_daily.add_argument("--positions-csv", type=str, default=None, help="Optional positions CSV import")

    p_rules = sub.add_parser("rules", help="Rules commands")
    p_rules_sub = p_rules.add_subparsers(dest="rules_cmd", required=True)
    p_rules_run = p_rules_sub.add_parser("run", help="Run rules for a date")
    p_rules_run.add_argument("--asof", type=str, default=None, help="YYYY-MM-DD (default: today in app timezone)")

    p_signals = sub.add_parser("signals", help="Deterministic market/macro signal engine")
    p_signals_sub = p_signals.add_subparsers(dest="signals_cmd", required=True)
    p_sig_daily = p_signals_sub.add_parser("daily", help="Compute signals for a date and write JSON+Markdown")
    p_sig_daily.add_argument("--asof", type=str, default=None, help="YYYY-MM-DD (default: today in app timezone)")

    p_dash = sub.add_parser("dashboard", help="Goal-first dashboard materialization + local API")
    p_dash_sub = p_dash.add_subparsers(dest="dash_cmd", required=True)
    p_dash_refresh = p_dash_sub.add_parser("refresh", help="Materialize dashboard tables for a date")
    p_dash_refresh.add_argument("--asof", type=str, default=None)
    p_dash_seed = p_dash_sub.add_parser("seed-example", help="Insert minimal demo goals/accounts if empty")
    p_dash_seed.add_argument("--asof", type=str, default=None)
    p_dash_serve = p_dash_sub.add_parser("serve", help="Run local FastAPI server (requires dashboard extras)")
    p_dash_serve.add_argument("--host", type=str, default="127.0.0.1")
    p_dash_serve.add_argument("--port", type=int, default=8000)

    p_ret = sub.add_parser("retirement", help="Deterministic retirement tracking (Option B anchor)")
    p_ret_sub = p_ret.add_subparsers(dest="ret_cmd", required=True)
    p_ret_seed = p_ret_sub.add_parser("seed-example", help="Create a default plan and set anchor assets")
    p_ret_seed.add_argument("--asof", type=str, default=None)
    p_ret_refresh = p_ret_sub.add_parser("refresh", help="Materialize retirement_eval_daily for a date")
    p_ret_refresh.add_argument("--asof", type=str, default=None)

    p_report = sub.add_parser("report", help="Report commands")
    p_report_sub = p_report.add_subparsers(dest="report_cmd", required=True)
    p_rep_daily = p_report_sub.add_parser("daily", help="Render daily Markdown report")
    p_rep_daily.add_argument("--asof", type=str, required=True)
    p_rep_weekly = p_report_sub.add_parser("weekly", help="Render weekly Markdown report")
    p_rep_weekly.add_argument("--week-end", type=str, required=True, help="YYYY-MM-DD (end of week)")
    p_rep_pf = p_report_sub.add_parser("portfolio-drift", help="Render portfolio drift Markdown report")
    p_rep_pf.add_argument("--asof", type=str, required=True)

    p_run = sub.add_parser("run", help="Opinionated end-to-end runner")
    p_run_sub = p_run.add_subparsers(dest="run_cmd", required=True)
    p_run_daily = p_run_sub.add_parser("daily", help="ingest -> rules -> reports")
    p_run_daily.add_argument("--asof", type=str, default=None)
    p_run_daily.add_argument("--positions-csv", type=str, default=None)

    args = parser.parse_args()

    root = resolve_project_root()
    cfg = load_configs(root=root)

    configure_logging(level=cfg.app.log_level, log_dir=(root / cfg.app.paths.logs_dir).resolve())
    logging.getLogger().addFilter(LogFields(job=args.cmd))

    db_path = (root / cfg.app.paths.db_path).resolve()
    migrations_dir = (root / "migrations").resolve()
    reports_dir = (root / cfg.app.paths.reports_dir).resolve()

    if args.cmd == "db" and args.db_cmd == "migrate":
        applied = migrate(db_path, migrations_dir)
        logging.getLogger(__name__).info(
            "db migrate complete",
            extra={"structured": {"applied": applied, "db_path": str(db_path)}},
        )
        return

    if args.cmd == "ingest" and args.ingest_cmd == "daily":
        asof = _parse_date(args.asof) if args.asof else today_in_tz(cfg.app.timezone)
        pos = Path(args.positions_csv).expanduser().resolve() if args.positions_csv else None
        stats = ingest_daily(cfg, asof=asof, positions_csv=pos)
        logging.getLogger(__name__).info("ingest daily complete", extra={"structured": stats})
        return

    if args.cmd == "rules" and args.rules_cmd == "run":
        asof = _parse_date(args.asof) if args.asof else today_in_tz(cfg.app.timezone)
        rule_run_id = run_rules(cfg, asof=asof, configs_snapshot=cfg.files)
        logging.getLogger(__name__).info(
            "rules run complete",
            extra={"structured": {"rule_run_id": rule_run_id, "asof": format_date(asof)}},
        )
        return

    if args.cmd == "signals" and args.signals_cmd == "daily":
        asof = _parse_date(args.asof) if args.asof else today_in_tz(cfg.app.timezone)
        out = run_signals_daily(cfg, asof=asof)
        logging.getLogger(__name__).info("signals daily complete", extra={"structured": out})
        return

    if args.cmd == "dashboard":
        if args.dash_cmd == "refresh":
            asof = _parse_date(args.asof) if args.asof else today_in_tz(cfg.app.timezone)
            out = refresh_dashboard(root=root, db_path=db_path, asof=asof)
            logging.getLogger(__name__).info("dashboard refresh complete", extra={"structured": out})
            return
        if args.dash_cmd == "seed-example":
            asof = _parse_date(args.asof) if args.asof else today_in_tz(cfg.app.timezone)
            out = seed_example_dashboard_data(db_path=db_path, asof=asof)
            logging.getLogger(__name__).info("dashboard seed complete", extra={"structured": out})
            return
        if args.dash_cmd == "serve":
            try:
                import uvicorn  # type: ignore
            except Exception as exc:
                raise RuntimeError(
                    "uvicorn is not installed. Install dashboard extras: pip install -e \".[dashboard]\""
                ) from exc

            uvicorn.run(
                "inv.dashboard.serve:app",
                host=args.host,
                port=int(args.port),
                reload=False,
            )
            return

    if args.cmd == "retirement":
        if args.ret_cmd == "seed-example":
            asof = _parse_date(args.asof) if args.asof else today_in_tz(cfg.app.timezone)
            out = seed_example_retirement_plan(db_path=db_path, asof=asof)
            logging.getLogger(__name__).info("retirement seed complete", extra={"structured": out})
            return
        if args.ret_cmd == "refresh":
            asof = _parse_date(args.asof) if args.asof else today_in_tz(cfg.app.timezone)
            out = refresh_retirement(root=root, db_path=db_path, asof=asof)
            logging.getLogger(__name__).info("retirement refresh complete", extra={"structured": out})
            return

    if args.cmd == "report":
        if args.report_cmd == "daily":
            asof = _parse_date(args.asof)
            out = render_daily_report(db_path=db_path, reports_dir=reports_dir, asof=asof)
            logging.getLogger(__name__).info("report written", extra={"structured": {"path": str(out)}})
            return
        if args.report_cmd == "weekly":
            week_end = _parse_date(args.week_end)
            out = render_weekly_report(db_path=db_path, reports_dir=reports_dir, week_end=week_end)
            logging.getLogger(__name__).info("report written", extra={"structured": {"path": str(out)}})
            return
        if args.report_cmd == "portfolio-drift":
            asof = _parse_date(args.asof)
            out = render_portfolio_drift_report(db_path=db_path, reports_dir=reports_dir, asof=asof)
            logging.getLogger(__name__).info("report written", extra={"structured": {"path": str(out)}})
            return

    if args.cmd == "run" and args.run_cmd == "daily":
        asof = _parse_date(args.asof) if args.asof else today_in_tz(cfg.app.timezone)
        pos = Path(args.positions_csv).expanduser().resolve() if args.positions_csv else None

        ingest_stats = ingest_daily(cfg, asof=asof, positions_csv=pos)
        rule_run_id = run_rules(cfg, asof=asof, configs_snapshot=cfg.files)
        sig_out = run_signals_daily(cfg, asof=asof)

        out_daily = render_daily_report(db_path=db_path, reports_dir=reports_dir, asof=asof)
        out_pf = render_portfolio_drift_report(db_path=db_path, reports_dir=reports_dir, asof=asof)

        logging.getLogger(__name__).info(
            "run daily complete",
            extra={
                "structured": {
                    "asof": format_date(asof),
                    "ingest": ingest_stats,
                    "rule_run_id": rule_run_id,
                    "signals": sig_out,
                    "reports": {"daily": str(out_daily), "portfolio_drift": str(out_pf)},
                }
            },
        )
        return

    raise AssertionError("unhandled command")
