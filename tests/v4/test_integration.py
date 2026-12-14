"""Synthetic private delivery with the expected clock supplied outside the producer."""

import json
from datetime import datetime
import pytest
from inv.v4.audit import digest, validate, verify_receipt, evaluate_case, Window
from inv.v4.report import scorecard
from inv.v4.storage import Registration, verify_delivery
from .fixtures import case, raw


def daily(*, gaps=None, reviewer="independent", semantic=True):
    w, blobs, sources = case("control")
    obj = json.loads(blobs[-1][1])
    moment = "2026-01-05T14:00:00Z"
    for field in ("scheduled_at_utc", "data_cutoff_utc", "started_at_utc", "completed_at_utc"):
        obj[field] = moment
    info = w.model_dump(mode="json")
    sources.pop(info["sources"].pop()["sha256"])
    cutoff = "2026-01-05T13:45:00Z"
    primary = info["sources"][0]["sha256"]
    snapshot = info["sources"][1]["sha256"]
    research = raw(
        dict(
            schema_version="research-4.2",
            inputs=obj["input_artifacts"],
            cutoff=cutoff,
            observations=[
                dict(observation_id="price", fact="price 60", primary=[primary]),
                dict(observation_id="cash", fact="cash 40", primary=[snapshot]),
            ],
            opportunities=[
                dict(
                    case_id=m,
                    mandate=m,
                    question="Hold?",
                    observations=["price", "cash"],
                    alternatives=dict(A=None, B="hold", C="cash", D="wait"),
                    scenarios=dict(favorable="growth", base="flat", adverse="loss"),
                    counterargument="valuation",
                    uncertainty="earnings",
                    follow_up="next results",
                )
                for m in ("strategic", "finite")
            ],
        )
    )
    review = raw(
        dict(
            schema_version="semantic-4.2",
            reviewer=reviewer,
            reviewed_at="2026-01-05T13:55:00Z",
            research_digest=digest(research),
            findings=[
                dict(
                    case_id="finite",
                    finding="unsupported comparison",
                    evidence=[primary],
                    verdict="FAIL",
                )
            ],
        )
    )
    sources[digest(research)] = research
    if semantic:
        sources[digest(review)] = review
    info.update(
        gaps=gaps or {},
        independent_reviewer="independent",
        research_pin=digest(research),
        semantic_pin=digest(review) if semantic else None,
        decision_cutoff=cutoff,
        as_of=moment,
    )
    info["scheduled"]["runA6"] = moment
    obj.update(
        schema_version="4.2",
        evidence=[],
        result=dict(
            operational_findings=["inputs received"],
            research_digest=digest(research),
            semantic_digest=info["semantic_pin"],
        ),
    )
    data = raw(obj)
    info["expected"][-1].update(schema_version="4.2", sha256=digest(data))
    blobs[-1] = ("fileA6", data)
    return Window.model_validate(info), blobs, sources


def test_daily_semantic_before_and_after_due():
    w, b, s = daily()
    report = validate(w, b, s)
    assert report["status"] == "PASS"
    a = report["receipts"]["A6"]
    assert a["research_quality"] == "FAIL"
    assert a["semantic_verdicts"] == {"finite": "FAIL", "strategic": "NOT_APPLICABLE"}
    assert a["economic_value"] == "NOT_APPLICABLE"
    assert evaluate_case(w, b, s)["reason"] == "pending"
    later = w.model_copy(update={"as_of": datetime.fromisoformat("2026-01-07T00:00:00+00:00")})
    assert evaluate_case(later, b, s)["reason"] == "missing"
    assert validate(later, b, s)["receipts"]["A6"]["research_quality"] == "FAIL"
    only = validate(*daily(semantic=False))["receipts"]["A6"]
    assert only["status"] == "PASS" and only["research_quality"] == "NOT_APPLICABLE"


@pytest.mark.parametrize("pin", ["research_pin", "semantic_pin"])
def test_bad_digest(pin):
    w, b, s = daily()
    s[getattr(w, pin)] += b" "
    a = validate(w, b, s)["receipts"]["A6"]
    assert a["status"] == "FAIL" and not a["semantic_verdicts"]


def test_reviewer():
    assert validate(*daily(reviewer="runA5"))["status"] == "FAIL"


