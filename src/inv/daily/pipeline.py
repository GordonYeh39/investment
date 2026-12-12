"""In-memory daily orchestration. No broker clients or private output sinks."""

from __future__ import annotations

import hashlib
import hmac
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from pydantic import TypeAdapter

from inv import core, kernel
from inv.performance import contracts, evaluation, providers
from inv.performance.contracts import Book, Index, Plan, ReceiptVerifier
from inv.performance.evaluation import Path as Valuations
from inv.performance.evaluation import evaluate
from inv.performance.providers import Bundle, Reference, _read, combined
from inv.prospective import CAL, window

from .models import (
    Entry,
    Export,
    Feedback,
    InvestmentPlan,
    Ledger,
    OrderIntent,
    Paper,
    PerformanceReport,
    Registry,
    Result,
    SessionFeedback,
    Study,
)

REGISTRY = Path(__file__).with_name("registry.json")
ARTIFACTS = (InvestmentPlan, Ledger, PerformanceReport, Registry, Feedback)


class DailyVerifier(ReceiptVerifier, Protocol):
    def verify_prior(self, ledger_digest: str) -> bool:
        """Authenticate the exact prior ledger and pre-open decision receipts."""
        ...


def validate_export(raw: bytes, expected_hash: str):
    if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), expected_hash):
        raise ValueError("export digest")
    data = Export.model_validate_json(raw)
    times = data.ibkr.nav.closes
    if len(times) < 3 or times[-1] != data.close:
        raise ValueError("incomplete export")
    expected = tuple(
        CAL.session_close(s)
        for s in CAL.sessions_in_range(
            times[0].astimezone(timezone.utc).date(), data.close.astimezone(timezone.utc).date()
        )
    )
    for b in (data.ibkr, data.robinhood):
        Valuations(b, expected)
    for m in data.market:
        if m.nav.closes != expected or len(m.nav.values) != len(expected):
            raise ValueError("index alignment")
    return data


def check_history(paper: Paper, previous: Paper | None):
    """Accept a single new forward mark only against yesterday's sealed intent."""
    b = paper.book
    times = b.nav.closes
    if (
        not times
        or not b.nav.values
        or b.nav.values[0] != 1000
        or len(paper.decisions) != len(times) - 1
    ):
        raise ValueError("incomplete ledger")
    if b.scope == "forward":
        if previous is None or previous.book.scope != "forward":
            raise ValueError("missing prior ledger")
        prior = previous.book
        if (
            prior.role != b.role
            or prior.core != b.core
            or prior.risk_match_method != b.risk_match_method
            or prior.nav.closes != times[:-1]
            or prior.nav.values != b.nav.values[:-1]
            or prior.holdings.snapshots != b.holdings.snapshots[:-1]
            or prior.external.flows != tuple(f for f in b.external.flows if f.at != times[-1])
            or previous.decisions != paper.decisions
            or previous.fills != tuple(f for f in paper.fills if f.at != times[-1])
        ):
            raise ValueError("revised prior evidence")
    fills = {}
    for f in paper.fills:
        if f.at in fills:
            raise ValueError("only one aggregate fill per close supported")
        fills[f.at] = f
    for t, decision, before, mark in zip(
        times, paper.decisions, b.holdings.snapshots, b.holdings.snapshots[1:]
    ):
        if decision.action == "SELL" and not any(
            pos.asset == decision.asset for pos in before.holdings
        ):
            raise ValueError("no prior long position")
        session = CAL.next_session(t.astimezone(timezone.utc).date())
        if (
            decision.action == "BLOCKED"
            or decision.version != b.version
            or not t <= decision.frozen < CAL.session_open(session)
            or decision.target != mark.at
            or decision.target != CAL.session_close(session)
        ):
            raise ValueError("late or misaligned decision")
        fill = fills.pop(mark.at, None)
        if not fill:
            if mark.traded or decision.action in {"BUY", "SELL"} or decision.size_usd:
                raise ValueError("missed or unrecorded fill")
        elif (
            fill.side != decision.action
            or fill.asset != decision.asset
            or fill.decision_digest != decision.digest()
            or not math.isclose(fill.notional, mark.traded)
            or fill.notional > decision.size_usd
            or not math.isclose(fill.cost, mark.cost)
        ):
            raise ValueError("unmatched fill")
    if fills:
        raise ValueError("orphan fill")


def _validated_books(plan, portfolios, prior, receipts, mode, intervention):
    papers = {x.book.role: x for x in portfolios}
    versions = {x.book.version for x in portfolios}
    required = {"candidate", "passive"}
    if intervention:
        required.add("without_ai")
    if plan.previous_version:
        required.add("previous")
    if (
        set(papers) != required
        or len(versions) != len(portfolios)
        or len(papers) != len(portfolios)
    ):
        raise ValueError
    old = {p.book.version: p for p in prior.portfolios} if prior else {}
    if plan.scope == "forward" and (
        not prior
        or prior.mode != mode
        or set(old) != versions
        or receipts is None
        or receipts.verify_prior(prior.digest()) is not True
    ):
        raise ValueError
    for item in portfolios:
        if item.book.scope != plan.scope:
            raise ValueError
        check_history(item, old.get(item.book.version))

    return papers


