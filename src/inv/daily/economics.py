"""Incremental USD relative to one alternative over a matched period."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Operations:
    inference: float
    subscription: float
    data: float
    compute_storage: float
    maintenance_hours: float
    setup_cash: float = 0
    setup_hours: float = 0

    def __post_init__(self):
        if not all(math.isfinite(x) and x >= 0 for x in vars(self).values()):
            raise ValueError("require known nonnegative inputs")

    def recurring(self, hourly):
        return (
            self.inference
            + self.subscription
            + self.data
            + self.compute_storage
            + self.maintenance_hours * hourly
        )


def compare(capital, years, profit_gap, active, alternative, hourly):
    """Net trading profit gap already includes fund expenses, trading costs and carry."""
    if (
        not all(map(math.isfinite, (capital, years, profit_gap, hourly)))
        or min(capital, years) <= 0
        or hourly < 0
    ):
        raise ValueError("invalid economic assumptions")
    result = {}
    for label, rate in (("cash", 0), ("time_adjusted", hourly)):
        recurring = active.recurring(rate) - alternative.recurring(rate)
        setup = (
            active.setup_cash
            - alternative.setup_cash
            + (active.setup_hours - alternative.setup_hours) * rate
        )
        drag = recurring / years / capital
        result[label] = dict(
            recurring=recurring,
            setup=setup,
            value=profit_gap - recurring,
            including_setup=profit_gap - recurring - setup,
            annual_break_even=drag,
            capital_to_cover_at_5pp=max(0.0, recurring / years) / 0.05,
            annual_gap_for_owner_goal=0.05 + drag,
        )
    return result
