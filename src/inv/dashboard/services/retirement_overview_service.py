from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict

from fastapi import HTTPException

from inv.db.connect import connect
from inv.dashboard.queries.retirement import fetch_cashflow_sums, fetch_retirement_eval_daily
from inv.dashboard.viewmodels.retirement_vm import build_retirement_overview
from inv.retirement.service import enrich_behavior_horizon_ytd


def get_retirement_overview(*, db_path: Path, asof: date, plan_name: str = "Primary") -> Dict[str, Any]:
    con: sqlite3.Connection = connect(db_path)
    try:
        row = fetch_retirement_eval_daily(con, plan_name=plan_name, asof=asof)
        if row is None:
            raise HTTPException(
                status_code=404,
                detail="Retirement evaluation is not available for this date yet.",
            )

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

        return build_retirement_overview(
            row=row_dict,
            asof_d=asof,
            cashflow_window_days=window,
            inflows=inflows,
            outflows=outflows,
        )
    finally:
        con.close()