def _relative(plan, pin, papers, sources, receipts):
    bundle = Bundle(
        candidate=papers["candidate"].book,
        references=tuple(Reference(binding=b, data=sources[b.role]) for b in plan.cohorts),
    )
    report = evaluate(plan, pin, bundle, bundle, receipts=receipts)
    primary = next(c for c in report.comparisons if c.role == plan.primary)
    verdict = (
        "UNDERPERFORM"
        if primary.excess < 0
        else "REVIEW"
        if report.criteria_met
        else "INSUFFICIENT"
    )
    # The order targeting today's close has no subsequent observation yet.
    # check_history paired each target with its mark. evaluate requires >=2 returns.
    previous, pending = papers["candidate"].decisions[-2:]
    candidate_return = report.candidate.last_session_return
    reference_return = primary.benchmark.last_session_return
    if candidate_return is None or reference_return is None:
        raise ValueError("missing session return")
    latest = SessionFeedback(
        decision_digest=previous.digest(),
        action=previous.action,
        start=previous.target.astimezone(timezone.utc),
        end=pending.target.astimezone(timezone.utc),
        excess=candidate_return - reference_return,
        pending_digest=pending.digest(),
    )
    return Result(plan=plan, report=report, verdict=verdict, latest=latest)


def feedback_line(result: Result) -> str:
    r, plan = result.report, result.plan
    c = next(x for x in r.comparisons if x.role == plan.primary)
    latest = result.latest
    if r.checks is None or latest is None:
        raise ValueError("missing evaluation checks")
    issues = ", ".join(f"{k}={v}" for k, v in r.checks.model_dump().items() if v != "PASS")
    return (
        f"{plan.level} vs {c.role} · {latest.start.date()} {latest.action} → "
        f"{latest.end.date()} net gap {latest.excess:+.3%} · "
        f"full period {c.excess:+.3%} · {result.verdict} · "
        f"{r.periods}/{plan.criteria.min_periods} periods · "
        f"fee effect {c.fee_contribution:+.3%} · unattributed {c.residual:+.3%} · "
        f"{issues or 'review only'}"
    )


def _pending(portfolios, entries, now, target, outcome):
    ledgers = []
    exclusions = ", ".join(
        e.family for e in entries if e.disposition in {"DEFER", "REJECT", "ADAPT"}
    )
    for paper in portfolios:
        book = paper.book
        exposure = 1 - book.holdings.snapshots[-1].cash / book.nav.values[-1]
        intent = OrderIntent(
            version=book.version,
            frozen=now,
            target=CAL.session_close(target),
            action="HOLD" if exposure > 0 else "WAIT",
            size_usd=0,
            entry=f"No approved active rule. R0 review required for {exclusions}.",
            exit="No discretionary change. Review mandate breaches before next close.",
            evidence="R0.md · " + outcome
            if book.role == "candidate"
            else "Frozen comparison control",
            alternative="Passive or accrued cash control",
            risk=f"Noncash exposure {exposure:.2%}. No trade authorization.",
        )
        ledgers.append(Paper(book=book, decisions=(*paper.decisions, intent), fills=paper.fills))

    return ledgers


def run_cohort(
    plan: Plan,
    pin: str,
    portfolios: tuple[Paper, ...],
    references: tuple[Index | Book, ...],
    *,
    prior: Ledger | None = None,
    receipts: DailyVerifier | None = None,
) -> tuple[Result, Ledger]:
    """One independently registered paper version. Receive only its actual/index sources.

    The private caller authenticates the inputs and keeps each ledger separately.
    Historical books can be evaluated but never receive a forward intent.
    """
    if plan.scope == "actual" or plan.digest() != pin:
        raise ValueError("frozen simulation plan required")
    papers = _validated_books(plan, portfolios, prior, receipts, "private", plan.level == "C")
    sources = {role: p.book for role, p in papers.items() if role != "candidate"}
    for ref in references:
        role = ref.binding.role if isinstance(ref, Index) else ref.role
        if role in sources or role == "candidate":
            raise ValueError("duplicate role")
        sources[role] = ref
    if set(sources) != {b.role for b in plan.cohorts}:
        raise ValueError("incorrect cohort sources")
    result = _relative(plan, pin, papers, sources, receipts)
    if plan.scope == "forward":
        now = datetime.now(timezone.utc)
        day, target, deadline = window(now)
        if day != plan.end.isoformat() or now >= deadline:
            raise ValueError("outside observation window")
        entries = TypeAdapter(tuple[Entry, ...]).validate_json(REGISTRY.read_bytes())
        portfolios = tuple(_pending(portfolios, entries, now, target, feedback_line(result)))
    else:
        now = CAL.session_close(plan.end)
    return result, Ledger(
        run_id=result.report.evidence_digest, mode="private", as_of=now, portfolios=portfolios
    )


