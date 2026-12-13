"""Unfunded XLK relative-return question. No inference, orders or portfolio access."""

from datetime import datetime
from math import isclose, isfinite, prod
from typing import Literal
from re import fullmatch

from pydantic import Field

from inv.daily.api_provider import TASKS, DEEP
from inv.daily.archive import publish
from inv.daily.intelligence import freeze, project
from inv.daily.lifecycle import Forecast
from inv.daily.observed import factors
from inv.daily.packet import prepare
from inv.daily.research_output import Finding
from inv.ingest.point import digest, load, now
from inv.performance.contracts import Record
from inv.prospective import CAL

POLICY = "xlk-relative-01"
QUESTION = "Will XLK beat the S&P 500 total return index over five close-to-close sessions?"


class Answer(Record):
    judgment: Literal["outperform", "underperform", "tie", "abstain"]
    interpretation: Finding
    contrary: Finding
    uncertainty: str = Field(min_length=1)
    invalidation: str = Field(min_length=1)


def seal(root, path, pin, *, interim=False):
    """Separate weekend preparation from eligible pre-open originals."""
    packet = prepare(path, pin, POLICY, replay=interim)["packet"]
    index, context = project(path, pin)
    day = packet["session"]
    if packet["market_close_session"] != str(CAL.previous_session(day).date()):
        raise ValueError("stale reference session")
    quotes = {e[1]: e[6][2] for e in context["evidence"] if e[2] == "close"}
    spreads = {k: quotes["XLK"][k] - quotes["^SP500TR"][k] for k in ("1", "5", "21")}
    if not all(map(isfinite, spreads.values())):
        raise ValueError("invalid spread")
    forecast = Forecast(
        target="direction",
        claim=QUESTION,
        start=day,
        end=CAL.session_offset(day, 5).date(),
        direction=int(spreads["21"] > 0) - int(spreads["21"] < 0),
    )
    idx = freeze(root, index, context)
    at = now()
    if not interim and at >= CAL.session_open(day):
        raise ValueError("late freeze")
    case = dict(
        day=day,
        policy=POLICY,
        experiment="DAILY-INTEL-01",
        opportunities=[POLICY + "-" + day],
        kind="relative-question",
        cutoff=packet["cutoff"],
        packet_digest=pin,
        index_digest=idx,
        context_digest=digest(context),
        frozen=at.isoformat(),
        mode="preparation" if interim else "preopen-local",
        benchmark="^SP500TR",
        asset="XLK",
        spreads=spreads,
        baseline=forecast.model_dump(mode="json"),
        invalidation="Realized spread sign differs from expected sign",
        limitations=context["coverage_limits"] + context["gaps"],
        model_status="not called",
    )
    return publish(root, case)


def attach(root, case, context, answer, runtime):
    """Optional local record only. Runtime provenance still requires independent review."""
    at = now()
    if (
        (runtime["model"], runtime["effort"]) != (TASKS[DEEP].model, TASKS[DEEP].effort)
        or case["mode"] != "preopen-local"
        or digest(context) != case["context_digest"]
        or context["packet_digest"] != case["packet_digest"]
        or not datetime.fromisoformat(case["frozen"])
        <= datetime.fromisoformat(runtime["requested_at"])
        <= datetime.fromisoformat(runtime["responded_at"])
        <= at
        < CAL.session_open(case["day"])
    ):
        raise ValueError("untimely or mismatched review")
    result = Answer.model_validate(answer, strict=True)
    times = {e[0]: e[3] for e in context["evidence"]}
    for item in (result.interpretation, result.contrary):
        if not item.statement.strip() or any(
            times.get(c.ref) != c.first_observed for c in item.citations
        ):
            raise ValueError("unmatched citation")
    if not all(
        fullmatch("[a-f0-9]{64}", runtime.get(k, "")) for k in ("request_digest", "response_digest")
    ):
        raise ValueError("missing runtime evidence")
    return publish(
        root,
        dict(
            day=case["day"],
            kind="relative-answer",
            policy=POLICY,
            experiment=case["experiment"],
            opportunities=case["opportunities"],
            cutoff=case["cutoff"],
            question=digest(case),
            answer=answer,
            runtime={
                k: runtime[k]
                for k in (
                    "model",
                    "effort",
                    "request_digest",
                    "response_digest",
                    "requested_at",
                    "responded_at",
                )
            },
            recorded=at.isoformat(),
            verification="unverified local record",
        ),
    )


def assess(case, outcomes, answer=None):
    """Outcomes maps ISO session to (path, independent digest), including starting close."""
    f = Forecast.model_validate(case["baseline"])
    if (
        case["policy"] != POLICY
        or str(f.start) != case["day"]
        or f.end != CAL.session_offset(f.start, 5).date()
        or case["asset"] != "XLK"
        or case["benchmark"] != "^SP500TR"
        or f.benchmark != "sp500_tr"
    ):
        raise ValueError("wrong policy or horizon")
    if answer is not None and (
        answer["question"] != digest(case) or case["mode"] != "preopen-local"
    ):
        raise ValueError("unrelated answer")
    result = dict(
        question=digest(case),
        mode=case["mode"],
        state="pending",
        answer=digest(answer) if answer is not None else None,
        pins={},
    )
    if now() < CAL.session_close(f.end):
        return result
    previous = None
    returns = []
    for day in CAL.sessions_in_range(f.start, f.end):
        key = str(day.date())
        if key not in outcomes:
            return dict(result, state="missing", gap=key)
        path, pin = outcomes[key]
        packet = load(path, pin)
        if packet["session"] != key or datetime.fromisoformat(packet["cutoff"]) >= CAL.session_open(
            CAL.next_session(day)
        ):
            raise ValueError("wrong session or late outcome")
        row = factors(path, pin, ["XLK"])
        if any(
            not isfinite(row.attrs["closes"][k]) or row.attrs["closes"][k] <= 0
            for k in ("XLK", "^SP500TR")
        ):
            raise ValueError("invalid marks")
        if previous is not None:
            if any(
                not isclose(previous[s], row.attrs["previous"][s], rel_tol=1e-6)
                for s in ("XLK", "^SP500TR")
            ):
                raise ValueError("discontinuous marks")
            returns.append(row.iloc[0])
        previous = row.attrs["closes"]
        result["pins"][key] = pin
    x, m = (prod(v[s] for v in returns) - 1 for s in ("XLK", "sp500_tr"))
    if not isfinite(x - m):
        raise ValueError("invalid return")
    sign = int(x > m) - int(x < m)
    result.update(state="matured", xlk=x, market=m, spread=x - m, baseline_hit=sign == f.direction)
    if answer is not None:
        label = Answer.model_validate(answer["answer"]).judgment
        result["unverified_local_hit"] = (
            None
            if label == "abstain"
            else sign == {"outperform": 1, "underperform": -1, "tie": 0}[label]
        )
    return result


def record_result(root, case, outcomes, answer=None):
    result = assess(case, outcomes, answer)
    if result["state"] == "pending":
        return result
    return publish(
        root,
        dict(
            day=case["baseline"]["end"],
            kind="relative-evaluation",
            policy=POLICY,
            experiment=case["experiment"],
            opportunities=case["opportunities"],
            evaluated=now().isoformat(),
            **result,
        ),
    )
