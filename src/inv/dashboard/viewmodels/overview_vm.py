from __future__ import annotations

import json
from typing import Any, List, Optional

from inv.dashboard.schemas import (
    CashflowSummary,
    GoalCard,
    ImportantEvent,
    OpportunityReadiness,
    OverviewResponse,
    PortfolioSummary,
    SignalSummary,
)
from inv.dashboard.settings import load_dashboard_settings


def _strong_market_signal(*, engine_state: str) -> bool:
    return engine_state in ("Aggressive accumulation", "Gradual accumulation")


def _opportunity_guidance(*, engine_state: str, readiness: str) -> str:
    if not _strong_market_signal(engine_state=engine_state):
        return "No strong signal — continue periodic ETF investing"
    if readiness in ("Low", "Limited"):
        return "Strong signal but low deployable capital"
    return "Strong signal with deployable capital available"


def build_overview_response(
    *,
    root,
    asof_date: str,
    totals: dict[str, Any],
    goal_rows,
    cashflow_window_days: int,
    inflows: float,
    outflows: float,
    important_rows,
    signal_row,
    opportunity_json: str | None = None,
) -> OverviewResponse:
    goal_cards: List[GoalCard] = []
    for r in goal_rows:
        goal_cards.append(
            GoalCard(
                goal_id=int(r["goal_id"]),
                name=str(r["name"]),
                horizon_label=str(r["name"]),
                target_amount=float(r["target_amount"]),
                expected_amount=float(r["expected_amount"]),
                actual_total_assets=float(r["actual_total_assets"]),
                progress_pct=float(r["progress_pct"]),
                status=str(r["status"]),
                gap_amount=float(r["gap_amount"]),
                required_monthly_contribution=float(r["required_monthly_contribution"])
                if r["required_monthly_contribution"] is not None
                else None,
            )
        )

    events: List[ImportantEvent] = []
    for er in important_rows:
        try:
            details = json.loads(str(er["details_json"]))
        except Exception:
            details = {"raw": str(er["details_json"])}
        events.append(
            ImportantEvent(
                asof_date=str(er["asof_date"]),
                kind=str(er["kind"]),
                severity=str(er["severity"]),
                title=str(er["title"]),
                details=details,
            )
        )

    ui_defaults = load_dashboard_settings(root).get("ui_copy", {})
    ibkr_status = str(totals.get("ibkr_snapshot_status", "ok"))
    ibkr_msg = ""
    if ibkr_status == "missing_for_asof":
        ibkr_msg = str(
            ui_defaults.get(
                "ibkr_snapshot_missing_detail",
                "No IBKR snapshot for this date. Totals include non-IBKR balances only.",
            )
        )

    gaps_raw = totals.get("data_gaps")
    data_gaps: list[str] = [str(x) for x in gaps_raw] if isinstance(gaps_raw, list) else []

    portfolio = PortfolioSummary(
        asof_date=asof_date,
        total_assets=float(totals["total"]),
        ibkr_total=float(totals["ibkr_total"]),
        manual_total=float(totals["manual_total"]),
        ibkr_breakdown=dict(totals["ibkr_breakdown"]),
        manual_breakdown=dict(totals["manual_breakdown"]),
        ibkr_snapshot_status=ibkr_status,
        ibkr_snapshot_message=ibkr_msg,
        data_gaps=data_gaps,
    )

    default_title = str(ui_defaults.get("default_signal_title", "No strong signal"))
    default_sub = str(ui_defaults.get("default_signal_subtitle", "Continue periodic ETF investing"))

    if signal_row is None:
        signal = SignalSummary(
            asof_date=asof_date,
            ui_title=default_title,
            ui_subtitle=default_sub,
            engine_state="none",
            score=0,
            triggered={},
        )
    else:
        try:
            triggered = json.loads(str(signal_row["triggered_json"]))
        except Exception:
            triggered = {}
        engine_state = str(signal_row["state"])
        score = int(signal_row["score"] or 0)

        # Preserve current UI mapping (calm defaults if unknown)
        if engine_state == "Aggressive accumulation":
            ui_title = "Strong accumulation opportunity"
            ui_sub = "Consider accelerating contributions if your plan allows."
        elif engine_state == "Gradual accumulation":
            ui_title = "Gradual accumulation opportunity"
            ui_sub = "Environment supports gradual accumulation."
        elif engine_state == "Slow down / risk control":
            ui_title = "Risk elevated"
            ui_sub = "Consider slowing down contributions temporarily."
        else:
            ui_title = default_title
            ui_sub = default_sub

        signal = SignalSummary(
            asof_date=str(signal_row["asof_date"]),
            ui_title=ui_title,
            ui_subtitle=ui_sub,
            engine_state=engine_state,
            score=score,
            triggered={k: bool(v) for k, v in triggered.items()},
        )

    opportunity: OpportunityReadiness | None = None
    if opportunity_json:
        try:
            opp_raw = json.loads(str(opportunity_json))
            readiness = str(opp_raw["readiness"])
            opportunity = OpportunityReadiness(
                deployable_capital=float(opp_raw["deployable_capital"]),
                dry_powder_ratio=float(opp_raw["dry_powder_ratio"]),
                readiness=readiness,
                guidance=_opportunity_guidance(engine_state=signal.engine_state, readiness=readiness),
            )
        except Exception:
            opportunity = None

    return OverviewResponse(
        asof_date=asof_date,
        goals=goal_cards,
        cashflow=CashflowSummary(window_days=cashflow_window_days, inflows=inflows, outflows=outflows, net=inflows + outflows),
        important=events,
        portfolio=portfolio,
        signal=signal,
        opportunity=opportunity,
    )