def test_delay_concealed():
    w, b, s = daily()
    w.scheduled["runA6"] = datetime.fromisoformat("2026-01-05T13:50:00+00:00")
    checks = validate(w, b, s)["receipts"]["A6"]["checks"]
    assert {x["check_id"] for x in checks if x["status"] == "FAIL"} == {"delay", "schedule_anchor"}
    del w.scheduled["runA6"]
    with pytest.raises(ValueError):
        validate(w, b, s)


@pytest.mark.parametrize("severity", ["critical", "material", "optional"])
def test_severity(severity):
    r = validate(*daily(gaps={"runA4": {"historical estimates": severity}}))
    assert r["receipts"]["A3"]["status"] == "PASS"
    a = r["receipts"]["A4"]
    assert a["status"] == ("BLOCKED" if severity == "critical" else "PASS")
    if severity == "critical":
        assert not r["receipts"]["A6"]["semantic_verdicts"]
    score = scorecard([r])["A4"]
    assert score["missing_by_severity"][severity] == 1
    assert score["data_completeness"]["rate"] == 0


class Storage:
    def __init__(self, files):
        self.files = files

    def create(self, key, data):
        if key in self.files:
            raise FileExistsError
        self.files[key] = data

    def download(self, key):
        if key not in self.files:
            raise FileNotFoundError
        return self.files[key]


def test_independent_handoff():
    w, b, s = daily()
    files = dict(b)
    files.update(s)
    m = (
        Registration(window=w, artifacts={k: k for k, _ in b}, sources={p: p for p in s})
        .model_dump_json()
        .encode()
    )
    files["manifest"] = m
    store = Storage(files)
    with pytest.raises(ValueError):
        verify_delivery(store, "manifest", "0" * 64)
    registration = verify_delivery(store, "manifest", digest(m))
    assert registration["workflow_status"] == "PASS"
    entry = registration["receipts"]["A6"]
    content = store.download(entry["key"])
    assert verify_receipt(content, entry["sha256"], w.expected[-1], w)["research_quality"] == "FAIL"
    with pytest.raises(ValueError):
        verify_receipt(content + b" ", entry["sha256"], w.expected[-1], w)
    del files[w.research_pin]
    assert verify_delivery(store, "manifest", digest(m))["workflow_status"] == "BLOCKED"


def test_case_scope():
    w, b, s = daily()
    w.case_gaps.update(strategic={"valuation": "critical"}, finite={"sentiment": "optional"})
    report = validate(w, b, s)
    a = report["receipts"]["A6"]
    assert a["status"] == "PASS"
    assert a["semantic_verdicts"] == {"strategic": "BLOCKED", "finite": "FAIL"}
    assert scorecard([report])["A6"]["missing_by_severity"]["critical"] == 1
    w.case_gaps["finite"]["sentiment"] = "material"
    assert validate(w, b, s)["receipts"]["A6"]["semantic_verdicts"]["finite"] == "BLOCKED"


def test_unknown_gap_and_no_downgrade():
    w, b, s = daily()
    obj = json.loads(b[-1][1])
    obj["missing_data"] = ["optional by producer only"]
    data = raw(obj)
    b[-1] = ("fileA6", data)
    refs = list(w.expected)
    refs[-1] = refs[-1].model_copy(update={"sha256": digest(data)})
    w = w.model_copy(update={"expected": tuple(refs)})
    assert validate(w, b, s)["status"] == "BLOCKED"
    w.gaps["runA6"] = {"optional by producer only": "optional"}
    assert validate(w, b, s)["status"] == "PASS"
    del s[w.semantic_pin]
    assert validate(w, b, s)["status"] == "BLOCKED"


def test_research_contract():
    from inv.v4.research import Research, DailyReview, Semantic

    w, b, s = daily()
    assert DailyReview.model_json_schema()["properties"]["schema_version"]["const"] == "4.2"
    assert Semantic.model_validate_json(s[w.semantic_pin]).reviewer == "independent"
    r = json.loads(s[w.research_pin])
    for key, label in (("alternatives", "A"), ("scenarios", "adverse")):
        record = r["opportunities"][0][key]
        tmp = record.pop(label)
        with pytest.raises(ValueError):
            Research.model_validate_json(raw(r))
        record[label] = tmp
