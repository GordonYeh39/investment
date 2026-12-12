"""Synthetic inputs only. No brokerage, market fetches or private file reads."""

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from scipy.optimize import brentq

from inv.performance.contracts import (
    Attestation,
    Binding,
    Book,
    CashFlowHistory,
    Criteria,
    DecisionReceipt,
    Flow,
    HoldingsHistory,
    Index,
    InvestmentProfile,
    NAVHistory,
    Plan,
    PortfolioSnapshot,
    Position,
)
from inv.performance.evaluation import _mwr, evaluate
from inv.performance.providers import Bundle, Reference, combined, private_snapshot

# Includes US Thanksgiving, the shortened Friday and a weekend.
TIMES = tuple(
    datetime(2024, 11, d, h, tzinfo=timezone.utc)
    for d, h in [(25, 21), (26, 21), (27, 21), (29, 18)]
) + (datetime(2024, 12, 2, 21, tzinfo=timezone.utc),)
TARGET = (1000, 1002, 1001, 1004, 1006)
MARKET = (100, 100.5, 100.4, 101, 101.5)
CASH = (100, 100.01, 100.02, 100.04, 100.07)


def change(obj, **values):
    return type(obj).model_validate({**obj.model_dump(), **values})


def book(version="v2", scope="historical", values=TARGET, flows=(), weight=0.6, role="candidate"):
    marks = tuple(
        PortfolioSnapshot(
            at=t,
            cash=v * (1 - weight),
            holdings=(Position(asset="unit", value=v * weight),),
            cost=0.1 if i else 0,
            traded=10 if i else 0,
            actions_reconciled=True,
        )
        for i, (v, t) in enumerate(zip(values, TIMES))
    )
    return Book(
        role=role,
        risk_match_method="same fixed 60% equity budget" if role == "passive" else None,
        version=version,
        scope=scope,
        core="frozen-core",
        currency="USD",
        basis="net_total_return",
        holdings=HoldingsHistory(snapshots=marks),
        external=CashFlowHistory(flows=flows),
        nav=NAVHistory(closes=TIMES, values=values),
    )


def example(level="A", scope="historical", candidate=None):
    primary = {"A": "sp500_tr", "B": "ibkr", "C": "without_ai"}[level]
    roles = ["sp500_tr", "passive", "cash", "nasdaq100_tr", "ibkr", "robinhood", "combined"]
    if scope != "actual":
        roles.append("previous")
    if level == "C":
        roles.append("without_ai")
    bindings = tuple(Binding(role=r, version=r + "-v1") for r in roles)
    plan = Plan(
        version="v2",
        scope=scope,
        level=level,
        core_version="frozen-core" if level == "C" else None,
        primary=primary,
        cohorts=bindings,
        start=TIMES[0].date(),
        end=TIMES[-1].date(),
        previous_version=None if scope == "actual" else "previous-v1",
        profile=InvestmentProfile(
            mandate="synthetic",
            nasdaq_applicable=True,
            currency="USD",
            risk_match_method="same fixed 60% equity budget",
        ),
        criteria=Criteria(
            min_periods=4,
            block=2,
            min_excess=0,
            min_ir=0,
            max_tracking_error=0.2,
            max_drawdown_loss=0.1,
            max_tail_loss=0.03,
        ),
    )
    references = []
    for b in bindings:
        if b.role in {"sp500_tr", "nasdaq100_tr", "cash"}:
            data = Index(
                binding=b,
                currency="USD",
                basis="total_return",
                nav=NAVHistory(closes=TIMES, values=CASH if b.role == "cash" else MARKET),
            )
        else:
            if b.role == "combined":
                data = combined(b.version, references[4].data, references[5].data)
            elif b.role in {"ibkr", "robinhood"}:
                data = book(b.version, "actual", role=b.role)
            else:
                data = book(
                    b.version,
                    "historical" if scope == "actual" else scope,
                    role=b.role,
                    flows=candidate.external.flows if candidate else (),
                )
        references.append(Reference(binding=b, data=data))
    return plan, Bundle(candidate=candidate or book(scope=scope), references=references)


def run(plan, bundle, **kwargs):
    return evaluate(plan, plan.digest(), bundle, bundle, **kwargs)


