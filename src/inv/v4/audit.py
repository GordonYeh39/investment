"""One frozen decision cohort. Trust anchors come from the caller, never the producers."""

import json
from collections import Counter
from datetime import date, timedelta, datetime, timezone
from hashlib import sha256
from typing import Literal
from pydantic import AwareDatetime, Field, ValidationError
from inv.performance.contracts import Record
from .contracts import ADAPTER, NEEDS, Agent, Artifact, Evidence, Hash, Id, Ref, Status
from .finance import CAL, financial
from .research import DailyReview, Severity, companion


class Window(Record):
    workflow_run_id: Id
    trading_date: date
    policy_commit: Id
    as_of: AwareDatetime
    max_delay_seconds: int = Field(ge=0)
    expected: tuple[Ref, ...]
    sources: tuple[Evidence, ...]
    scheduled: dict[Id, AwareDatetime]
    gaps: dict[Id, dict[str, Severity]] = Field(default_factory=dict)
    case_gaps: dict[Id, dict[Id, Severity]] = Field(default_factory=dict)
    research_pin: Hash | None = None
    semantic_pin: Hash | None = None
    independent_reviewer: Id | None = None
    decision_cutoff: AwareDatetime | None = None
    # Only the independent custodian can attest platform dispatches.
    dispatch_starts: dict[Id, AwareDatetime] = Field(default_factory=dict)
    max_early_seconds: int = Field(default=0, ge=0, le=300, strict=True)

    def digest(self) -> str:
        if self.dispatch_starts or self.max_early_seconds:
            return super().digest()
        # Preserve the original receipt binding for legacy windows.
        data = self.model_dump_json(exclude={"dispatch_starts", "max_early_seconds"})
        return digest(data.encode())


class Check(Record):
    check_id: Id
    category: Id
    status: Status
    expected: str
    observed: str


class Receipt(Record):
    version: Literal["4.1"] = "4.1"
    workflow_run_id: Id
    trading_date: date
    agent_id: Agent
    agent_run_id: Id
    artifact_id: Id
    sha256: Hash
    actual_sha256: Hash | None
    evidence_pins: tuple[Hash, ...]
    window_digest: Hash
    evaluated_as_of: AwareDatetime
    verified_at: AwareDatetime
    status: Status
    execution: Status | None
    checks: tuple[Check, ...]
    latency_seconds: float | None
    resources: dict[Id, float | None]
    gaps: dict[str, Severity] = Field(default_factory=dict)
    case_gaps: dict[Id, dict[Id, Severity]] = Field(default_factory=dict)
    semantic_verdicts: dict[Id, Status] = Field(default_factory=dict)
    research_quality: Status = "NOT_APPLICABLE"
    economic_value: Literal["NOT_APPLICABLE"] = "NOT_APPLICABLE"


def walk(graph: dict[str, set[str]], start: str, downstream=False):
    if downstream:
        graph = {
            k: {s for s, v in graph.items() if k in v}
            for k in graph.keys() | set().union(*graph.values())
        }
    seen = set()
    todo = list(graph.get(start, ()))
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n)
            todo.extend(graph.get(n, ()))
    return sorted(seen)


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def parse(raw: bytes) -> Artifact | DailyReview:
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if isinstance(obj, dict) and obj.get("schema_version") == "4.2":
        return DailyReview.model_validate_json(raw, strict=True)
    return ADAPTER.validate_json(raw, strict=True)


def digest(raw):
    return sha256(raw).hexdigest()


def _timing(a, w, check, run):
    anchor = w.scheduled[run]
    check("schedule_anchor", anchor == a.scheduled_at_utc, "SCHEDULER_FAILURE")
    start = a.started_at_utc
    attested = w.dispatch_starts.get(run)
    if attested is not None:
        check("dispatch_start", start == attested, "SCHEDULER_FAILURE")
    early = attested == start and anchor - timedelta(seconds=w.max_early_seconds) <= start
    times = (a.scheduled_at_utc, a.started_at_utc, a.completed_at_utc, a.data_cutoff_utc)
    check("utc", all(t.utcoffset() == timedelta(0) for t in times))
    check(
        "timestamp",
        (start >= anchor or early)
        and start <= a.completed_at_utc <= w.as_of
        and a.data_cutoff_utc <= a.completed_at_utc,
    )
    check(
        "delay",
        (start >= anchor or early) and start - anchor <= timedelta(seconds=w.max_delay_seconds),
        "SCHEDULER_FAILURE",
    )
    day = str(w.trading_date)
    valid = CAL.is_session(day) and a.trading_date == w.trading_date
    check("session", valid)
    if valid and a.agent_id != "A6":
        check("session_window", all(t.astimezone(CAL.tz).date() == w.trading_date for t in times))
        check("freeze", a.completed_at_utc < CAL.session_close(day))
    if valid and a.agent_id == "A1":
        check("premarket_cutoff", a.data_cutoff_utc < CAL.session_open(day) - timedelta(minutes=30))


