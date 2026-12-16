"""Check producer defects before any downstream decision is consumed."""

import json

import pytest
from pydantic import ValidationError

from inv.v4.audit import digest, parse, validate
from inv.v4.report import incidents

from .fixtures import case, raw


def test_missing_actions_reconciled_in_both_books():
    _, blobs, _ = case("control")
    obj = json.loads(blobs[1][1])
    for book in obj["result"]["books"]:
        del book["actions_reconciled"]
    with pytest.raises(ValidationError) as exc:
        parse(raw(obj))
    assert {e["loc"][-2:] for e in exc.value.errors()} == {
        (0, "actions_reconciled"),
        (1, "actions_reconciled"),
    }


def test_equal_multiples_do_not_establish_equal_capital():
    w, blobs, sources = case("control")
    multiple = json.loads(blobs[3][1])["result"]["pe"]
    committee = json.loads(blobs[4][1])
    committee["result"].update(capital=multiple, benchmark_capital=multiple)
    payload = raw(committee)
    blobs[4] = ("fileA5", payload)
    refs = list(w.expected)
    refs[4] = refs[4].model_copy(update={"sha256": digest(payload)})
    w = w.model_copy(update={"expected": tuple(refs)})
    report = validate(w, blobs, sources)
    assert report["receipts"]["A5"]["status"] == "FAIL"
    assert any(
        issue["root_agent_id"] == "A5"
        and issue["root_artifact_id"] == "fileA5"
        and issue["regression_test_id"] == "A5.equal_capital"
        for issue in incidents(report)
    )