def test_profitable_underperformance_and_independent_math():
    plan, bundle = example()
    result = run(plan, bundle)
    assert result == run(plan, bundle)
    assert not result.criteria_met
    a, m = result.candidate, result.comparisons[0]
    assert a.wealth == pytest.approx(1006)
    assert m.excess == pytest.approx(-0.009)
    assert a.period_mwr == pytest.approx(0.006)
    assert a.annual_mwr is None
    assert a.max_drawdown == pytest.approx(-1 / 1002)
    assert a.es05 == pytest.approx(-1 / 1002)
    assert a.mean_exposure == pytest.approx(0.6)
    assert a.normalized_cost == pytest.approx(0.4)
    assert a.gross_turnover == pytest.approx(sum(10 / v for v in TARGET[:-1]))
    p, b, c = (np.diff(v) / v[:-1] for v in map(np.array, (TARGET, MARKET, CASH)))
    assert m.tracking_error == pytest.approx(np.std(p - b, ddof=1) * np.sqrt(252))
    assert m.information_ratio == pytest.approx(np.mean(p - b) * 252 / m.tracking_error)
    beta, intercept = np.polyfit(b - c, p - c, 1)
    assert m.beta == pytest.approx(beta)
    assert m.alpha == pytest.approx(intercept * 252)
    assert a.sharpe == pytest.approx(np.mean(p - c) * np.sqrt(252) / np.std(p - c, ddof=1))
    assert a.sortino == pytest.approx(
        np.mean(p - c) * np.sqrt(252 / np.mean(np.minimum(p - c, 0) ** 2))
    )
    assert m.fee_contribution < 0
    assert m.residual + m.fee_contribution == pytest.approx(m.excess)
    assert result.comparisons[2].beta is None


def test_mwr_flow_timing_and_income():
    # Day one includes internal dividend income, next mark unchanged after split.
    flows = (Flow(at=TIMES[1], amount=500), Flow(at=TIMES[-1], amount=-100))
    plan, bundle = example(candidate=book(values=(1000, 1502, 1502, 1500, 1405), flows=flows))
    result = run(plan, bundle).candidate
    assert result.last_session_return == pytest.approx(5 / 1500)
    assert result.twr == pytest.approx(1.002 * 1505 / 1502 - 1)
    assert result.period_mwr == pytest.approx(
        brentq(lambda x: -1000 - 500 / (1 + x) ** (1 / 7) + 1505 / (1 + x), -0.99, 2)
    )
    ambiguous = book(
        values=(1000, 900, 1000, 1001, 1002),
        flows=(Flow(at=TIMES[1], amount=-100), Flow(at=TIMES[2], amount=100)),
    )
    assert run(*example(candidate=ambiguous)).candidate.period_mwr is None


@pytest.mark.parametrize("level", ["B", "C"])
def test_matching(level):
    report = run(*example(level, candidate=book(values=np.array(TARGET) * 2)))
    assert next(c for c in report.comparisons if c.role == report.primary).excess == 0
    for bad in (book(weight=0.7), book(flows=(Flow(at=TIMES[1], amount=1),))):
        with pytest.raises(ValueError, match="unmatched"):
            run(*example(level, candidate=bad))
    if level == "C":
        with pytest.raises(ValueError, match="core"):
            run(*example(level, candidate=change(book(), core="other")))


def test_boundaries():
    plan, data = example()
    with pytest.raises(ValueError, match="frozen"):
        evaluate(change(plan, primary="passive"), plan.digest(), data, data)
    with pytest.raises(ValueError, match="missing required"):
        change(plan, cohorts=plan.cohorts[1:])
    with pytest.raises(ValueError, match="prior version"):
        change(plan, previous_version="hindsight")
    with pytest.raises(ValueError, match="provenance"):
        run(change(plan, scope="forward"), data)
    with pytest.raises(ValueError, match="receipts"):
        run(*example(scope="forward"))
    actual = run(*example(scope="actual"))
    assert actual.scope == "actual" and not actual.criteria_met
    with pytest.raises(ValueError):
        change(data.references[0].data, basis="price")
    with pytest.raises(ValueError):
        change(data.candidate.holdings.snapshots[1], actions_reconciled=False)


