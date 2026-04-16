from __future__ import annotations

from datetime import date
from typing import Any, Dict

from inv.retirement.service import build_retirement_dashboard_payload


def build_retirement_overview(
    *,
    row,
    asof_d: date,
    cashflow_window_days: int,
    inflows: float,
    outflows: float,
) -> Dict[str, Any]:
    """API/UI shaping only; domain logic lives in inv.retirement.service."""
    return build_retirement_dashboard_payload(
        row=row,
        asof_d=asof_d,
        cashflow_window_days=cashflow_window_days,
        inflows=inflows,
        outflows=outflows,
    )
