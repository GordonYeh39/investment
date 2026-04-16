from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Dict, Literal, Optional, TypedDict

EvaluationState = Literal["FULL", "PARTIAL_NO_IBKR", "STALE"]

EVALUATION_FULL: EvaluationState = "FULL"
EVALUATION_PARTIAL_NO_IBKR: EvaluationState = "PARTIAL_NO_IBKR"
EVALUATION_STALE: EvaluationState = "STALE"


class DataFreshnessDict(TypedDict):
    has_ibkr: bool
    ibkr_date: str | None


class EvaluationContextDict(TypedDict):
    evaluation_state: EvaluationState
    data_freshness: DataFreshnessDict


def evaluation_context(
    *,
    totals: Dict[str, Any],
    asof: date,
    root: Optional[Path] = None,
    timezone: Optional[str] = None,
) -> EvaluationContextDict:
    """
    Single source for portfolio evaluation completeness (data integrity).

    - FULL: at least one IBKR snapshot row exists for the evaluated as-of date.
    - PARTIAL_NO_IBKR: no IBKR rows for that date (never use manual ibkr_total).
    - STALE: optional — IBKR exists for `asof`, but `asof` is older than
      `data_integrity.evaluation_stale_if_asof_older_than_days` vs today in `timezone`.
    """
    has_ibkr = str(totals.get("ibkr_snapshot_status")) == "ok"
    ibkr_date: str | None = asof.isoformat() if has_ibkr else None

    if not has_ibkr:
        return {
            "evaluation_state": EVALUATION_PARTIAL_NO_IBKR,
            "data_freshness": {"has_ibkr": False, "ibkr_date": None},
        }

    state: EvaluationState = EVALUATION_FULL
    if root is not None and timezone is not None:
        from inv.dashboard.settings import load_dashboard_settings

        di = load_dashboard_settings(root).get("data_integrity") or {}
        raw = di.get("evaluation_stale_if_asof_older_than_days")
        if raw is not None:
            from inv.util.timeutil import today_in_tz

            today = today_in_tz(timezone)
            if (today - asof).days > int(raw):
                state = EVALUATION_STALE

    return {
        "evaluation_state": state,
        "data_freshness": {"has_ibkr": True, "ibkr_date": ibkr_date},
    }


def retirement_metrics_allowed(state: EvaluationState) -> bool:
    return state == EVALUATION_FULL