def test_bad_marks():
    a = book()
    for times in (TIMES[:-1], TIMES[:3] + (TIMES[3] + timedelta(hours=3), TIMES[-1])):
        with pytest.raises(ValueError, match="unsynchronized"):
            run(*example(candidate=change(a, nav=change(a.nav, closes=times))))
    with pytest.raises(ValueError, match="reconciliation"):
        run(*example(candidate=change(a, nav=change(a.nav, values=MARKET))))
    with pytest.raises(ValueError, match="flow needs"):
        run(*example(candidate=book(flows=(Flow(at=TIMES[0], amount=100),))))
    with pytest.raises(ValueError):
        change(a.nav, values=[float("nan")])
    with pytest.raises(ValueError):
        change(a.nav, closes=[TIMES[1].replace(tzinfo=None)])


def test_predeclared_risk_limit():
    plan, data = example(candidate=book(values=(1000, 1008, 1010, 1020, 1029)))
    passed = run(plan, data)
    assert passed.criteria_met and set(passed.checks.model_dump().values()) == {"PASS"}
    early = run(
        change(plan, criteria=change(plan.criteria, min_periods=10, max_tracking_error=0.0001)),
        data,
    )
    assert early.checks.sample == early.checks.confidence == "PENDING"
    assert early.checks.tracking_error == "FAIL" and early.checks.excess == "PASS"
    assert not early.criteria_met
    assert not run(
        change(plan, criteria=change(plan.criteria, max_tracking_error=0.0001)), data
    ).criteria_met
    assert not run(change(plan, criteria=change(plan.criteria, min_periods=10)), data).criteria_met


def test_ci_guard(monkeypatch, tmp_path):
    monkeypatch.setenv("CI", "true")
    with pytest.raises(ValueError, match="^private snapshot rejected$"):
        private_snapshot(tmp_path / "unused", "")


def test_forward_requires_complete_timely_external_attestation():
    class SyntheticVerifier:
        def verify(self, plan, evidence_digest):
            return Attestation(
                plan_digest=plan.digest(),
                evidence_digest=evidence_digest,
                registered=TIMES[0] - timedelta(days=1),
                decisions=tuple(
                    DecisionReceipt(frozen=t, accepted=t + timedelta(minutes=5)) for t in TIMES[:-1]
                ),
            )

    p, b = example(scope="forward")
    verifier = SyntheticVerifier()
    report = run(p, b, receipts=verifier)
    proof = verifier.verify(p, report.evidence_digest)
    for invalid in (
        change(proof, registered=TIMES[0]),
        change(proof, evidence_digest="altered"),
        change(proof, decisions=proof.decisions[:-1]),
        change(
            proof, decisions=(change(proof.decisions[0], accepted=TIMES[1]), *proof.decisions[1:])
        ),
    ):
        verifier.verify = lambda plan, digest, result=invalid: result
        with pytest.raises(ValueError):
            run(p, b, receipts=verifier)


def test_aggregate_before_normalizing():
    left = book("left", "actual", role="ibkr", flows=(Flow(at=TIMES[1], amount=10),))
    right = book(
        "right",
        "actual",
        role="robinhood",
        values=np.array(TARGET) * 2,
        flows=(Flow(at=TIMES[1], amount=-10),),
    )
    aggregate = combined("both", left, right)
    assert aggregate.external.flows == ()
    assert aggregate.nav.values[0] == 3000
    assert aggregate.holdings.snapshots[0].holdings[0].value == 1800
    with pytest.raises(ValueError):
        combined("both", left, left)


def test_misbound_sources_and_inconsistent_aggregate():
    plan, data = example("B")
    for index, edits, expected in [
        (4, {"role": "robinhood"}, "provenance"),
        (1, {"risk_match_method": "retrospective"}, "risk mandate"),
        (6, {"external": CashFlowHistory(flows=(Flow(at=TIMES[1], amount=1),))}, "components"),
    ]:
        refs = list(data.references)
        ref = refs[index]
        refs[index] = change(ref, data=change(ref.data, **edits))
        with pytest.raises(ValueError, match=expected):
            run(plan, change(data, references=refs))


