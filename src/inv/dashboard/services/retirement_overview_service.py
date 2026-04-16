from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict

from inv.config import load_configs
from inv.dashboard.evaluation_state import EVALUATION_FULL, evaluation_context
from inv.dashboard.totals import consolidated_total_assets
from inv.db.connect import connect
from inv.dashboard.queries.retirement import fetch_cashflow_sums, fetch_retirement_eval_daily
from inv.dashboard.viewmodels.retirement_vm import build_retirement_overview
from inv.paths import resolve_project_root
from inv.retirement.service import enrich_behavior_horizon_ytd


def get_retirement_overview(
    *,
    db_path: Path,
    asof: date,
    plan_name: str = "Primary",
    root: Path | None = None,
) -> Dict[str, Any]:
    if root is None:
        root = resolve_project_root()

    con: sqlite3.Connection = connect(db_path)
    try:
        totals = consolidated_total_assets(con, asof=asof)
        cfg = load_configs(root=root)
        ctx = evaluation_context(totals=totals, asof=asof, root=root, timezone=cfg.app.timezone)

        if ctx["evaluation_state"] != EVALUATION_FULL:
            return {
                "available": False,
                "reason": "missing_ibkr" if ctx["evaluation_state"] == "PARTIAL_NO_IBKR" else "stale",
                "flag": "partial_data",
                "evaluation_state": ctx["evaluation_state"],
                "data_freshness": dict(ctx["data_freshness"]),
                "status_explanation": (
                    "Retirement progress unavailable: add an IBKR snapshot for this date."
                    if ctx["evaluation_state"] == "PARTIAL_NO_IBKR"
                    else "Retirement progress unavailable: evaluation date is outside the configured freshness window."
                ),
            }

        row = fetch_retirement_eval_daily(con, plan_name=plan_name, asof=asof)
        if row is None:
            return {
                "available": False,
                "reason": "no_evaluation",
                "flag": "partial_data",
                "evaluation_state": ctx["evaluation_state"],
                "data_freshness": dict(ctx["data_freshness"]),
                "status_explanation": "Retirement progress unavailable: run a retirement refresh for this date.",
            }

        window = 30
        start = (asof - timedelta(days=window)).isoformat()
        cf = fetch_cashflow_sums(con, start_exclusive=start, end_inclusive=asof.isoformat())
        inflows = float(cf["inflows"])
        outflows = float(cf["outflows"])

        horizons = json.loads(str(row["horizons_json"]))
        inputs = json.loads(str(row["inputs_json"]))

        current_monthly = float(inputs.get("plan", {}).get("monthly_contribution_effective", 0.0))
        expected_monthly_behavior = float(horizons.get("1m", {}).get("expected", current_monthly))

        horizons = enrich_behavior_horizon_ytd(
            con,
            asof=asof,
            horizons=horizons,
            expected_monthly_behavior=expected_monthly_behavior,
        )

        row_dict = dict(row)
        row_dict["horizons_json"] = json.dumps(horizons, sort_keys=True)
        row_dict["inputs_json"] = json.dumps(inputs, sort_keys=True)

        payload = build_retirement_overview(
            row=row_dict,
            asof_d=asof,
            cashflow_window_days=window,
            inflows=inflows,
            outflows=outflows,
        )
        return {"available": True, **payload}
    finally:
        con.close()
