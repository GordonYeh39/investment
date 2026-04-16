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


def get_retirement_overview(*, db_path: Path, asof: date, plan_name: str = "Primary") -> Dict[str, Any]:
    con: sqlite3.Connection = connect(db_path)
    try:
        row = fetch_retirement_eval_daily(con, plan_name=plan_name, asof=asof)
        if row is None:
            raise HTTPException(
                status_code=404,
                detail="No retirement_eval_daily found. Run: inv retirement seed-example && inv retirement refresh",
            )

        # Preserve current behavior: compute cashflow summary here (route used to).
        window = 30
        start = (asof - timedelta(days=window)).isoformat()
        cf = fetch_cashflow_sums(con, start_exclusive=start, end_inclusive=asof.isoformat())
        inflows = float(cf["inflows"])
        outflows = float(cf["outflows"])

        # Preserve current behavior: enrich 1m horizon with YTD + consistency by month snapshots.
        horizons = json.loads(str(row["horizons_json"]))
        inputs = json.loads(str(row["inputs_json"]))

        current_monthly = float(inputs.get("plan", {}).get("monthly_contribution_effective", 0.0))
        expected_monthly_behavior = float(horizons.get("1m", {}).get("expected", current_monthly))

        year = asof.year
        months_total = asof.month
        ytd_total = 0.0
        on_target = 0
        for mo in range(1, months_total + 1):
            prefix = f"{year:04d}-{mo:02d}"
            s = con.execute(
                """
                SELECT monthly_contribution_actual
                FROM manual_snapshot_daily
                WHERE asof_date LIKE ? || '%'
                ORDER BY asof_date DESC
                LIMIT 1;
                """,
                (prefix,),
            ).fetchone()
            actual = float(s["monthly_contribution_actual"] or 0.0) if s is not None else 0.0
            ytd_total += actual
            if expected_monthly_behavior > 0 and actual >= expected_monthly_behavior * 0.9:
                on_target += 1

        consistency = (on_target / months_total) if months_total > 0 else 1.0
        horizons.setdefault("1m", {})
        horizons["1m"]["ytd_contribution"] = float(ytd_total)
        horizons["1m"]["consistency"] = {"months_on_target": int(on_target), "months_total": int(months_total), "score": float(consistency)}

        # Repack row with enriched horizons_json/inputs_json for the viewmodel (no behavior change).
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