def test_gips_22_a_9_and_full_year():
    # GIPS asset owners handbook, synthetic worked example scaled by 1/1000.
    dates = tuple(datetime(2020, 9, d, tzinfo=timezone.utc) for d in (1, 10, 30))
    period, annual = _mwr(dates, np.array([0.0, 75.0, 0.0]), 1100)
    assert round(period * 100, 2) == 2.38
    assert annual is None
    end = dates[0] + timedelta(days=730)
    period, annual = _mwr((dates[0], end), np.zeros(2), 1210)
    assert period == pytest.approx(0.21)
    assert annual == pytest.approx(0.1)
    period, annual = _mwr(
        (dates[0], dates[0] + timedelta(days=365), end), np.array([0.0, 100.0, 0.0]), 1320
    )
    assert period == pytest.approx(0.21)
    assert annual == pytest.approx(0.1)


def test_closed_cycles_match_ibkr_after_entry_and_adjust_flows():
    from inv.performance.cycles import Close, Tape, evaluate_cycles
    from inv.prospective import CAL

    def mark(i, action, qty, px, **extra):
        day = CAL.minute_to_session(TIMES[i], direction="previous")
        return Close(
            at=TIMES[i],
            frozen=CAL.session_open(day) - timedelta(hours=1),
            action=action,
            units=qty,
            price=px,
            cost=int(bool(qty)),
            dividend_per_unit=0,
            actions_reconciled=True,
            **extra,
        )

    def tape(*rows):
        return Tape(version="paper", asset="sample", ibkr_version="all", closes=rows)

    wait = mark(0, "WAIT", 0, 99)
    buy = mark(1, "BUY", 5, 100)
    partial = mark(2, "SELL", 2, 105)
    sell = mark(3, "SELL", 3, 110)
    pending = evaluate_cycles(tape(wait, buy, partial))
    assert not pending.cycles and pending.open_units == 3
    complete = tape(wait, buy, partial, sell, mark(4, "HOLD", 0, 300))
    assert evaluate_cycles(complete).cycles[0].verdict == "NO_IBKR"
    # Ignore the gain on entry day, 500 deposit, and subsequent loss.
    incumbent = book(
        "all",
        "actual",
        (1000, 1100, 1600, 1680, 1400),
        flows=(Flow(at=TIMES[2], amount=500),),
        role="ibkr",
    )
    result = evaluate_cycles(complete, incumbent)
    (trade,) = result.cycles
    assert result.nav == 1037 and trade.net_pnl == 37
    assert trade.ibkr_twr == pytest.approx(0.05)
    assert trade.excess == pytest.approx(-0.013) and trade.verdict == "NOT_AHEAD"
    with pytest.raises(ValueError):
        evaluate_cycles(complete, change(incumbent, role="robinhood"))
    with pytest.raises(ValueError):
        tape(wait, partial)
    with pytest.raises(ValueError):
        tape(change(wait, frozen=wait.at))
    for invalid in [
        tape(wait, change(buy, action="SELL")),
        tape(wait, buy, change(partial, units=6)),
        tape(wait, buy, change(partial, action="COVER")),
        tape(wait, change(buy, units=10)),
    ]:
        with pytest.raises(ValueError):
            evaluate_cycles(invalid)

    short = change(buy, action="SHORT", borrow_available=True)
    cover = change(partial, action="COVER", units=5, price=90, dividend_per_unit=2, borrow_cost=3)
    borrowed = tape(wait, short, cover)
    with pytest.raises(ValueError):
        evaluate_cycles(borrowed)
    enabled = change(borrowed, short_enabled=True)
    assert evaluate_cycles(enabled).cycles[0].net_pnl == 50 - 10 - 3 - 2
    no_carry = change(cover, dividend_per_unit=0, borrow_cost=0)
    assert evaluate_cycles(change(enabled, closes=(wait, short, no_carry))).cycles[0].net_pnl == 48
    reopened = change(buy, at=TIMES[4], frozen=CAL.session_open("2024-12-02") - timedelta(hours=1))
    new = evaluate_cycles(tape(wait, buy, partial, sell, reopened), incumbent)
    assert new.cycles == result.cycles and new.open_units == 5
    for invalid in [
        change(short, borrow_available=False),
        change(cover, borrow_cost=None),
        change(cover, units=6),
    ]:
        rows = (wait, invalid, cover) if invalid.at == short.at else (wait, short, invalid)
        with pytest.raises(ValueError):
            evaluate_cycles(change(enabled, closes=rows))
