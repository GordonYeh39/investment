"""Only synthetic data. No private runtime access or real forward receipts."""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from pathlib import Path

import pytest

from inv.daily.__main__ import publish
from inv.daily.demo import example_inputs, load
from inv.daily.models import Export, Ledger, Study
from inv.daily.pipeline import ARTIFACTS, run, validate_export
from inv.performance.contracts import Attestation, DecisionReceipt


def edit(obj, **updates):
    return type(obj).model_validate({**obj.model_dump(), **updates})


def test_end_to_end(tmp_path):
    records = run(*load(), synthetic=True)
    plan, ledger, performance, registry, feedback = records
    assert plan.status == feedback.status == "HOLD"
    assert all(d.action == "HOLD" and d.size_usd == 0 for d in plan.decisions)
    assert len(feedback.prior_outcomes) == len(ledger.portfolios) == 4
    assert {p.book.nav.values[0] for p in ledger.portfolios} == {1000}
    assert all(p.book.scope == "historical" and len(p.fills) == 1 for p in ledger.portfolios)
    assert len(registry.entries) == 6
    a, b, c = performance.results
    assert len(a.report.comparisons) == 8
    assert a.report.candidate.twr > 0
    assert a.report.checks.excess == "FAIL" and "excess=FAIL" in feedback.outcomes[0]
    assert "unattributed" in feedback.outcomes[0]
    assert a.verdict == b.verdict == "UNDERPERFORM"
    assert c.verdict == "INSUFFICIENT"
    assert not any(x.report.criteria_met for x in performance.results)
    folder = publish(tmp_path, records)
    assert len(list(folder.glob("*.json"))) == 5
    baseline = {p.name: p.read_bytes() for p in folder.iterdir()}
    assert publish(tmp_path, run(*load(), synthetic=True)) == folder
    for schema in ARTIFACTS:
        raw = baseline[schema.__name__ + ".json"]
        assert schema.model_validate_json(raw).run_id == folder.name
    assert baseline == {p.name: p.read_bytes() for p in folder.iterdir()}
    (folder / "summary.md").write_text("corruption")
    with pytest.raises(ValueError, match="immutable"):
        publish(tmp_path, records)


def test_wire_contracts():
    for schema in (Export, Study, *ARTIFACTS):
        path = Path("research/daily") / (schema.__name__ + ".schema.json")
        assert json.loads(path.read_bytes()) == schema.model_json_schema()
    raw, pin, study, _, _ = load()
    sample, plans = example_inputs()
    assert validate_export(raw, pin) == sample and study.plans == plans


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "late",
        "revised",
        "unknown",
        "wrong-origin",
        "plan",
        "fill",
        "asset",
        "calendar",
        "receipt",
        "future",
        "role",
        "cash",
    ],
)
def test_fail_closed(fault):
    raw, pin, study, pins, now = load()
    payload = json.loads(raw)
    p = study.papers[0]
    if fault == "missing":
        raw = b""
    elif fault == "late":
        now += timedelta(days=1)
    elif fault == "plan":
        pins = ("0" * 64,) * 3
    elif fault == "receipt":
        study = edit(study, plans=[edit(t, scope="forward") for t in study.plans])
        pins = tuple(t.digest() for t in study.plans)
    elif fault == "asset":
        bad = edit(p, fills=[edit(p.fills[0], asset="other")])
        study = edit(study, papers=[bad, *study.papers[1:]])
    elif fault == "fill":
        bad = edit(p, fills=[edit(p.fills[0], decision_digest="forged")])
        study = edit(study, papers=[bad, *study.papers[1:]])
    else:
        if fault == "revised":
            payload["ibkr"]["nav"]["values"][0] = 5000
        if fault == "unknown":
            payload["forbidden"] = "secret-marker"
        if fault == "wrong-origin":
            payload["origin"] = "private"
        if fault == "calendar":
            payload["market"][0]["nav"]["closes"].pop()
        if fault == "future":
            payload["sources"][0]["available"] = (now + timedelta(days=1)).isoformat()
        if fault == "role":
            payload["ibkr"]["role"] = "robinhood"
        if fault == "cash":
            payload["market"][2]["basis"] = "yield"
        raw = json.dumps(payload).encode()
        pin = hashlib.sha256(raw).hexdigest()
    records = run(raw, pin, study, pins, now, synthetic=True)
    assert records[0].status == records[-1].status == "BLOCKED"
    assert not records[0].decisions and not records[1].portfolios and not records[2].results
    assert "secret-marker" not in str(records)


def test_forward_increment_requires_prior_and_attestations():
    # Mock private boundary. These objects are never persisted or counted as evidence.
    raw, _, study, _, now = load()
    raw = edit(Export.model_validate_json(raw), origin="private").model_dump_json().encode()
    plans = [edit(t, scope="forward") for t in study.plans]
    papers = []
    old = []
    for p in study.papers:
        b = edit(p.book, scope="forward")
        papers.append(edit(p, book=b))
        old.append(
            edit(
                p,
                book=edit(
                    b,
                    nav=edit(b.nav, closes=b.nav.closes[:-1], values=b.nav.values[:-1]),
                    holdings=edit(b.holdings, snapshots=b.holdings.snapshots[:-1]),
                ),
            )
        )
    previous = Ledger(
        mode="private", run_id="synthetic-test", as_of=old[0].decisions[-1].frozen, portfolios=old
    )
    args = (
        raw,
        hashlib.sha256(raw).hexdigest(),
        Study(plans=plans, papers=papers),
        tuple(t.digest() for t in plans),
        now,
    )

    class Mock:
        def verify_prior(self, digest):
            return digest == previous.digest()

        def verify(self, plan, evidence):
            return Attestation(
                plan_digest=plan.digest(),
                evidence_digest=evidence,
                registered=now - timedelta(days=10),
                decisions=[
                    DecisionReceipt(frozen=d.frozen, accepted=d.frozen + timedelta(minutes=1))
                    for d in old[0].decisions
                ],
            )

    assert run(*args, synthetic=False, prior=previous)[-1].status == "BLOCKED"
    assert run(*args, synthetic=False, receipts=Mock())[-1].status == "BLOCKED"
    records = run(*args, synthetic=False, prior=previous, receipts=Mock())
    assert records[-1].status == "HOLD"
    for before, after in zip(previous.portfolios, records[1].portfolios):
        assert after.book.nav.values[:-1] == before.book.nav.values
        assert after.decisions[:-1] == before.decisions
        assert after.fills == before.fills
    assert run(*args, synthetic=False, prior=records[1], receipts=Mock())[-1].status == "BLOCKED"


def test_sale_requires_prior_inventory_even_with_matching_receipt():
    from inv.daily.pipeline import check_history

    paper = load()[2].papers[0]
    sale = edit(paper.decisions[0], action="SELL")
    fill = edit(paper.fills[0], side="SELL", decision_digest=sale.digest())
    invalid = edit(paper, decisions=(sale, *paper.decisions[1:]), fills=(fill,))
    with pytest.raises(ValueError, match="no prior long"):
        check_history(invalid, None)
