from __future__ import annotations

import json
import logging
import sqlite3
import traceback
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from inv.config import LoadedConfigs, config_fingerprint
from inv.db.connect import connect
from inv.signals.aggregate import aggregate_score, classify_state
from inv.signals.config_models import load_signal_inputs, load_signal_rules
from inv.signals.explain import build_interpretation
from inv.signals.indicators import compute_macro_metrics, compute_market_metrics
from inv.signals.io_db import load_daily_closes, load_macro_latest_n_points
from inv.signals.rules import evaluate_signals

logger = logging.getLogger(__name__)


def _signals_config_subset(all_files: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in all_files.items():
        if k.startswith("signals/"):
            out[k] = v
    return out


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _insert_signal_run(con: sqlite3.Connection, *, asof: str, cfg_version: str) -> int:
    con.execute(
        """
        INSERT INTO signal_run(asof_date, config_version, started_at, status)
        VALUES (?, ?, datetime('now'), 'running');
        """,
        (asof, cfg_version),
    )
    row = con.execute("SELECT last_insert_rowid() AS id;").fetchone()
    assert row is not None
    return int(row[0])


def _finish_signal_run(con: sqlite3.Connection, *, signal_run_id: int, status: str, error: Optional[str]) -> None:
    con.execute(
        """
        UPDATE signal_run
        SET finished_at = datetime('now'), status = ?, error = ?
        WHERE signal_run_id = ?;
        """,
        (status, error, signal_run_id),
    )


def _replace_signal_daily(
    con: sqlite3.Connection,
    *,
    signal_run_id: int,
    asof: str,
    score: int,
    state: str,
    triggered: Dict[str, Any],
    breakdown: Dict[str, Any],
    metrics: Dict[str, Any],
    interpretation_lines: List[str],
) -> None:
    con.execute("DELETE FROM signal_daily WHERE signal_run_id = ?;", (signal_run_id,))
    con.execute(
        """
        INSERT INTO signal_daily(
          signal_run_id, asof_date, score, state, triggered_json, breakdown_json, metrics_json, interpretation_lines_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            signal_run_id,
            asof,
            score,
            state,
            json.dumps(triggered, sort_keys=True),
            json.dumps(breakdown, sort_keys=True),
            json.dumps(metrics, sort_keys=True),
            json.dumps(interpretation_lines, ensure_ascii=False),
        ),
    )


def run_signals_daily(cfg: LoadedConfigs, *, asof: date) -> Dict[str, Any]:
    root = cfg.root
    db_path = (root / cfg.app.paths.db_path).resolve()
    reports_dir = (root / cfg.app.paths.reports_dir).resolve()

    inputs = load_signal_inputs(root)
    rules = load_signal_rules(root)

    subset = _signals_config_subset(cfg.files)
    cfg_version = config_fingerprint(subset)

    con = connect(db_path)
    # Idempotent reruns for the same (asof, config_version): remove prior attempt if any.
    row = con.execute(
        """
        SELECT signal_run_id
        FROM signal_run
        WHERE asof_date = ? AND config_version = ?;
        """,
        (asof.isoformat(), cfg_version),
    ).fetchone()
    if row is not None:
        rid = int(row[0])
        con.execute("DELETE FROM signal_daily WHERE signal_run_id = ?;", (rid,))
        con.execute("DELETE FROM signal_run WHERE signal_run_id = ?;", (rid,))
        con.commit()

    signal_run_id = _insert_signal_run(con, asof=asof.isoformat(), cfg_version=cfg_version)
    con.commit()

    status = "success"
    err: Optional[str] = None
    out: Dict[str, Any] = {}

    try:
        lookback = max(
            rules.windows.ma_slow + 10,
            rules.windows.dd_high_days + 10,
            rules.windows.yield_change_days + 30,
        )

        spy_sym = inputs.market_symbols.spy
        qqq_sym = inputs.market_symbols.qqq
        soxx_sym = inputs.market_symbols.soxx
        vix_sym = inputs.market_symbols.vix

        spy_df = load_daily_closes(con, symbol=spy_sym, end=asof, lookback_trading_days=lookback)
        vix_df = load_daily_closes(con, symbol=vix_sym, end=asof, lookback_trading_days=lookback)
        soxx_df = load_daily_closes(con, symbol=soxx_sym, end=asof, lookback_trading_days=lookback)
        qqq_df = load_daily_closes(con, symbol=qqq_sym, end=asof, lookback_trading_days=lookback)
        if qqq_df.empty:
            raise ValueError(f"No price history for required symbol {qqq_sym} as of {asof.isoformat()}")

        spy_m = compute_market_metrics(
            spy_df,
            asof=asof,
            ma_fast=rules.windows.ma_fast,
            ma_slow=rules.windows.ma_slow,
            dd_high_days=rules.windows.dd_high_days,
        )
        vix_m = compute_market_metrics(
            vix_df,
            asof=asof,
            ma_fast=rules.windows.ma_fast,
            ma_slow=rules.windows.ma_slow,
            dd_high_days=rules.windows.dd_high_days,
        )
        soxx_m = compute_market_metrics(
            soxx_df,
            asof=asof,
            ma_fast=rules.windows.ma_fast,
            ma_slow=rules.windows.ma_slow,
            dd_high_days=rules.windows.dd_high_days,
        )

        d10y_df = load_macro_latest_n_points(
            con,
            key=inputs.fred_series_keys.us10y,
            end=asof,
            points=rules.windows.yield_change_days + 5,
        )
        macro_m = compute_macro_metrics(d10y_df, asof=asof, yield_change_days=rules.windows.yield_change_days)

        trace = evaluate_signals(rules=rules, spy=spy_m, vix=vix_m, soxx=soxx_m, macro=macro_m)
        breakdown = aggregate_score(rules=rules, signals=trace.signals)
        state = classify_state(breakdown.total)
        lines = build_interpretation(
            state=state,
            score=breakdown,
            signals=trace.signals,
            spy=spy_m,
            vix=vix_m,
            soxx=soxx_m,
            macro=macro_m,
            reasons=trace.reasons,
        )

        triggered = {k: v for k, v in trace.signals.__dict__.items() if v}

        metrics: Dict[str, Any] = {
            "asof": asof.isoformat(),
            "symbols": {"spy": spy_sym, "qqq": qqq_sym, "soxx": soxx_sym, "vix": vix_sym},
            "spy": spy_m.__dict__,
            "vix": vix_m.__dict__,
            "soxx": soxx_m.__dict__,
            "macro": macro_m.__dict__,
        }

        payload: Dict[str, Any] = {
            "asof": asof.isoformat(),
            "state": state,
            "score": breakdown.total,
            "score_breakdown": breakdown.contributions,
            "weights": breakdown.weights,
            "signals": trace.signals.__dict__,
            "triggered": triggered,
            "reasons": trace.reasons,
            "metrics": metrics,
            "interpretation_lines": lines,
            "config_version": cfg_version,
        }

        md_lines: List[str] = []
        md_lines.append(f"# Daily signals — {asof.isoformat()}")
        md_lines.append("")
        md_lines.append(f"**State**: {state}")
        md_lines.append(f"**Score**: {breakdown.total:+d}")
        md_lines.append("")
        md_lines.append("## Triggered signals")
        if triggered:
            for k in sorted(triggered.keys()):
                md_lines.append(f"- **{k}**")
        else:
            md_lines.append("- (none)")
        md_lines.append("")
        md_lines.append("## Score breakdown")
        for k, v in sorted(breakdown.contributions.items()):
            md_lines.append(f"- `{k}`: **{v:+d}**")
        md_lines.append("")
        md_lines.append("## Interpretation")
        for ln in lines:
            md_lines.append(ln)

        day_dir = (reports_dir / asof.isoformat()).resolve()
        json_path = day_dir / "signals_daily.json"
        md_path = day_dir / "signals_daily.md"
        _write_json(json_path, payload)
        _write_text(md_path, "\n".join(md_lines) + "\n")

        _replace_signal_daily(
            con,
            signal_run_id=signal_run_id,
            asof=asof.isoformat(),
            score=breakdown.total,
            state=state,
            triggered=triggered,
            breakdown={"contributions": breakdown.contributions, "weights": breakdown.weights},
            metrics=metrics,
            interpretation_lines=lines,
        )

        con.commit()

        out = {
            "signal_run_id": signal_run_id,
            "paths": {"json": str(json_path), "markdown": str(md_path)},
            "state": state,
            "score": breakdown.total,
        }
    except Exception as exc:
        con.rollback()
        status = "error"
        err = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
        logger.exception("signals daily failed", extra={"structured": {"error": str(exc)}})
    finally:
        _finish_signal_run(con, signal_run_id=signal_run_id, status=status, error=err)
        con.commit()
        con.close()

    if status != "success":
        raise RuntimeError(err or "signals daily failed")

    return out
