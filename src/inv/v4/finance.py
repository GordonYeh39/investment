"""Recompute claims, never infer funded alpha from endpoint differences."""

from datetime import datetime
from math import isclose, prod
import numpy as np
import empyrical as ep
from inv.prospective import CAL
from .contracts import Artifact, Decision, Evaluation, Proposal, Portfolio, Market, Book


def same(x, y):
    if x is None or y is None:
        return x is y
    return isclose(x, y, abs_tol=1e-8, rel_tol=1e-10)


def reconcile(book: Book, check):
    check(
        "currency",
        book.currency == "USD" and all(h.currency == book.currency for h in book.holdings),
    )
    check("unique_positions", len({h.asset for h in book.holdings}) == len(book.holdings))
    check("actions", book.actions_reconciled)
    check("cash_flow", same(book.previous_cash + book.net_cash_flow, book.cash))
    check(
        "settled",
        book.settled is not None
        and book.posted <= book.settled <= book.cash
        and same(book.available, book.settled - book.pending_debits - book.commitments)
        and book.posted <= book.available
        and (book.mandate == "strategic" or not book.posted),
    )
    check("position_value", all(same(h.units * h.price, h.value) for h in book.holdings))
    check("nav", same(sum(h.value for h in book.holdings) + book.cash, book.nav))
    check("weight", all(same(h.value / book.nav, h.weight) for h in book.holdings))
    check(
        "leverage",
        same(sum(abs(h.leverage) * h.value for h in book.holdings) / book.nav, book.gross_exposure),
    )


def eligible(decision: Decision, result: Evaluation | None, as_of: datetime):
    if decision.participation != "answer":
        return decision.participation
    if as_of < CAL.session_close(str(decision.end)):
        return "pending"
    return "matured" if result is not None else "missing"


def metrics(d: Decision, e: Evaluation):
    wealth = benchmark = d.capital
    returns = []
    base = []
    for point in e.outcome.points:
        if min(wealth, benchmark) + point.flow <= 0 or (d.mandate == "finite" and point.flow > 0):
            raise ValueError("invalid funding")
        returns.append(point.wealth / (wealth + point.flow) - 1)
        base.append(point.benchmark_wealth / (benchmark + point.flow) - 1)
        wealth, benchmark = point.wealth, point.benchmark_wealth
    total = prod(1 + r for r in returns) - 1
    r = np.asarray(returns)
    return dict(
        total_return=total,
        excess_return=total - (prod(1 + x for x in base) - 1),
        drawdown=float(ep.max_drawdown(r)),
        volatility=float(ep.annual_volatility(r)) if len(r) > 1 else None,
        sharpe=float(ep.sharpe_ratio(r)) if np.ptp(r) > 1e-14 else None,
    )


def costs(proposal: Proposal, check):
    options = {p.label: p for p in proposal.allocation.alternatives}
    check(
        "cost_scenarios",
        len(set(x.alternative for x in proposal.costs)) == len(proposal.costs)
        and all(x.alternative in options for x in proposal.costs),
    )
    for scenario in proposal.costs:
        option = options.get(scenario.alternative)
        if option is None:
            continue
        bought = sum(x.value for x in option.buys)
        sold = sum(x.value for x in option.sells)
        fee = scenario.fee + (bought + sold) * scenario.spread_slippage_bps / 10000
        reserve = max(0, sold - scenario.sold_basis) * scenario.gain_rate
        check("friction", same(option.friction, fee))
        check(
            "tax_scenario",
            same(option.tax_reserve, reserve) and (sold > 0 or not scenario.sold_basis),
        )
        check(
            "remaining_settled",
            same(scenario.remaining_settled, proposal.allocation.settled - bought - fee - reserve),
        )


def financial(a: Artifact, parents, check):
    r = a.result
    if isinstance(r, Market):
        check("quote_currency", r.quote.currency == "USD")
        check("return", same(r.change, r.quote.price / r.quote.prior - 1))
    elif isinstance(r, Portfolio):
        check("separate_books", {b.mandate for b in r.books} == {"strategic", "finite"})
        for b in r.books:
            reconcile(b, check)
    elif isinstance(r, Proposal):
        q = parents["A1"].result.quote
        check("valuation", same(r.pe, q.price / q.eps if q.eps and q.eps > 0 else None))
        mandate = "strategic" if a.agent_id == "A3" else "finite"
        book = next(b for b in parents["A2"].result.books if b.mandate == mandate)
        if r.costs:
            costs(r, check)
        x = r.allocation
        check(
            "funding",
            x.mandate == mandate
            and x.settled == book.available
            and x.posted_contribution == book.posted
            and x.opening.cash == book.cash
            and x.opening.at <= a.data_cutoff_utc
            and x.opening.at
            == next(t.observed for t in parents["A2"].evidence if t.kind == "snapshot")
            and {p.asset: p.value for p in x.opening.holdings}
            == {p.asset: p.value for p in book.holdings},
        )
        check(
            "no_action",
            any(not (p.buys or p.sells or p.friction or p.tax_reserve) for p in x.alternatives),
        )
    elif isinstance(r, Decision):
        options = parents["A3" if r.mandate == "strategic" else "A4"].result.allocation.alternatives
        check(
            "choice",
            r.choice in {p.label for p in options}
            if r.participation == "answer"
            else r.choice is None,
        )
        nav = next(b.nav for b in parents["A2"].result.books if b.mandate == r.mandate)
        check("equal_capital", r.capital == r.benchmark_capital == nav)
        check("horizon", CAL.is_session(str(r.end)) and r.end > a.trading_date)
    elif isinstance(r, Evaluation):
        d = parents["A5"].result
        o = r.outcome
        check("benchmark", o.benchmark == d.benchmark)
        check("maturity", eligible(d, r, a.data_cutoff_utc) == "matured")
        dates = [x.date() for x in CAL.sessions_in_range(str(a.trading_date), str(d.end))][1:]
        check("aligned_path", dates == [p.day for p in o.points])
        check(
            "independent_close",
            any(
                t.kind == "outcome" and t.observed >= CAL.session_close(str(d.end))
                for t in a.evidence
            ),
        )
        try:
            for key, v in metrics(d, r).items():
                check(key, same(getattr(r, key), v))
        except (ValueError, OverflowError, ZeroDivisionError):
            check("outcome_funding", False)
