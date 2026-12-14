"""Attribute observable contract failures only. Independent adjudication supplies quality labels."""

from typing import Literal
from .audit import Receipt, walk, digest
from .contracts import NEEDS, Record, Id, Hash

Category = Literal[
    "SOURCE_DATA_ERROR",
    "CONNECTOR_FAILURE",
    "SCHEMA_FAILURE",
    "PERSISTENCE_FAILURE",
    "DEPENDENCY_FAILURE",
    "CALCULATION_ERROR",
    "REASONING_ERROR",
    "POLICY_VIOLATION",
    "REVIEW_FAILURE",
    "EVALUATION_ERROR",
    "SCHEDULER_FAILURE",
    "MARKET_UNCERTAINTY",
    "INSUFFICIENT_EVIDENCE",
]


class Incident(Record):
    incident_id: Hash
    workflow_run_id: Id
    root_agent_id: Id | None
    root_artifact_id: Id
    failed_check_id: Id
    failure_category: Category
    expected: str
    observed: str
    evidence_refs: list[Hash]
    affected_artifacts: list[Id]
    affected_agent_runs: list[Id]
    contributing_causes: list[str]
    alternative_explanations: list[str]
    attribution_confidence: Literal["confirmed", "suspected"]
    remediation_owner: str
    proposed_fix: str
    regression_test_id: str
    resolution_status: Literal["open", "resolved", "unresolved"]


def incidents(report):
    graph = report["graph"]
    by = {x["artifact_id"]: Receipt.model_validate(x) for x in report["receipts"].values()}
    results = {}
    for key, r in by.items():
        affected = [key, *[n for n in walk(graph, key, True) if n in by and n != key]]
        failed = [x for x in r.checks if x.status in ("BLOCKED", "FAIL")]
        for x in failed:
            if x.check_id == "dependencies" or (
                x.check_id == "execution" and x.status == "BLOCKED"
            ):
                continue
            uncertain = (
                x.status == "BLOCKED"
                or r.actual_sha256 != r.sha256
                or x.category in ("SOURCE_DATA_ERROR", "SCHEDULER_FAILURE")
            )
            ident = digest(
                f"{r.workflow_run_id}/{r.agent_run_id}/{r.sha256}/{r.actual_sha256}/{x.check_id}".encode()
            )
            results[ident] = Incident(
                incident_id=ident,
                workflow_run_id=r.workflow_run_id,
                root_agent_id=None if uncertain else r.agent_id,
                root_artifact_id=key,
                failed_check_id=x.check_id,
                failure_category=x.category,
                expected=x.expected,
                observed=x.observed,
                evidence_refs=list(
                    dict.fromkeys(
                        filter(None, [r.sha256, r.actual_sha256, r.digest(), *r.evidence_pins])
                    )
                ),
                affected_artifacts=affected,
                affected_agent_runs=[by[n].agent_run_id for n in affected],
                contributing_causes=[
                    p for p in sorted(graph[key]) if p in by and by[p].status != "PASS"
                ]
                if x.check_id == "reject_invalid"
                else [],
                alternative_explanations=["missing delivery, incorrect anchor or source"]
                if uncertain
                else ["producer transformation or contract mismatch"],
                attribution_confidence="suspected" if uncertain else "confirmed",
                remediation_owner="evidence review" if uncertain else r.agent_id,
                proposed_fix="verify independent source and delivery before attribution"
                if uncertain
                else (
                    "reject invalid parent before use"
                    if x.check_id == "reject_invalid"
                    else f"correct {x.check_id} and replay with pinned inputs"
                ),
                regression_test_id=f"{r.agent_id}.{x.check_id}",
                resolution_status="unresolved" if uncertain else "open",
            ).model_dump(mode="json")
    return list(results.values())


class ReviewLabels(Record):
    # Counts from an independent adjudicator. No labels means no estimate.
    defects: frozenset[str]
    recurrent: frozenset[str]
    retested: frozenset[str]


def rate(values):
    known = [v for v in values if v is not None]
    return dict(
        numerator=sum(known),
        denominator=len(known),
        missing=len(values) - len(known),
        rate=sum(known) / len(known) if known else None,
    )


def scorecard(reports, labels: dict[str, ReviewLabels] | None = None):
    rows = {k: [] for k in NEEDS}
    seen = set()
    for report in reports:
        findings = incidents(report)
        for k, raw in report["receipts"].items():
            r = Receipt.model_validate(raw)
            if r.agent_run_id in seen:
                raise ValueError("duplicate run")
            seen.add(r.agent_run_id)
            guessed = {i["failed_check_id"] for i in findings if i["root_agent_id"] == k}
            rows[k].append((r, (labels or {}).get(r.agent_run_id), guessed))
    cards = {}
    for k, items in rows.items():
        runs = [r for r, _, _ in items]
        dates = [r.trading_date.isoformat() for r in runs]
        card = dict(
            n=len(items),
            missing_by_severity={
                level: sum(
                    list(items.values()).count(level)
                    for r in runs
                    for items in (r.gaps, *r.case_gaps.values())
                )
                for level in ("critical", "material", "optional")
            },
            start=min(dates, default=None),
            end=max(dates, default=None),
            execution=rate([None if r.execution is None else r.execution == "PASS" for r in runs]),
            validation=rate([r.status == "PASS" for r in runs]),
            latency_seconds=[r.latency_seconds for r in runs],
            latency_missing=sum(r.latency_seconds is None for r in runs),
            resource_missing=sum(
                not r.resources or any(v is None for v in r.resources.values()) for r in runs
            ),
            reported_resources=[r.resources for r in runs],
        )
        for name, keys in {
            "data_completeness": {"coverage"},
            "evidence_coverage": {"evidence", "source_available", "source_digest", "source_match"},
            "calculation_correctness": {"CALCULATION_ERROR"},
            "dependency_rejection": {"reject_invalid"},
        }.items():
            card[name] = rate(
                [
                    v
                    for r in runs
                    for v in (
                        [
                            x.status == "PASS"
                            for x in r.checks
                            if x.check_id in keys or x.category in keys
                        ]
                        or [None]
                    )
                ]
            )
        reviewed = [(l, g) for _, l, g in items if l is not None]
        card["unreviewed"] = len(items) - len(reviewed)
        card["false_positive"] = rate([bool(g) for l, g in reviewed if not l.defects])
        card["false_negative"] = rate([not g for l, g in reviewed if l.defects])
        card["rca_precision"] = rate([x in l.defects for l, g in reviewed for x in g])
        card["rca_recall"] = rate([x in g for l, g in reviewed for x in l.defects])
        card["recurrence"] = rate([x in l.recurrent for l, _ in reviewed for x in l.retested])
        cards[k] = card
    return cards
