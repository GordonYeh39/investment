"""Detached research and independent review. Neither changes the frozen allocation."""

from typing import Literal
from pydantic import Field, AwareDatetime, model_validator
from inv.performance.contracts import Record
from .contracts import Id, Text, Hash, Ref, Envelope, Status

Severity = Literal["critical", "material", "optional"]
Pins = tuple[Hash, ...]


class Observation(Record):
    observation_id: Id
    fact: Text
    primary: Pins = Field(min_length=1)


class Opportunity(Record):
    case_id: Id
    mandate: Literal["strategic", "finite"]
    question: Text
    observations: tuple[Id, ...] = Field(min_length=1)
    alternatives: dict[Literal["A", "B", "C", "D"], Text | None]
    scenarios: dict[Literal["favorable", "base", "adverse"], Text]
    counterargument: Text
    uncertainty: Text
    follow_up: Text

    @model_validator(mode="after")
    def roles(self):
        if (
            set(self.alternatives) != set("ABCD")
            or not all(self.alternatives[k] for k in "BCD")
            or len(self.scenarios) != 3
        ):
            raise ValueError("require explicit A (nullable), B/C/D and three scenarios")
        return self


class Research(Record):
    schema_version: Literal["research-4.2"]
    inputs: tuple[Ref, ...]
    cutoff: AwareDatetime
    observations: tuple[Observation, ...]
    opportunities: tuple[Opportunity, ...]


class Finding(Record):
    case_id: Id
    finding: Text
    evidence: Pins = Field(min_length=1)
    verdict: Status


class Semantic(Record):
    schema_version: Literal["semantic-4.2"]
    reviewer: Id
    reviewed_at: AwareDatetime
    research_digest: Hash
    findings: tuple[Finding, ...] = Field(min_length=1)


class DailyResult(Record):
    operational_findings: tuple[Text, ...]
    research_digest: Hash | None
    semantic_digest: Hash | None


class DailyReview(Envelope):
    schema_version: Literal["4.2"]
    agent_id: Literal["A6"]
    result: DailyResult


def companion(a, w, sources, check, decision):
    """Only attest binding and availability. Semantic verdicts belong to the reviewer."""
    from .audit import digest, unique
    import json

    def read(cls, pin):
        data = sources.get(pin)
        check("companion_available", data is not None, "INSUFFICIENT_EVIDENCE", "BLOCKED")
        if data is None:
            return None
        check("companion_digest", digest(data) == pin, "PERSISTENCE_FAILURE")
        if digest(data) != pin:
            return None
        json.loads(data, object_pairs_hook=unique)
        return cls.model_validate_json(data, strict=True)

    result = a.result
    check(
        "research_registration",
        result.research_digest == w.research_pin and result.semantic_digest == w.semantic_pin,
        "DEPENDENCY_FAILURE",
    )
    if not w.research_pin:
        check("semantic_parent", w.semantic_pin is None and not w.case_gaps, "DEPENDENCY_FAILURE")
        return {}
    research = read(Research, w.research_pin)
    if not research:
        return {}
    check(
        "research_inputs",
        len(research.inputs) == 5 and set(research.inputs) == set(a.input_artifacts),
        "DEPENDENCY_FAILURE",
    )
    check(
        "research_cutoff",
        research.cutoff == w.decision_cutoff and research.cutoff <= a.data_cutoff_utc,
    )
    obs = {x.observation_id: x for x in research.observations}
    cases = {x.case_id: x for x in research.opportunities}
    check(
        "research_identity",
        w.case_gaps.keys() <= cases.keys()
        and len(obs) == len(research.observations)
        and len(cases) == len(research.opportunities),
    )

    def supported(pin, at):
        return (
            pin in sources
            and digest(sources[pin]) == pin
            and any(
                t.sha256 == pin and t.observed <= t.available <= at and t.kind != "outcome"
                for t in w.sources
            )
        )

    for item in obs.values():
        check(
            "primary_evidence",
            all(supported(p, research.cutoff) for p in item.primary),
            "INSUFFICIENT_EVIDENCE",
            "BLOCKED",
        )
    for item in cases.values():
        check("observation_link", set(item.observations) <= obs.keys(), "DEPENDENCY_FAILURE")
    if not w.semantic_pin:
        return {}
    review = read(Semantic, w.semantic_pin)
    if not review:
        return {}
    check(
        "semantic_binding",
        review.research_digest == w.research_pin
        and review.reviewer == w.independent_reviewer
        and review.reviewer not in {r.agent_run_id for r in w.expected}
        and decision is not None
        and decision.completed_at_utc <= review.reviewed_at <= a.data_cutoff_utc,
    )
    check(
        "semantic_scope",
        len({x.case_id for x in review.findings}) == len(review.findings)
        and all(
            x.case_id in cases and all(supported(p, review.reviewed_at) for p in x.evidence)
            for x in review.findings
        ),
        "INSUFFICIENT_EVIDENCE",
        "BLOCKED",
    )
    verdicts = {x.case_id: x.verdict for x in review.findings}
    for key in cases:
        if any(severity != "optional" for severity in w.case_gaps.get(key, {}).values()):
            verdicts[key] = "BLOCKED"
    return {**dict.fromkeys(cases, "NOT_APPLICABLE"), **verdicts}
