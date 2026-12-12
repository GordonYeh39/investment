"""Daily wire formats. Real exports are never written by this package."""

from __future__ import annotations

from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from inv.performance.contracts import Book, Index, InvestmentProfile, Plan, Record
from inv.performance.evaluation import Report


class Source(Record):
    role: Literal["ibkr", "robinhood", "sp500_tr", "cash", "nasdaq100_tr"]
    revision: str = Field(min_length=1)
    available: AwareDatetime
    sha256: str = Field(pattern="^[0-9a-f]{64}$")


class Export(Record):
    schema_version: Literal["incumbents-v1"]
    origin: Literal["synthetic", "private"]
    profile: InvestmentProfile
    close: AwareDatetime
    generated: AwareDatetime
    sources: tuple[Source, ...]
    ibkr: Book
    robinhood: Book
    market: tuple[Index, ...]

    @model_validator(mode="after")
    def provenance(self):
        required = {"ibkr", "robinhood", "sp500_tr", "cash"}
        if self.profile.nasdaq_applicable:
            required.add("nasdaq100_tr")
        inputs = {"ibkr": self.ibkr, "robinhood": self.robinhood}
        for item in self.market:
            if item.binding.role in inputs:
                raise ValueError("duplicate source")
            inputs[item.binding.role] = item
        if (
            set(inputs) != required
            or {s.role for s in self.sources} != required
            or len(self.sources) != len(required)
        ):
            raise ValueError("incomplete sources")
        for s in self.sources:
            data = inputs[s.role]
            if isinstance(data, Book) and (data.role != s.role or data.scope != "actual"):
                raise ValueError("incorrect incumbent")
            if not self.close <= s.available <= self.generated or s.sha256 != data.digest():
                raise ValueError("publication or source hash mismatch")
        return self


class Entry(Record):
    version: str
    family: Literal["strategic", "tactical", "fundamental", "event", "risk", "cash"]
    rule: str
    evidence: str
    disposition: Literal["BASELINE", "ADAPT", "DEFER", "REJECT"]
    validation: str


class OrderIntent(Record):
    version: str
    frozen: AwareDatetime
    target: AwareDatetime
    action: Literal["BUY", "SELL", "HOLD", "WAIT", "BLOCKED"]
    asset: str | None = Field(default=None, min_length=1)
    size_usd: float = Field(ge=0)
    entry: str
    exit: str
    evidence: str
    alternative: str
    risk: str

    @model_validator(mode="after")
    def sizing(self):
        active = self.action in {"BUY", "SELL"}
        if active != (self.asset is not None) or active != (self.size_usd > 0):
            raise ValueError("invalid frozen instrument or size")
        return self


class Fill(Record):
    decision_digest: str
    at: AwareDatetime
    asset: str
    side: Literal["BUY", "SELL"]
    notional: float = Field(gt=0)
    cost: float = Field(ge=0)


class Paper(Record):
    book: Book
    decisions: tuple[OrderIntent, ...]
    fills: tuple[Fill, ...]


class Study(Record):
    plans: tuple[Plan, Plan, Plan]
    papers: tuple[Paper, ...]


class Artifact(Record):
    schema_version: Literal["daily-v1"] = "daily-v1"
    run_id: str
    mode: Literal["synthetic", "private"]
    as_of: AwareDatetime


class InvestmentPlan(Artifact):
    status: Literal["BLOCKED", "HOLD", "WAIT", "BUY", "SELL"]
    decisions: tuple[OrderIntent, ...]


class Ledger(Artifact):
    portfolios: tuple[Paper, ...]


class SessionFeedback(Record):
    """Net portfolio change after a target close, without claiming trade attribution."""

    decision_digest: str
    action: Literal["BUY", "SELL", "WAIT", "HOLD"]
    start: AwareDatetime
    end: AwareDatetime
    excess: float
    pending_digest: str


class Result(Record):
    latest: SessionFeedback | None = None  # Absent on archived results.
    plan: Plan
    report: Report
    verdict: Literal["UNDERPERFORM", "REVIEW", "INSUFFICIENT"]


class PerformanceReport(Artifact):
    results: tuple[Result, ...]


class Registry(Artifact):
    entries: tuple[Entry, ...]


class Feedback(Artifact):
    status: Literal["BLOCKED", "WAIT", "HOLD", "BUY", "SELL"]
    decision_hashes: tuple[str, ...]
    outcomes: tuple[str, ...]
    prior_outcomes: tuple[str, ...]
    cause: str
    corrective_action: str
    missing: tuple[str, ...]
