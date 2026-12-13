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
