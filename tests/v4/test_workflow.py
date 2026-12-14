import json
from pathlib import Path
import pytest
from inv.v4.audit import validate, digest, walk, parse, Receipt
from inv.v4.report import incidents, scorecard, ReviewLabels
from inv.v4.contracts import schema, NEEDS
from inv.v4.storage import persist, Local
from .fixtures import case

labels = Path(__file__).with_name("expected.json").read_bytes()
assert digest(labels) == "f2bf6ff5564350fc3b2adefd7f8c48e132e6e3e3b46ded2a36918cce8aa9bc35"


@pytest.mark.parametrize("name,expected", json.loads(labels).items())
def test_matrix(name, expected):
    report = validate(*case(name))
    failures = incidents(report)
    assert sorted(x["regression_test_id"] for x in failures) == sorted(expected)
    assert (report["status"] == "PASS") == (not expected)
    if name in ("multiple", "refused"):
        assert {i["root_agent_id"] for i in failures} == (
            {"A4", "A5"} if name == "multiple" else {"A4"}
        )
        assert report["receipts"]["A5"]["status"] == ("FAIL" if name == "multiple" else "BLOCKED")
    if name in ("missing", "unknown"):
        assert report["status"] == "BLOCKED" and failures[0]["root_agent_id"] is None


def test_graph():
    r = validate(*case("control"))
    assert set(schema()["discriminator"]["mapping"]) == set(NEEDS)
    assert walk(r["graph"], "fileA4", True) == ["fileA5", "fileA6"]
    assert len(walk(r["graph"], "fileA6")) == 5
    with pytest.raises(ValueError):
        parse(b'{"agent_id":"A1","agent_id":"A2"}')


def test_metrics():
    r = validate(*case("multiple"))
    labels = ReviewLabels(defects={"valuation"}, recurrent=set(), retested={"valuation"})
    result = scorecard([r], {"runA4": labels})
    assert result["A4"]["rca_recall"]["rate"] == 1
    assert result["A4"]["calculation_correctness"]["rate"] == 0
    assert result["A5"]["dependency_rejection"]["rate"] == 0
    assert result["A5"]["false_positive"]["rate"] is None
    with pytest.raises(ValueError):
        scorecard([r, r])


def test_storage(tmp_path, monkeypatch):
    class Memory:
        def create(self, key, data):
            self.data = data

        def download(self, key):
            return self.data + b"x"

    w, blobs, sources = case("control")
    raw = blobs[0][1]
    with pytest.raises(ValueError, match="readback"):
        persist(Memory(), raw, digest(raw))
    # Synthetic test backend only, never allow live storage in CI.
    import os

    if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        with pytest.raises(ValueError):
            Local(tmp_path)
        return
    s = Local(tmp_path / "private")
    for _, data in blobs:
        assert persist(s, data, digest(data)) == persist(s, data, digest(data))
    with pytest.raises(ValueError):
        persist(s, raw + b" ", digest(raw + b" "))
    receipt = (
        Receipt.model_validate(validate(w, blobs, sources)["receipts"]["A1"])
        .model_dump_json()
        .encode()
    )
    assert persist(s, receipt, digest(receipt), True)["key"].startswith("06_SYSTEM")


def test_maturity():
    from inv.v4.audit import evaluate_case
    from inv.v4.finance import eligible
    from datetime import datetime, timezone

    w, blobs, sources = case("loss")
    assert evaluate_case(w, blobs, sources)["metrics"]["total_return"] == pytest.approx(-0.10)
    assert evaluate_case(w, blobs[:-1], sources)["reason"] == "missing"
    before = w.model_copy(update={"as_of": datetime(2026, 1, 5, 17, tzinfo=timezone.utc)})
    assert evaluate_case(before, blobs[:-1], sources)["reason"] == "pending"
    decision = parse(blobs[4][1]).result
    for state in ("unavailable", "abstained"):
        assert (
            eligible(decision.model_copy(update={"participation": state}), None, w.as_of) == state
        )
    assert evaluate_case(*case("early"))["status"] == "FAIL"


def test_flows_and_risk():
    from inv.v4.finance import metrics
    from inv.v4.contracts import PathPoint

    _, blobs, _ = case("control")
    d = parse(blobs[4][1]).result
    e = parse(blobs[5][1]).result
    p = PathPoint(day="2026-01-07", wealth=108, benchmark_wealth=110, flow=10)
    o = e.outcome.model_copy(update=dict(points=(*e.outcome.points, p)))
    extended = e.model_copy(update=dict(outcome=o))
    with pytest.raises(ValueError):
        metrics(d, extended)
    r = metrics(d.model_copy(update={"mandate": "strategic"}), extended)
    assert r["excess_return"] == pytest.approx(-0.01)
    assert r["volatility"] == pytest.approx((0.02 * 252) ** 0.5)
    assert r["sharpe"] == pytest.approx(0)
    assert r["drawdown"] == pytest.approx(-0.1)


def test_explicit_scenario_and_funding():
    from inv.v4.finance import costs
    from inv.v4.contracts import Proposal
    from .fixtures import raw

    payload = json.loads(case("control")[1][3][1])["result"]
    opt = payload["allocation"]["alternatives"][1]
    opt.update(sells=[dict(asset="OTHER", value=10)])
    payload["allocation"]["opening"]["holdings"].append(dict(asset="OTHER", value=10))
    payload["costs"] = [
        dict(
            alternative="buy",
            fee=0.7,
            spread_slippage_bps=100,
            sold_basis=2,
            gain_rate=0.25,
            remaining_settled=7,
        )
    ]
    checks = {}
    costs(Proposal.model_validate_json(raw(payload), strict=True), checks.__setitem__)
    assert all(checks.values())
    payload["costs"][0]["gain_rate"] = 0.5
    costs(Proposal.model_validate_json(raw(payload), strict=True), checks.__setitem__)
    assert not checks["tax_scenario"] and not checks["remaining_settled"]
    opt["buys"][0]["value"] = 29
    with pytest.raises(ValueError):
        Proposal.model_validate_json(raw(payload), strict=True)


@pytest.mark.parametrize(
    "field",
    ["weight", "value", "currency", "nav", "gross_exposure", "net_cash_flow", "commitments"],
)
def test_book_checks(field):
    from inv.v4.finance import reconcile
    from inv.v4.contracts import Book

    b = json.loads(case("control")[1][1][1])["result"]["books"][0]
    target = b if field in b else b["holdings"][0]
    target[field] = "EUR" if field == "currency" else target[field] + 1
    checks = {}
    reconcile(Book.model_validate(b), checks.__setitem__)
    assert not all(checks.values())


def test_detached():
    from inv.v4.audit import verify_receipt

    w, b, s = case("control")
    report = validate(w, b, s)
    raw = Receipt.model_validate(report["receipts"]["A5"]).model_dump_json().encode()
    assert verify_receipt(raw, digest(raw), w.expected[4], w)["status"] == "PASS"
    with pytest.raises(ValueError):
        verify_receipt(raw, digest(raw), w.expected[5], w)
    with pytest.raises(ValueError):
        verify_receipt(raw + b" ", digest(raw), w.expected[4], w)
