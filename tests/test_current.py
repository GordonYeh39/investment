from datetime import timedelta

import pytest

from inv.daily.current import Current, review
from inv.daily.demo import NOW, TIMES, example_inputs, load
from inv.daily.pipeline import run_cohort
from inv.performance.providers import combined


def test_current_without_history_or_targets():
    snapshot = Current(
        observed=TIMES[-1],
        currency="USD",
        nav=1000,
        cash=300,
        holdings=({"asset": "A", "value": 699},),
    )
    doc = review(snapshot, NOW, None)
    assert "69.90%" in doc and "+0.100%" in doc and "WAIT" in doc
    assert "no validated" in doc
    with pytest.raises(ValueError):
        review(snapshot, NOW + timedelta(days=1), None)
    xml = b"""<root><properties><QUOTE_DATE>2024-12-02</QUOTE_DATE>
        <CS_13WK_CLOSE_AVG>3.9</CS_13WK_CLOSE_AVG><CS_13WK_YIELD_AVG>4.1</CS_13WK_YIELD_AVG>
        <MATURITY_DATE_13WK>2025-03-01</MATURITY_DATE_13WK></properties></root>"""
    assert "4.10%" in review(snapshot, NOW, xml)
    assert "no validated" in review(snapshot, NOW, xml.replace(b"12-02", b"12-03"))


def test_separate_cohorts_only_consume_their_own_references():
    data, plans = example_inputs()
    papers = load()[2].papers
    results = []
    for plan, refs in zip(
        plans, [(), (data.ibkr,), (combined("combined-v1", data.ibkr, data.robinhood),)]
    ):
        subset = tuple(p for p in papers if plan.level == "C" or p.book.role != "without_ai")
        roles = (
            {p.book.role for p in subset}
            | {r.role for r in refs}
            | {i.binding.role for i in data.market}
        )
        single = type(plan).model_validate(
            {**plan.model_dump(), "cohorts": [b for b in plan.cohorts if b.role in roles]}
        )
        result, ledger = run_cohort(single, single.digest(), subset, (*data.market, *refs))
        assert ledger.portfolios == subset
        candidate = next(p for p in subset if p.book.role == "candidate")
        prior, current = candidate.decisions[-2:]
        assert result.latest.decision_digest == prior.digest()
        assert result.latest.pending_digest == current.digest()
        assert result.latest.action == "HOLD"
        assert (result.latest.start, result.latest.end) == TIMES[-2:]
        old, new = candidate.book.nav.values[-2:]
        benchmark_growth = {"A": 101.5 / 101, "B": 1010 / 1006, "C": new / old}
        assert result.latest.excess == pytest.approx(new / old - benchmark_growth[plan.level])
        results.append(result.report.evidence_digest)
    assert len(set(results)) == 3
    with pytest.raises(ValueError, match="sources"):
        run_cohort(single, single.digest(), subset, data.market)
