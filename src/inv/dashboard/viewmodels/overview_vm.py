from __future__ import annotations

import json
from typing import Any, List

from inv.dashboard.schemas import (
    CashflowSummary,
    DataFreshness,
    GoalCard,
    ImportantEvent,
    OpportunityReadiness,
    OverviewResponse,
    PortfolioSummary,
    SignalSummary,
)
from inv.dashboard.settings import load_dashboard_settings
from inv.dashboard.signal_ui import map_signal_engine_to_ui_copy
from inv.dashboard.evaluation_state import EVALUATION_FULL
from inv.retirement.service import opportunity_guidance_for_ui


def build_overview_response(
    *,
    root,
    asof_date: str,
    totals: dict[str, Any],
    evaluation_state: str,
    data_freshness: dict[str, Any],
    retirement: dict[str, Any],
    goal_rows,
    cashflow_window_days: int,
    inflows: float,
    outflows: float,
    important_rows,
    signal_row,
    opportunity_json: str | None = None,
) -> OverviewResponse:
    ui_defaults = load_dashboard_settings(root).get("ui_copy", {})
    trust = evaluation_state == EVALUATION_FULL
    ae_message = ""
    if not trust:
        ae_message = str(
            ui_defaults.get(
                "assets_partial_detail",
                "Partial data: non-IBKR balances only. Goals and headline totals may be incomplete until an IBKR snapshot exists for this date.",
            )
        )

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
                metrics_trusted=trust,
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
        ui_title, ui_sub = map_signal_engine_to_ui_copy(
            engine_state=engine_state,
            default_title=default_title,
            default_subtitle=default_sub,
        )
        signal = SignalSummary(
            asof_date=str(signal_row["asof_date"]),
            ui_title=ui_title,
            ui_subtitle=ui_sub,
            engine_state=engine_state,
            score=score,
            triggered={k: bool(v) for k, v in triggered.items()},
        )

    opportunity: OpportunityReadiness | None = None
    if trust and opportunity_json:
        try:
            opp_raw = json.loads(str(opportunity_json))
            readiness = str(opp_raw["readiness"])
            opportunity = OpportunityReadiness(
                deployable_capital=float(opp_raw["deployable_capital"]),
                dry_powder_ratio=float(opp_raw["dry_powder_ratio"]),
                readiness=readiness,
                guidance=opportunity_guidance_for_ui(engine_state=signal.engine_state, readiness=readiness),
            )
        except Exception:
            opportunity = None

    net = inflows + outflows
    has_ledger = abs(float(inflows)) + abs(float(outflows)) > 1e-9

    es = str(evaluation_state)
    if es not in ("FULL", "PARTIAL_NO_IBKR"):
        es = "PARTIAL_NO_IBKR"
    has_ibkr_flag = bool(data_freshness.get("has_ibkr"))

    return OverviewResponse(
        asof_date=asof_date,
        goals=goal_cards,
        cashflow=CashflowSummary(
            window_days=cashflow_window_days,
            inflows=inflows,
            outflows=outflows,
            net=net,
            has_ledger_activity=has_ledger,
        ),
        important=events,
        portfolio=portfolio,
        signal=signal,
        opportunity=opportunity,
        assets_evaluation_complete=trust,
        assets_evaluation_message=ae_message,
        evaluation_state=es,  # type: ignore[arg-type]
        has_ibkr=has_ibkr_flag,
        data_freshness=DataFreshness(
            has_ibkr=has_ibkr_flag,
            ibkr_date=data_freshness.get("ibkr_date"),
        ),
        retirement=dict(retirement),
    )
