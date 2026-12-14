import pytest
from pydantic import ValidationError

from inv.performance.allocation import AllocationReview


def review(mandate="finite", posted=0, **changes):
    return AllocationReview.model_validate(
        dict(
            mandate=mandate,
            opening=dict(
                at="2026-01-02T21:00:00Z",
                cash=100,
                holdings=[dict(asset="A", value=60)],
                cost=0,
                traded=0,
                actions_reconciled=True,
            ),
            settled=40,
            posted_contribution=posted,
            alternatives=[
                dict(label="keep", friction=0, tax_reserve=None),
                dict(
                    label="change",
                    **(
                        {"friction": 1, "tax_reserve": 2, "buys": [dict(asset="B", value=37)]}
                        | changes
                    ),
                ),
            ],
        )
    )


def test_same_cash_across_exclusive_paths():
    assert review().alternatives[0].tax_reserve is None
    assert review("strategic", 40).settled == 40
    assert (
        review(
            "strategic", sells=[dict(asset="A", value=30)], reentry="next eligible month"
        ).settled
        == 40
    )


@pytest.mark.parametrize(
    "changes",
    [
        dict(posted=1),
        dict(mandate="strategic", posted=41),
        dict(tax_reserve=None),
        dict(sells=[dict(asset="A", value=61)]),
        dict(mandate="strategic", sells=[dict(asset="A", value=10)]),
        dict(sells=[dict(asset="A", value=60)], buys=[dict(asset="B", value=38)]),
        dict(buys=[dict(asset="B", value=20), dict(asset="C", value=20)]),
        dict(buys=[], sells=[dict(asset="A", value=40)] * 2),
    ],
)
def test_funding_gaps(changes):
    with pytest.raises(ValidationError):
        review(**changes)


def test_after_tax_liquidation_and_reentry_clock(monkeypatch):
    import numpy as np
    import pandas as pd

    monkeypatch.syspath_prepend("research")
    from flow_01 import diagnose, path

    # 251 allocations, no price change until a 10% distribution and 20% gain.
    days = pd.date_range("2005-12-31", periods=253, freq="ME")
    g = pd.DataFrame(dict(spy=1.0, bills=1.0, div=0.0), index=days)
    g.loc[days[-1], ["spy", "div"]] = [1.3, 0.1]
    marks = np.zeros(len(g), bool)
    marks[1] = True
    result = path(g, dict.fromkeys(days[1:-1], False), marks, "hold", 0.2)
    invested = 26000 / 1.001
    proceeds = invested * 1.28 * 0.999
    basis = 26000 + invested * 0.08
    assert result["net"] == pytest.approx(proceeds - 0.2 * (proceeds - basis), abs=1e-5)
    # A decline at the exit close cannot count as successfully avoided.
    g.loc[days[1], "spy"] = 0.79
    assert diagnose(g, marks)[1]["missed"] == 1


def test_contribution_example():
    from datetime import date
    from inv.performance.allocation import contribution

    r = review("strategic", 40)
    x = contribution(r, exposure_date=date(2025, 12, 31), fractions={"A": 0.5, "B": 0.25})
    assert x["keep"]["after"] == x["keep"]["before"]
    change = x["change"]
    assert change["used"] == 40 and change["remaining_settled"] == change["unallocated"] == 0
    assert change["before"]["weights"] == {"A": 60 / 160}
    assert change["after"]["weights"] == {"A": 60 / 157, "B": 37 / 157}
    assert change["after"]["cash"] == 60 and change["covered_delta"] == 9.25
    assert change["largest_weight_change"] == pytest.approx(60 / 157 - 60 / 160)
    assert contribution(r, exposure_date=None, fractions={})["change"]["after"]["missing"] == [
        "A",
        "B",
    ]
    for invalid in (review(), review("strategic", 20)):
        with pytest.raises(ValueError):
            contribution(invalid, exposure_date=None, fractions={})


def test_replacement_example():
    from inv.performance.allocation import Alternative, replacement, PortfolioSnapshot

    r = review(sells=[dict(asset="A", value=60)], buys=[])
    post = PortfolioSnapshot(
        at="2026-01-05T21:00:00Z", cash=157, holdings=(), cost=1, traded=60, actions_reconciled=True
    )
    buy = Alternative(label="switch", buys=[dict(asset="B", value=56)], friction=1, tax_reserve=0)
    args = dict(
        sale=r.alternatives[1],
        purchase=buy,
        settled_book=post,
        confirmed_settled=97,
        incumbent_return=0.1,
        replacement_return=0.2,
        cash_return=0,
        terminal_tax_delta=1,
    )
    x = replacement(r, **args)
    assert x["remaining_cash"] == 100 and x["remaining_settled"] == 40
    assert x["no_action"] == 166 and x["forgone_gain"] == 6
    assert x["switch"] == pytest.approx(166.2)
    assert x["break_even_return"] == pytest.approx(11 / 56)
    assert replacement(r, **(args | {"terminal_tax_delta": 2}))["delta"] == pytest.approx(-0.8)
    for invalid in (
        dict(confirmed_settled=40),
        dict(terminal_tax_delta=None),
        dict(settled_book=post.model_copy(update={"cash": 158})),
        dict(settled_book=r.opening),
    ):
        with pytest.raises(ValueError):
            replacement(r, **(args | invalid))
