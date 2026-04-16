from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class GoalCard(BaseModel):
    goal_id: int
    name: str
    horizon_label: str
    target_amount: float
    expected_amount: float
    actual_total_assets: float
    progress_pct: float
    status: str
    gap_amount: float
    required_monthly_contribution: Optional[float] = None
    metrics_trusted: bool = True


class CashflowSummary(BaseModel):
    window_days: int
    inflows: float
    outflows: float
    net: float
    has_ledger_activity: bool = False


class ImportantEvent(BaseModel):
    asof_date: str
    kind: str
    severity: str
    title: str
    details: Dict[str, Any] = Field(default_factory=dict)


class PortfolioSummary(BaseModel):
    asof_date: str
    total_assets: float
    ibkr_total: float
    manual_total: float
    ibkr_breakdown: Dict[str, float] = Field(default_factory=dict)
    manual_breakdown: Dict[str, float] = Field(default_factory=dict)
    ibkr_snapshot_status: str = "ok"
    ibkr_snapshot_message: str = ""
    data_gaps: List[str] = Field(default_factory=list)


class SignalSummary(BaseModel):
    asof_date: str
    ui_title: str
    ui_subtitle: str
    engine_state: str
    score: int
    triggered: Dict[str, bool] = Field(default_factory=dict)


class OpportunityReadiness(BaseModel):
    deployable_capital: float
    dry_powder_ratio: float
    readiness: str
    guidance: str


class DataFreshness(BaseModel):
    has_ibkr: bool
    ibkr_date: Optional[str] = None


class OverviewResponse(BaseModel):
    asof_date: str
    goals: List[GoalCard]
    cashflow: CashflowSummary
    important: List[ImportantEvent]
    portfolio: PortfolioSummary
    signal: SignalSummary
    opportunity: Optional[OpportunityReadiness] = None
    assets_evaluation_complete: bool = True
    assets_evaluation_message: str = ""
    evaluation_state: Literal["FULL", "PARTIAL_NO_IBKR"]
    has_ibkr: bool = False
    data_freshness: DataFreshness
    retirement: Dict[str, Any] = Field(default_factory=dict)
