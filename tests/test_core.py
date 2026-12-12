import numpy as np
import pandas as pd
import pytest

from inv import core
from inv import core_forward as live
from inv.prospective import CAL


def test_cash_availability_and_discount():
    dates = pd.DatetimeIndex(["2026-12-11", "2026-12-14"])
    rates = pd.Series([4.0, 9.0], index=pd.DatetimeIndex(["2026-12-04", "2026-12-05"]))
    price = 100 - 4 * 91 / 360
    assert core.cash(dates, rates)[1] == pytest.approx((100 / price) ** (3 / 91))
    with pytest.raises(ValueError):
        core.cash(dates, rates.iloc[1:])


def test_self_financing_costs():
    start = np.array([500.0, 0, 0, 0, 500.0])
    out, turn = core.trade(start, np.array([0.0, 1.0, 0.0, 0.0]))
    assert out.sum() == pytest.approx(999.5 / 1.001)
    assert out.sum() + 0.001 * turn == pytest.approx(1000)
    assert turn == pytest.approx(500 + out[1])


def fixture():
    days = CAL.sessions_in_range("2024-01-02", "2026-12-31")
    frame = pd.DataFrame(1.0, index=days, columns=[*core.FUNDS, "cash"])
    frame["SPY"] = 1.001
    return frame


def test_lagged_mark_and_receipt():
    f = fixture()
    t = pd.Timestamp("2026-12-11T22:00Z")
    first = live.observe(f.loc[:"2026-12-10"], t)
    assert first["marked"] is None and first["start"] == "2026-12-14"
    assert first["pending"][0]["weights"]["trend"] == [0.25, 0, 0, 0]
    due = f.loc[:"2026-12-14"]
    later = pd.Timestamp("2026-12-15T22:00Z")
    with pytest.raises(ValueError, match="receipt"):
        live.observe(due, later, first, pd.Timestamp(first["deadline"]))
    result = live.observe(due, later, first, t)
    assert result["marked"] == "2026-12-14"
    assert result["books"]["cash"]["nav"] == 1000
    assert result["books"]["spy"]["nav"] == pytest.approx(1000 * 0.999 / 1.001)
    assert result["books"]["trend"]["fees"] == pytest.approx(result["books"]["matched"]["fees"])
    with pytest.raises(ValueError, match="missed"):
        live.observe(f.loc[:"2026-12-16"], pd.Timestamp("2026-12-17T22:00Z"), result, later)
    due = due.copy()
    due.iloc[2, 0] = 2.0
    with pytest.raises(ValueError, match="revised"):
        live.observe(due, later, first, t)


def test_month_end_and_no_lookahead():
    f = fixture()
    before = core.targets(f)
    f.iloc[-1, 0] = 0.1
    assert np.array_equal(list(before.values()), list(core.targets(f).values()))
    assert live.weights(f)["trend"][0] == 0
    nav, _, _ = core.simulate(f, "spy")
    assert nav.iloc[-1] == pytest.approx(1000 / 1.001 * f.loc[nav.index[1] :, "SPY"].prod() * 0.999)


def test_bootstrap_null():
    tests = core.inference(np.zeros((24, 2)))
    assert all(x["holm"] == 1 and x["annual_difference"] == 0 for x in tests)


def test_benchmark_only_excludes_unreviewed_candidates():
    f = fixture().loc[:"2026-12-10"]
    record = live.observe(f, pd.Timestamp("2026-12-11T22:00Z"), benchmarks_only=True)
    assert set(record["books"]) == set(record["pending"][0]["weights"]) == {"cash", "core", "spy"}