def _sources(a, w, sources, check):
    kind = {"A1": "market", "A2": "snapshot", "A6": "outcome"}.get(a.agent_id, "support")
    required = [t for t in a.evidence if t.kind == kind]
    if isinstance(a, DailyReview):
        kind = None
    check(
        "evidence",
        (not a.evidence or all(t.kind in ("support", "history") for t in a.evidence))
        if kind is None
        else bool(required) and (kind == "support" or len(required) == 1),
        "INSUFFICIENT_EVIDENCE",
        "BLOCKED",
    )

    for t in a.evidence:
        raw = sources.get(t.sha256)
        trusted = t in w.sources and raw is not None
        check("source_available", trusted, "INSUFFICIENT_EVIDENCE", "BLOCKED")
        check("point_in_time", t.observed <= t.available <= a.data_cutoff_utc)
        if not trusted:
            continue
        check("source_digest", digest(raw) == t.sha256, "SOURCE_DATA_ERROR")
        if t.kind == kind and kind in ("market", "snapshot", "outcome"):
            value = {"market": "quote", "outcome": "outcome"}.get(kind)
            obj = getattr(a.result, value) if value else a.result
            try:
                matches = (
                    type(obj).model_validate_json(raw, strict=True) == obj
                    and json.loads(raw, object_pairs_hook=unique) is not None
                )
            except (ValueError, RecursionError):
                matches = False
            check("source_match", matches, "SOURCE_DATA_ERROR")
            if kind != "outcome":
                target = CAL.previous_session(str(w.trading_date)).date()
                d = t.observed.astimezone(CAL.tz).date()
                check(
                    "freshness",
                    (d == target and t.observed >= CAL.session_close(str(target)))
                    if kind == "market"
                    else d in (target, w.trading_date),
                    "SOURCE_DATA_ERROR",
                )


