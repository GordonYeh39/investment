"""Private, single-account decision contrasts. Never an execution instruction."""

from typing import Literal

from pydantic import Field, model_validator

from .contracts import PortfolioSnapshot, Position, Record


class Alternative(Record):
    label: str = Field(min_length=1)
    buys: tuple[Position, ...] = ()
    sells: tuple[Position, ...] = ()
    friction: float = Field(ge=0)
    tax_reserve: float | None = Field(ge=0)
    reentry: str | None = None


class AllocationReview(Record):
    """Mutually exclusive uses of one opening book, all amounts in USD."""

    mandate: Literal["strategic", "finite"]
    opening: PortfolioSnapshot
    settled: float = Field(ge=0)
    # Subset of settled, never an extra source of funding.
    posted_contribution: float = Field(ge=0)
    alternatives: tuple[Alternative, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def funded(self):
        if not self.posted_contribution <= self.settled <= self.opening.cash:
            raise ValueError("cash not confirmed in opening book")
        if self.mandate == "finite" and self.posted_contribution:
            raise ValueError("exceptional capital requires a separate mandate")
        inventory = {p.asset: p.value for p in self.opening.holdings}
        if len({a.label for a in self.alternatives}) != len(self.alternatives):
            raise ValueError("repeated alternative")
        for a in self.alternatives:
            assets = [p.asset for p in a.buys + a.sells]
            if len(set(assets)) != len(assets):
                raise ValueError("net by asset first")
            if any(p.value > inventory.get(p.asset, 0) for p in a.sells):
                raise ValueError("unfunded sale")
            if a.sells and self.mandate == "strategic" and not (a.reentry or "").strip():
                raise ValueError("defensive path requires a reentry rule")
            if a.tax_reserve is None and (a.buys or a.sells):
                raise ValueError("explicit reserve scenario required, unknown is not zero")
            # A rotation needs a second verified book after settlement.
            if sum(p.value for p in a.buys) + a.friction + (a.tax_reserve or 0) > self.settled:
                raise ValueError("insufficient settled funds including reserves")
        return self


def contribution(review: AllocationReview, *, exposure_date, fractions: dict[str, float]):
    """Compare one exposure at a time. Opening cash already includes the posted money."""
    from math import isfinite

    if review.mandate != "strategic" or review.posted_contribution <= 0:
        raise ValueError("confirmed strategic contribution required")
    if fractions and (
        not exposure_date
        or exposure_date > review.opening.at.date()
        or any(not isfinite(v) or not 0 <= v <= 1 for v in fractions.values())
    ):
        raise ValueError("require dated exposure fractions as of review")

    def weights(values, cash):
        total = sum(values.values()) + cash
        if total <= 0:
            raise ValueError("empty book")
        return dict(
            cash=cash,
            cash_weight=cash / total,
            weights={k: v / total for k, v in values.items()},
            largest_asset=max(values.values(), default=0) / total,
            covered_exposure=sum(fractions[k] * v for k, v in values.items() if k in fractions),
            missing=sorted(values.keys() - fractions.keys()),
        )

    result = {}
    initial = {p.asset: p.value for p in review.opening.holdings}
    before = weights(initial, review.opening.cash)
    for a in review.alternatives:
        if a.sells or a.tax_reserve is None and a.friction:
            raise ValueError("contribution only, explicit costs")
        used = sum(p.value for p in a.buys) + a.friction + (a.tax_reserve or 0)
        if used > review.posted_contribution:
            raise ValueError("exceeds posted contribution")
        values = initial.copy()
        for p in a.buys:
            values[p.asset] = values.get(p.asset, 0) + p.value
        after = weights(values, review.opening.cash - used)
        result[a.label] = dict(
            before=before,
            after=after,
            used=used,
            unallocated=review.posted_contribution - used,
            remaining_settled=review.settled - used,
            exposure_date=exposure_date,
            covered_delta=after["covered_exposure"] - before["covered_exposure"],
            largest_weight_change=after["largest_asset"] - before["largest_asset"],
        )
    return result


def replacement(
    review: AllocationReview,
    *,
    sale: Alternative,
    purchase: Alternative,
    settled_book: PortfolioSnapshot,
    confirmed_settled: float,
    incumbent_return: float,
    replacement_return: float,
    cash_return: float,
    terminal_tax_delta: float,
):
    """Local USD contrast, flat marks through settlement. Returns start after settlement.
    Reserve is modeled as paid, terminal delta is additional switch minus hold tax.
    """
    from math import isfinite, isclose

    if (
        review.mandate != "finite"
        or sale not in review.alternatives
        or len(sale.sells) != 1
        or sale.buys
        or len(purchase.buys) != 1
        or purchase.sells
    ):
        raise ValueError("one finite sale and one replacement required")
    old = sale.sells[0]
    new = purchase.buys[0]
    if old.asset == new.asset or settled_book.at <= review.opening.at:
        raise ValueError("distinct asset and later settlement required")
    rates = (incumbent_return, replacement_return, cash_return)
    if (
        not all(isfinite(r) and r >= -1 for r in rates)
        or terminal_tax_delta is None
        or not isfinite(terminal_tax_delta)
    ):
        raise ValueError("explicit return and tax scenarios required")
    AllocationReview(
        mandate="finite",
        posted_contribution=0,
        opening=settled_book,
        settled=confirmed_settled,
        alternatives=(purchase,),
    )
    paid = sale.friction + sale.tax_reserve
    cost = paid + purchase.friction + purchase.tax_reserve
    book = {p.asset: p.value for p in review.opening.holdings}
    book[old.asset] -= old.value
    if (
        {k: v for k, v in book.items() if v} != {p.asset: p.value for p in settled_book.holdings}
        or not isclose(
            settled_book.cash, review.opening.cash + old.value - paid, rel_tol=0, abs_tol=1e-8
        )
        or confirmed_settled > review.settled + old.value - paid + 1e-8
    ):
        raise ValueError("settled path requires unchanged marks and no other flows")
    debit = new.value + purchase.friction + purchase.tax_reserve
    remaining = settled_book.cash - debit
    forgone = old.value * incumbent_return
    hold = old.value + forgone + review.opening.cash * (1 + cash_return)
    switch = (
        new.value * (1 + replacement_return) + remaining * (1 + cash_return) - terminal_tax_delta
    )
    hurdle = (hold + terminal_tax_delta - remaining * (1 + cash_return)) / new.value - 1
    return dict(
        no_action=hold,
        switch=switch,
        delta=switch - hold,
        remaining_cash=remaining,
        remaining_settled=confirmed_settled - debit,
        friction_and_reserves=cost,
        forgone_gain=forgone,
        break_even_return=hurdle,
        excess_hurdle=hurdle - incumbent_return,
        unknowns=["actual returns", "actual taxes", "price moves during settlement"],
    )
