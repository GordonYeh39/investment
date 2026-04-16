from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Dict

from inv.dashboard.settings import load_dashboard_settings
from inv.dashboard.totals import consolidated_liquid_cash


def emergency_cash_floor_usd(*, root: Path) -> float:
    settings = load_dashboard_settings(root)
    opp = settings.get("opportunity") or {}
    raw = opp.get("emergency_cash_floor_usd", 15_000)
    return max(0.0, float(raw))


def compute_deployable_capital(*, total_cash: float, emergency_cash_floor: float) -> float:
    return max(0.0, float(total_cash) - max(0.0, float(emergency_cash_floor)))


def compute_dry_powder_ratio(*, deployable_capital: float, current_assets: float) -> float:
    if current_assets <= 0:
        return 0.0
    return float(deployable_capital) / float(current_assets)


def compute_opportunity_readiness(*, dry_powder_ratio: float) -> str:
    r = float(dry_powder_ratio)
    if r < 0.03:
        return "Low"
    if r < 0.08:
        return "Limited"
    if r < 0.15:
        return "Ready"
    return "Strong"


def build_opportunity_payload(
    *,
    total_cash: float,
    current_assets: float,
    emergency_cash_floor: float,
) -> Dict[str, Any]:
    deployable = compute_deployable_capital(total_cash=total_cash, emergency_cash_floor=emergency_cash_floor)
    ratio = compute_dry_powder_ratio(deployable_capital=deployable, current_assets=current_assets)
    readiness = compute_opportunity_readiness(dry_powder_ratio=ratio)
    return {
        "deployable_capital": round(float(deployable), 2),
        "dry_powder_ratio": round(float(ratio), 6),
        "readiness": readiness,
    }


def strong_market_signal(*, engine_state: str) -> bool:
    """Deterministic rule: which signal engine states count as a strong accumulation context for opportunity copy."""
    return engine_state in ("Aggressive accumulation", "Gradual accumulation")


def opportunity_guidance_for_ui(*, engine_state: str, readiness: str) -> str:
    """
    Short UI line combining signal domain state + opportunity readiness (retirement extension).
    Keep in retirement domain so view models only shape data.
    """
    if not strong_market_signal(engine_state=engine_state):
        return "No strong signal — continue periodic ETF investing"
    if readiness in ("Low", "Limited"):
        return "Strong signal but low deployable capital"
    return "Strong signal with deployable capital available"


def opportunity_json_for_eval(*, con, root: Path, asof: date, current_assets: float) -> str:
    cash = consolidated_liquid_cash(con, asof=asof)
    floor = emergency_cash_floor_usd(root=root)
    payload = build_opportunity_payload(
        total_cash=float(cash["total_cash"]),
        current_assets=float(current_assets),
        emergency_cash_floor=floor,
    )
    return json.dumps(payload, sort_keys=True)
