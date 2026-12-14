"""V4.1 private interchange. JSON schemas derive from these same typed validators."""

from datetime import date
from typing import Annotated, Literal
from pydantic import AwareDatetime, Field, PositiveFloat, TypeAdapter
from inv.performance.contracts import Record
from inv.performance.allocation import AllocationReview

Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")]
Hash = Annotated[str, Field(pattern="^[0-9a-f]{64}$")]
Text = Annotated[str, Field(min_length=1, pattern=r"\S")]
Money = Annotated[float, Field(ge=0)]
Agent = Literal["A1", "A2", "A3", "A4", "A5", "A6"]
Status = Literal["PASS", "FAIL", "BLOCKED", "NOT_APPLICABLE"]
Version = Literal["4.1"]
FILES = dict(
    zip(
        ("A1", "A2", "A3", "A4", "A5", "A6"),
        ("intelligence", "portfolio", "beta", "alpha", "decision", "evaluation"),
    )
)
NEEDS = {
    "A1": (),
    "A2": (),
    "A3": ("A1", "A2"),
    "A4": ("A1", "A2"),
    "A5": tuple(FILES)[:4],
    "A6": tuple(FILES)[:5],
}


class Ref(Record):
    producer: Agent
    artifact_id: Id
    workflow_run_id: Id
    agent_run_id: Id
    schema_version: Literal["4.1", "4.2"]
    sha256: Hash


class Evidence(Record):
    source: Id
    kind: Literal["market", "snapshot", "outcome", "support", "history"]
    observed: AwareDatetime
    available: AwareDatetime
    sha256: Hash


class Envelope(Record):
    schema_version: Version
    artifact_id: Id
    workflow_run_id: Id
    agent_run_id: Id
    agent_version: Id
    prompt_version: Id
    model_id: Id | None
    policy_commit: Annotated[str, Field(pattern="^[0-9a-f]{40}$")]
    trading_date: date
    scheduled_at_utc: AwareDatetime
    started_at_utc: AwareDatetime
    completed_at_utc: AwareDatetime
    data_cutoff_utc: AwareDatetime
    input_artifacts: tuple[Ref, ...]
    execution_status: Status
    validation_status: Status
    missing_data: tuple[Text, ...]
    evidence: tuple[Evidence, ...]
    checks: dict[Id, Status]
    follow_up: tuple[Text, ...]
    resources: dict[Id, Money | None] = Field(default_factory=dict)


class Quote(Record):
    instrument: Id
    currency: Id
    price: PositiveFloat
    prior: PositiveFloat
    eps: float | None


class Market(Record):
    quote: Quote
    change: float


class Holding(Record):
    asset: Id
    currency: Id
    units: PositiveFloat
    price: PositiveFloat
    leverage: float
    value: PositiveFloat
    weight: Money


class Book(Record):
    mandate: Literal["strategic", "finite"]
    currency: Id
    cash: Money
    settled: Money | None
    buying_power: Money | None
    pending_debits: Money
    commitments: Money
    available: Money
    posted: Money
    previous_cash: Money
    net_cash_flow: float
    holdings: tuple[Holding, ...]
    nav: PositiveFloat
    gross_exposure: Money
    actions_reconciled: bool


class Portfolio(Record):
    books: tuple[Book, Book]


class CostScenario(Record):
    """Explicit scenario, never a tax determination. No implicit loss credit."""

    alternative: Id
    fee: Money
    spread_slippage_bps: Money
    sold_basis: Money
    gain_rate: float = Field(ge=0, le=1)
    remaining_settled: Money


class Proposal(Record):
    costs: tuple[CostScenario, ...] = ()

    allocation: AllocationReview
    pe: float | None
    assumptions: tuple[Text, ...] = Field(min_length=1)
    contrary: Text


class Decision(Record):
    mandate: Literal["strategic", "finite"]
    participation: Literal["answer", "abstained", "unavailable"]
    choice: Id | None
    capital: PositiveFloat
    benchmark: Id
    benchmark_capital: PositiveFloat
    end: date
    assumptions: Text
    invalidation: Text


class PathPoint(Record):
    day: date
    flow: float
    wealth: PositiveFloat
    benchmark_wealth: PositiveFloat


class Outcome(Record):
    decision_digest: Hash
    benchmark: Id
    basis: Literal["realized", "hypothetical"]
    points: tuple[PathPoint, ...] = Field(min_length=1)
    # Both paths are net of explicitly evidenced costs, with opening flows.
    fees: Money
    tax: Money | None
    operating_cost: Money | None


class Evaluation(Record):
    outcome: Outcome
    total_return: float
    excess_return: float
    drawdown: float
    volatility: Money | None
    sharpe: float | None


class Intelligence(Envelope):
    agent_id: Literal["A1"]
    result: Market | None


class Risk(Envelope):
    agent_id: Literal["A2"]
    result: Portfolio | None


class Beta(Envelope):
    agent_id: Literal["A3"]
    result: Proposal | None


class Alpha(Envelope):
    agent_id: Literal["A4"]
    result: Proposal | None


class Committee(Envelope):
    agent_id: Literal["A5"]
    result: Decision | None


class Review(Envelope):
    agent_id: Literal["A6"]
    result: Evaluation | None


Artifact = Annotated[
    Intelligence | Risk | Beta | Alpha | Committee | Review, Field(discriminator="agent_id")
]
ADAPTER = TypeAdapter(Artifact)


def schema():
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:inv:artifact:4.1",
        **ADAPTER.json_schema(),
    }