def run(
    raw: bytes,
    expected_hash: str,
    study: Study,
    plan_pins: tuple[str, ...],
    now: datetime,
    *,
    synthetic: bool,
    prior: Ledger | None = None,
    receipts: DailyVerifier | None = None,
):
    """The caller supplies independently authenticated plan pins and prior state."""
    mode = "synthetic" if synthetic else "private"
    entries = ()
    stage = "research registry"
    registry = b""
    results = []
    try:
        registry = REGISTRY.read_bytes()
        stage = "export"
        data = validate_export(raw, expected_hash)
        if data.origin != mode or now.tzinfo is None:
            raise ValueError
        stage = "stale or unavailable observation"
        day, target, deadline = window(now)
        if data.close != CAL.session_close(day) or not data.generated <= now < deadline:
            raise ValueError
        stage = "research registry"
        entries = TypeAdapter(tuple[Entry, ...]).validate_json(registry)
        if len({e.family for e in entries}) != 6 or len({e.version for e in entries}) != len(
            entries
        ):
            raise ValueError
        stage = "frozen plan"
        plans = study.plans
        if (
            tuple(p.level for p in plans) != ("A", "B", "C")
            or tuple(p.digest() for p in plans) != plan_pins
            or any(
                p.profile != data.profile
                or p.end != data.close.date()
                or p.scope != plans[0].scope
                or p.version != plans[0].version
                for p in plans
            )
            or plans[0].scope == "actual"
            or (synthetic and plans[0].scope != "historical")
        ):
            raise ValueError
        stage = "ledger continuity"
        papers = _validated_books(plans[0], study.papers, prior, receipts, mode, intervention=True)
        stage = "synchronized evaluation"
        sources = {m.binding.role: m for m in data.market}
        sources.update(
            ibkr=data.ibkr,
            robinhood=data.robinhood,
            combined=combined("combined-v1", data.ibkr, data.robinhood),
        )
        sources.update({role: x.book for role, x in papers.items() if role != "candidate"})
        for plan, pin in zip(plans, plan_pins):
            roles = set(sources)
            if plan.level != "C":
                roles.remove("without_ai")
            if {b.role for b in plan.cohorts} != roles:
                raise ValueError
            results.append(_relative(plan, pin, papers, sources, receipts))
        stage = ""
    except (ValueError, KeyError, IndexError, OSError, ArithmeticError, TypeError, RuntimeError):
        results = []
    # Content address includes failure reason and all sources. No exception values escape.
    logic = hashlib.sha256()
    for file in [
        *sorted(REGISTRY.parent.glob("*.py")),
        *(Path(m.__file__) for m in (contracts, evaluation, providers, core, kernel)),
    ]:
        logic.update(file.read_bytes())
    key = [
        logic.hexdigest(),
        mode,
        now.isoformat(),
        expected_hash,
        hashlib.sha256(raw).hexdigest(),
        study.digest(),
        *plan_pins,
        hashlib.sha256(registry).hexdigest(),
        prior.digest() if prior else "",
        stage,
    ]
    run_id = hashlib.sha256(
        "\n".join(["daily-v1", *key, *(x.digest() for x in results)]).encode()
    ).hexdigest()
    header = {"run_id": run_id, "mode": mode, "as_of": now}
    outcomes = []
    decisions = []
    ledgers = []
    if not stage:
        outcomes = [feedback_line(result) for result in results]
        ledgers = _pending(study.papers, entries, now, target, outcomes[0])
        decisions = [paper.decisions[-1] for paper in ledgers]
    status = (
        "BLOCKED" if stage else next(d.action for d in decisions if d.version == plans[0].version)
    )
    return (
        InvestmentPlan(**header, status=status, decisions=decisions),
        Ledger(**header, portfolios=ledgers),
        PerformanceReport(**header, results=results),
        Registry(**header, entries=entries),
        Feedback(
            **header,
            status=status,
            decision_hashes=[x.digest() for x in decisions],
            outcomes=outcomes,
            prior_outcomes=[]
            if stage
            else [
                f"{x.decisions[-1].digest()} · {x.decisions[-1].action} · NAV {x.book.nav.values[-1]:.2f} · traded {x.book.holdings.snapshots[-1].traded:.2f}"
                for x in study.papers
            ],
            cause=stage
            or "No active strategy approved. Fee effect isolated, residual unattributed.",
            corrective_action="Quarantine and reconcile source. Never backfill."
            if stage
            else "Review matched outcomes and evidence before proposing changes.",
            missing=[stage] if stage else [],
        ),
    )


def private_daily(path: Path, sha256: str, study: Study, pins: tuple[str, ...], **verified):
    """Read outside Git and return private records in memory only."""
    try:
        raw = _read(path)
    except (OSError, ValueError):
        raw = b""
    return run(raw, sha256, study, pins, datetime.now(timezone.utc), synthetic=False, **verified)
