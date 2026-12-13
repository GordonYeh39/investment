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
