"""Offline USMV-01 diagnostic. See USMV-01.md for input identities and assumptions."""

import hashlib
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from inv import core
from inv.kernel import COST
from inv.performance.contracts import Binding, Index, NAVHistory
from inv.performance.cycles import Close, Tape, evaluate_cycles
from inv.performance.evaluation import Path as Portfolio
from inv.performance.evaluation import _interval
from inv.prospective import CAL

ROOT = Path(".research/dec12")
DAYS = CAL.sessions_in_range("2013-01-02", "2026-12-11")
TEST = DAYS[DAYS.year >= 2016]
TIMES = tuple(CAL.session_close(d).to_pydatetime() for d in TEST)


def data():
    frame = pd.DataFrame(index=DAYS)
    for ticker in ("USMV", "SPY"):
        frame[ticker], count = core.fund(ROOT / ticker, DAYS)
        print(ticker, count, "distributions")
    rates = pd.read_csv(ROOT / "DTB3", index_col=0, parse_dates=True)["DTB3"]
    frame["bill"] = core.cash(DAYS, rates)
    return frame


def simulate(frame):
    balances = dict.fromkeys(("USMV", "SPY", "mix"), 1000.0)
    histories = {k: [] for k in balances}
    rows = []
    cycle_results = []
    for year, block in frame.loc[TEST].groupby(TEST.year):
        vol = frame.loc[str(year - 3) : str(year - 1)].std()
        weight = min(1.0, vol.USMV / vol.SPY)
        growth = block.copy()
        growth.iloc[0] = 1.0
        growth = growth.cumprod()
        complete = year < 2026
        returns = {}
        for name, asset, risky in (
            ("USMV", "USMV", 1.0),
            ("SPY", "SPY", 1.0),
            ("mix", "SPY", weight),
        ):
            capital = balances[name]
            positions, _ = core.trade(
                np.array([0.0, 0.0, 0.0, 0.0, capital]), np.array([risky, 0.0, 0.0, 0.0])
            )
            fund = positions[0] * growth[asset]
            nav = fund + positions[-1] * growth.bill
            nav.iloc[-1] -= fund.iloc[-1] * COST
            returns[name] = nav.iloc[-1] / capital - 1
            balances[name] = nav.iloc[-1]
            histories[name].extend(nav.tolist())

        # One unit of a reinvested total-return strip, rebased at each entry.
        # Validate independently via the signed ledger including both fees.
        opening = Decimal("1000") if not cycle_results else cycle_results[-1]
        price = opening / Decimal("1.001")
        for i, (day, factor) in enumerate(growth.USMV.items()):
            action = "BUY" if not i else "SELL" if complete and i == len(block) - 1 else "HOLD"
            quote = price * Decimal(str(factor))
            rows.append(
                Close(
                    at=CAL.session_close(day),
                    frozen=CAL.session_close(CAL.previous_session(day)),
                    action=action,
                    units=int(action != "HOLD"),
                    price=quote,
                    cost=quote * Decimal(".001") if action != "HOLD" else 0,
                    dividend_per_unit=0,
                    actions_reconciled=True,
                )
            )
        cycle_results.append(quote * Decimal(".999"))
        print(year, len(block), *(round(x * 100, 3) for x in [weight, *returns.values()]))
    review = evaluate_cycles(
        Tape(version="USMV-01-history", asset="USMV-TR", ibkr_version="unavailable", closes=rows)
    )
    assert len(review.cycles) == 10 and review.open_units == 1
    for trade, balance in zip(review.cycles, cycle_results[:10], strict=True):
        assert (
            trade.verdict == "NO_IBKR"
            and abs(float(trade.net_pnl + trade.opening_equity - balance)) < 1e-7
        )
    assert abs(float(review.nav * Decimal(".999")) - balances["USMV"]) < 1e-7
    for trade in review.cycles:
        idx = TEST.year == trade.start.year
        year_nav = np.array(histories["USMV"])
        start = np.flatnonzero(idx)[0]
        initial = year_nav[start - 1] if start else 1000
        assert abs(year_nav[idx][-1] / initial - 1 - trade.net_return) < 1e-9
    for asset in ("SPY", "bill"):
        series = frame.loc[TEST, asset].copy()
        series.iloc[0] = 1.0
        path = series.cumprod() * 1000
        if asset == "SPY":
            path /= 1 + COST
            path.iloc[-1] *= 1 - COST
        histories["continuous " + asset] = path.to_list()
    return histories


def report(histories):
    # Initial funding immediately before the first fill captures opening costs.
    times = (CAL.session_close(CAL.previous_session(TEST[0])).to_pydatetime(), *TIMES)
    reference = SimpleNamespace(flows=np.zeros(len(times)))
    paths = {}
    for name, values in histories.items():
        series = Index(
            binding=Binding(role="cash" if name.endswith("bill") else "passive", version=name),
            currency="USD",
            basis="total_return",
            nav=NAVHistory(closes=times, values=[1000, *values]),
        )
        paths[name] = Portfolio(series, times, reference)
    for name, path in paths.items():
        metric = path.metrics(paths["continuous bill"].r)
        print(name, metric.wealth, metric.twr, metric.sharpe, metric.max_drawdown, metric.es05)
        print(
            "annual vol",
            path.r.std(ddof=1) * np.sqrt(252),
            "CAGR",
            (metric.wealth / 1000) ** (365.25 / (TEST[-1] - TEST[0]).days) - 1,
        )
    for name in ("SPY", "mix"):
        print(
            "descriptive paired 252-session interval vs",
            name,
            _interval(paths["USMV"].r - paths[name].r, 252),
        )
    print("through", TEST[-1], len(TEST))
    for name in ("USMV", "SPY", "DTB3"):
        print(name, hashlib.sha256((ROOT / name).read_bytes()).hexdigest())


if __name__ == "__main__":
    report(simulate(data()))
    # Conditional price and income scenarios, not probabilistic targets.
    for name, multiple, income in (
        ("USMV", 25.15, 0.0125),
        ("QUAL", 28.58, 0.009),
        ("IVV", 27.20, 0.0099),
        ("MSFT", 439.91 / (17.95 + 4.92 - 3.72), 0.98 * 4 / 439.91),
    ):
        print(
            name,
            [
                round(100 * ((1 + growth) * terminal / multiple - 1 + income - 2 * COST), 2)
                for growth, terminal in [(-0.10, 20), (0, multiple), (0.10, 27.20)]
            ],
        )
