from __future__ import annotations

from datetime import date
from typing import Any, Dict, Literal, TypedDict

from inv.dashboard.totals import is_ibkr_complete_from_totals

EvaluationState = Literal["FULL", "PARTIAL_NO_IBKR"]

EVALUATION_FULL: EvaluationState = "FULL"
EVALUATION_PARTIAL_NO_IBKR: EvaluationState = "PARTIAL_NO_IBKR"


class DataFreshnessDict(TypedDict):
    has_ibkr: bool
    ibkr_date: str | None


class EvaluationContextDict(TypedDict):
    evaluation_state: EvaluationState
    data_freshness: DataFreshnessDict


def evaluation_context(*, totals: Dict[str, Any], asof: date) -> EvaluationContextDict:
    """
    Single source for IBKR completeness for the evaluated as-of date.

    - FULL: at least one `ibkr_snapshot_daily` row for `asof` (see totals.ibkr_snapshot_status == "ok").
    - PARTIAL_NO_IBKR: otherwise. Never substitutes manual ibkr_total.
    """
    has_ibkr = is_ibkr_complete_from_totals(totals)
    ibkr_date: str | None = asof.isoformat() if has_ibkr else None
    state: EvaluationState = EVALUATION_FULL if has_ibkr else EVALUATION_PARTIAL_NO_IBKR
    return {
        "evaluation_state": state,
        "data_freshness": {"has_ibkr": has_ibkr, "ibkr_date": ibkr_date},
    }


def retirement_metrics_allowed(state: EvaluationState) -> bool:
    return state == EVALUATION_FULL
