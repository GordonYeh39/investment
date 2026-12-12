from __future__ import annotations

import hashlib
from datetime import date
from typing import Literal, Protocol

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, PositiveFloat, model_validator


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, allow_inf_nan=False, hide_input_in_errors=True
    )

    def digest(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()


Scope = Literal["historical", "forward", "actual"]
Role = Literal[
    "sp500_tr",
    "nasdaq100_tr",
    "ibkr",
    "robinhood",
    "combined",
    "passive",
    "non_ai",
    "cash",
    "previous",
    "without_ai",
]
INCUMBENTS = {"ibkr", "robinhood", "combined"}


class InvestmentProfile(Record):
    currency: Literal["USD"]
    mandate: str = Field(min_length=1)
    nasdaq_applicable: bool
    risk_match_method: str = Field(min_length=1)


class Binding(Record):
    role: Role
    version: str = Field(min_length=1)


class Criteria(Record):
    min_periods: int = Field(ge=2)
    block: int = Field(gt=0)
    min_excess: float = Field(ge=0)
    min_ir: float = Field(ge=0)
    max_tracking_error: PositiveFloat
    max_drawdown_loss: PositiveFloat = Field(le=1)
    max_tail_loss: PositiveFloat = Field(le=1)


class Plan(Record):
    version: str = Field(min_length=1)
    profile: InvestmentProfile
    level: Literal["A", "B", "C"]
    scope: Scope
    start: date
    end: date
    cohorts: tuple[Binding, ...]
    primary: Role
    previous_version: str | None
    criteria: Criteria
    core_version: str | None = None

    @model_validator(mode="after")
    def selection(self):
        bindings = {b.role: b.version for b in self.cohorts}
        roles = set(bindings)
        if self.start >= self.end or len(roles) != len(self.cohorts):
            raise ValueError("invalid comparison window or repeated role")
        if not {"cash", "sp500_tr", "passive", self.primary} <= roles:
            raise ValueError("missing required benchmark")
        if ("nasdaq100_tr" in roles) != self.profile.nasdaq_applicable:
            raise ValueError("mandate mismatch")
        if (
            bindings.get("previous") != self.previous_version
            or self.version == self.previous_version
        ):
            raise ValueError("prior version mismatch")
        allowed = {
            "A": {"sp500_tr", "nasdaq100_tr", "passive"},
            "B": INCUMBENTS,
            "C": {"without_ai"},
        }
        if self.primary not in allowed[self.level]:
            raise ValueError("wrong primary for comparison level")
        if self.level == "C" and ("combined" not in roles or not self.core_version):
            raise ValueError("combined reference missing")
        if self.level != "C" and "without_ai" in roles:
            raise ValueError("intervention control outside level C")
        if self.scope == "actual" and (self.level != "A" or roles & {"previous", "without_ai"}):
            raise ValueError("counterfactual outcomes are simulations")
        if self.criteria.block * 2 > self.criteria.min_periods:
            raise ValueError("insufficient independent blocks")
        return self


class Position(Record):
    asset: str = Field(min_length=1)
    value: PositiveFloat


class PortfolioSnapshot(Record):
    at: AwareDatetime
    cash: float = Field(ge=0)
    holdings: tuple[Position, ...]
    cost: float = Field(ge=0)
    traded: float = Field(ge=0)
    actions_reconciled: Literal[True]

    @model_validator(mode="after")
    def unique(self):
        if len({p.asset for p in self.holdings}) != len(self.holdings):
            raise ValueError("duplicate position")
        return self


class HoldingsHistory(Record):
    snapshots: tuple[PortfolioSnapshot, ...]


class Flow(Record):
    at: AwareDatetime
    amount: float


class CashFlowHistory(Record):
    # Complete signed external cash flows posted immediately after valuation.
    flows: tuple[Flow, ...]


class NAVHistory(Record):
    closes: tuple[AwareDatetime, ...]
    values: tuple[PositiveFloat, ...]


class Book(Record):
    role: Role | Literal["candidate"]
    risk_match_method: str | None = None
    scope: Scope
    version: str
    currency: Literal["USD"]
    basis: Literal["net_total_return"]
    holdings: HoldingsHistory
    external: CashFlowHistory
    nav: NAVHistory
    # Same frozen core policy and universe for both C arms.
    core: str | None = None


class Index(Record):
    binding: Binding
    currency: Literal["USD"]
    basis: Literal["total_return"]
    nav: NAVHistory


class PortfolioDataProvider(Protocol):
    def portfolio(self, version: str) -> Book: ...


class BenchmarkDataProvider(Protocol):
    def benchmark(self, binding: Binding) -> Book | Index: ...


class DecisionReceipt(Record):
    frozen: AwareDatetime
    accepted: AwareDatetime


class Attestation(Record):
    plan_digest: str
    evidence_digest: str
    registered: AwareDatetime
    decisions: tuple[DecisionReceipt, ...]


class BatchProof(Attestation):
    """Parallel to decisions, not to days. Empty sessions still require verified marks."""

    targets: tuple[date, ...]
    batch_ids: tuple[str, ...]


class ReceiptVerifier(Protocol):
    """Trusted runtime must check pre-launch plan and every prospective decision."""

    def verify(self, plan: Plan, evidence_digest: str) -> Attestation: ...