def validate(w: Window, blobs: list[tuple[str, bytes]], sources: dict[str, bytes]):
    """Return detached receipts and actual edges. Expected references are a trusted run manifest."""
    by = {ref.producer: ref for ref in w.expected}
    if (
        set(w.scheduled) != {x.agent_run_id for x in w.expected}
        or not w.dispatch_starts.keys() <= w.scheduled.keys()
        or any(t.utcoffset() != timedelta(0) or t > w.as_of for t in w.dispatch_starts.values())
        or not w.gaps.keys() <= w.scheduled.keys()
        or any(t.utcoffset() != timedelta(0) for t in w.scheduled.values())
        or set(by) != set(NEEDS)
        or len(w.expected) != 6
        or any(
            len({getattr(x, k) for x in w.expected}) != 6 for k in ("artifact_id", "agent_run_id")
        )
        or any(x.workflow_run_id != w.workflow_run_id for x in w.expected)
    ):
        raise ValueError("ambiguous trusted run manifest")
    if w.case_gaps and not w.research_pin:
        raise ValueError("case gaps require research")
    if (w.case_gaps or w.research_pin or w.semantic_pin) and by["A6"].schema_version != "4.2":
        raise ValueError("companions require a daily review registration")
    if w.as_of > datetime.now(timezone.utc):
        raise ValueError("future validation clock")
    verified_at = datetime.now(timezone.utc)
    counts = Counter(k for k, _ in blobs)
    data = dict(blobs)
    unknown = sorted(data.keys() - {x.artifact_id for x in w.expected})
    parsed = {}
    for r in w.expected:
        if r.artifact_id in data:
            try:
                parsed[r.producer] = parse(data[r.artifact_id])
            except (ValueError, RecursionError):
                pass
    graph = {
        r.artifact_id: {p.artifact_id for p in parsed[k].input_artifacts} if k in parsed else set()
        for k, r in by.items()
    }
    receipts = {}
    for k, needs in NEEDS.items():
        ref = by[k]
        key = ref.artifact_id
        a = parsed.get(k)
        actual = digest(data[key]) if key in data else None
        checks = []
        gaps = dict(w.gaps.get(ref.agent_run_id, {}))
        verdicts = {}

        def check(
            name,
            ok,
            category="POLICY_VIOLATION",
            failure="FAIL",
            expected="true",
            observed="false",
            *,
            sink=checks,
        ):
            sink.append(
                Check(
                    check_id=name,
                    category=category,
                    status="PASS" if ok else failure,
                    expected=expected,
                    observed=expected if ok else observed,
                )
            )

        check("present", actual is not None, "INSUFFICIENT_EVIDENCE", "BLOCKED")
        if actual is not None:
            check("duplicate", counts[key] == 1, "SCHEDULER_FAILURE")
            check("sha256", actual == ref.sha256, "PERSISTENCE_FAILURE", "FAIL", ref.sha256, actual)
            check("schema", a is not None, "SCHEMA_FAILURE")
        if a:
            check(
                "identity",
                (a.agent_id, a.workflow_run_id, a.artifact_id, a.agent_run_id, a.policy_commit)
                == (k, w.workflow_run_id, key, ref.agent_run_id, w.policy_commit),
            )
            check("version", a.schema_version == ref.schema_version, "SCHEMA_FAILURE")
            for item in a.missing_data:
                gaps.setdefault(item, "critical")
            check(
                "coverage",
                not gaps and not (k == "A6" and any(w.case_gaps.values())),
                "INSUFFICIENT_EVIDENCE",
                "BLOCKED" if "critical" in gaps.values() else "NOT_APPLICABLE",
            )
            check("cycle", key not in walk(graph, key), "DEPENDENCY_FAILURE")
            _timing(a, w, check, ref.agent_run_id)
            invalid = [p for p in needs if receipts[p].status != "PASS"]
            refused = a.execution_status == "BLOCKED" and a.result is None
            check(
                "input_refs",
                set(a.input_artifacts) == {by[p] for p in needs}
                and len(a.input_artifacts) == len(needs),
                "DEPENDENCY_FAILURE",
            )
            daily = isinstance(a, DailyReview) and k == "A6"
            if needs and not daily:
                check("dependencies", not invalid, "DEPENDENCY_FAILURE", "BLOCKED")
                if invalid:
                    check(
                        "reject_invalid",
                        refused,
                        "REVIEW_FAILURE",
                        "FAIL",
                        "BLOCKED without result",
                        "accepted or unhandled",
                    )
                elif refused:
                    check(
                        "refusal_reason", bool(a.missing_data), "INSUFFICIENT_EVIDENCE", "BLOCKED"
                    )
            check(
                "execution",
                a.execution_status == "PASS",
                "INSUFFICIENT_EVIDENCE",
                "BLOCKED" if refused else "FAIL",
            )
            check(
                "result", (a.result is not None) == (a.execution_status == "PASS"), "SCHEMA_FAILURE"
            )
            if (
                (not invalid or daily)
                and a.result is not None
                and a.agent_id == k
                and actual == ref.sha256
            ):
                for p in needs:
                    if p in invalid:
                        continue
                    check(
                        "dependency_time",
                        parsed[p].completed_at_utc <= a.started_at_utc
                        and parsed[p].data_cutoff_utc <= a.data_cutoff_utc,
                        "DEPENDENCY_FAILURE",
                    )
                if CAL.is_session(str(w.trading_date)):
                    try:
                        _sources(a, w, sources, check)
                        if daily:
                            if w.research_pin:
                                check(
                                    "original_cutoff",
                                    "A5" not in invalid
                                    and w.decision_cutoff == parsed["A5"].data_cutoff_utc,
                                    "DEPENDENCY_FAILURE",
                                    "BLOCKED",
                                )
                            if w.semantic_pin and "A5" not in invalid:
                                check(
                                    "review_after_decision",
                                    a.started_at_utc >= parsed["A5"].completed_at_utc,
                                )
                            verdicts = companion(a, w, sources, check, parsed.get("A5"))

                        def calc(name, ok, *, record=check):
                            record(
                                name,
                                ok,
                                "EVALUATION_ERROR"
                                if name
                                in ("benchmark", "maturity", "aligned_path", "independent_close")
                                else "POLICY_VIOLATION"
                                if name
                                in (
                                    "choice",
                                    "horizon",
                                    "funding",
                                    "no_action",
                                    "actions",
                                    "separate_books",
                                    "currency",
                                    "unique_positions",
                                )
                                else "CALCULATION_ERROR",
                            )

                        if k == "A6" and not daily:
                            check(
                                "frozen_decision",
                                a.result.outcome.decision_digest == by["A5"].sha256,
                                "EVALUATION_ERROR",
                            )
                        if not daily:
                            financial(a, parsed, calc)
                    except (
                        ValueError,
                        OverflowError,
                        ZeroDivisionError,
                        StopIteration,
                        ValidationError,
                        RecursionError,
                    ):
                        check("domain", False, "EVALUATION_ERROR")
        status = next(
            (s for s in ("FAIL", "BLOCKED") if any(x.status == s for x in checks)), "PASS"
        )
        receipts[k] = Receipt(
            workflow_run_id=w.workflow_run_id,
            trading_date=w.trading_date,
            agent_id=k,
            agent_run_id=ref.agent_run_id,
            artifact_id=key,
            sha256=ref.sha256,
            actual_sha256=actual,
            verified_at=verified_at,
            window_digest=w.digest(),
            evaluated_as_of=w.as_of,
            gaps=gaps,
            case_gaps=w.case_gaps if k == "A6" else {},
            semantic_verdicts=verdicts if status == "PASS" else {},
            research_quality=next(
                (s for s in ("FAIL", "BLOCKED", "PASS") if s in verdicts.values()), "NOT_APPLICABLE"
            )
            if status == "PASS"
            else "BLOCKED",
            evidence_pins=tuple(t.sha256 for t in a.evidence)
            + (tuple(p for p in (w.research_pin, w.semantic_pin) if p) if k == "A6" else ())
            if a
            else (),
            status=status,
            execution=a.execution_status if a else None,
            checks=tuple(checks),
            latency_seconds=(a.completed_at_utc - a.started_at_utc).total_seconds() if a else None,
            resources=a.resources if a else {},
        )
    state = (
        "FAIL"
        if unknown
        else next(
            (s for s in ("FAIL", "BLOCKED") if any(x.status == s for x in receipts.values())),
            "PASS",
        )
    )
    return dict(
        status=state,
        unexpected=[{"artifact_id": i, "check_id": "unexpected"} for i in unknown],
        graph={k: sorted(v) for k, v in graph.items()},
        receipts={k: r.model_dump(mode="json") for k, r in receipts.items()},
    )


def evaluate_case(w: Window, blobs: list[tuple[str, bytes]], sources: dict[str, bytes]):
    """Revalidate the frozen cohort, then score a single non-additive local comparison."""
    from .finance import eligible, metrics

    report = validate(w, blobs, sources)
    reviews = report["receipts"]

    def unavailable(reason, status="BLOCKED"):
        return dict(status=status, reason=reason, metrics=None)

    if reviews["A5"]["status"] != "PASS" or report["unexpected"]:
        return unavailable("unverified_decision")
    data = dict(blobs)
    d = parse(data[reviews["A5"]["artifact_id"]]).result
    a6 = reviews["A6"]
    if (
        a6["status"] == "FAIL"
        and next(x for x in w.expected if x.producer == "A6").schema_version == "4.1"
    ):
        return unavailable("invalid_evaluation", "FAIL")
    review = parse(data[a6["artifact_id"]]) if a6["status"] == "PASS" else None
    e = review.result if review and not isinstance(review, DailyReview) else None
    state = eligible(d, e, w.as_of)
    if state != "matured":
        return unavailable(state, "NOT_APPLICABLE" if state == "abstained" else "BLOCKED")
    return dict(
        status="PASS",
        basis=e.outcome.basis,
        metrics=metrics(d, e),
        additive=False,
        economic_value="NOT_APPLICABLE",
    )


def verify_receipt(raw: bytes, trusted_pin: str, ref: Ref, window: Window):
    """Read detached validator bytes with a separately delivered trusted receipt pin."""
    if digest(raw) != trusted_pin:
        raise ValueError("unverified receipt")
    json.loads(raw, object_pairs_hook=unique)
    receipt = Receipt.model_validate_json(raw, strict=True)
    if (
        receipt.window_digest != window.digest()
        or ref not in window.expected
        or (
            receipt.agent_id,
            receipt.agent_run_id,
            receipt.artifact_id,
            receipt.workflow_run_id,
            receipt.sha256,
        )
        != (ref.producer, ref.agent_run_id, ref.artifact_id, ref.workflow_run_id, ref.sha256)
    ):
        raise ValueError("wrong receipt")
    return receipt.model_dump(mode="json")
