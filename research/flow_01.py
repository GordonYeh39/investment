"""Exploratory PERSONAL-V3. Only aggregate output, restored EXP-003 inputs."""

import json
from hashlib import sha256

import empyrical as ep
import numpy as np
import pandas as pd

from econ_01 import targets
from inv import core

PINS = {
    "SPY": "a42a86a3674c16002d425b272881e55518fe1a16ad93d65dd42bf3ee99b45e2f",
    "checkbills": "d0132be9768ad57c18a6c6a1f395ff6dfb524ab13cdbfd838992aeaff6d913e5",
}


def sample():
    for k, pin in PINS.items():
        if sha256((core.ROOT / k).read_bytes()).hexdigest() != pin:
            raise ValueError("restore frozen EXP-003 inputs")
    days = core.xc.get_calendar("XNYS", start="2004-12-31", end=core.END).sessions
    g = pd.DataFrame(index=days)
    g["spy"] = core.fund(core.ROOT / "SPY", days)[0]
    g["bills"] = core.cash(
        days, pd.read_csv(core.ROOT / "checkbills", index_col=0, parse_dates=True).DTB3
    )
    raw = json.loads((core.ROOT / "SPY").read_bytes())["chart"]["result"][0]
    p = pd.Series(raw["indicators"]["quote"][0]["close"], index=days)
    g["div"] = g.spy - p / p.shift()
    return g


def windows(g):
    # Half-open intervals of returns, starting one session AFTER the exit.
    month = g.index.month
    first = np.flatnonzero(month[1:] != month[:-1]) + 1
    levels = g.spy.cumprod().to_numpy()[first - 1]
    defensive = False
    signals = {}
    for j, i in enumerate(first):
        if g.index[i].year < 2006:
            continue
        weight = targets("trend", levels[: j + 1], False, False)
        if weight is not None:
            defensive = not weight[0]
        signals[g.index[i]] = defensive
    return signals


def diagnose(g, flags):
    price = g.spy.cumprod().to_numpy()
    price = price / price[0]
    crisis = np.zeros(len(g), bool)
    crossings = []
    peak = 0
    hit = False
    for i, v in enumerate(price):
        if v >= price[peak]:
            peak, hit = i, False
        elif hit or v <= 0.80 * price[peak]:
            if not hit:
                crossings.append(i)
                crisis[peak + 1 : i] = True
            hit = True
            crisis[i] = True
    changes = np.flatnonzero(np.diff(np.r_[False, flags]))
    periods = []
    for a in changes[::2]:
        b = next((i for i in changes if i > a), None)
        end = len(g) - 1 if b is None else b
        match = next((i for i in crossings if a < i <= end), None)
        periods.append(
            dict(
                exit=str(g.index[a].date()),
                reentry=str(g.index[b].date()) if b is not None else None,
                lead=int(match - a) if match else None,
                delay=int(b - a - price[a : b + 1].argmin()) if b is not None else None,
                spy_minus_bills=round(
                    float(price[end] / price[a] - g.bills.iloc[a + 1 : end + 1].prod()), 6
                ),
            )
        )
    return crisis, dict(
        crossings=[str(g.index[i].date()) for i in crossings],
        missed=len(crossings) - sum(x["lead"] is not None for x in periods),
        false_alarms=sum(x["lead"] is None and x["reentry"] is not None for x in periods),
        windows=periods,
    )


def path(g, signals, crisis, arm, rate):
    # Opening cash and accrued portfolio marks. Post external flow before next return.
    values = np.array([0.0, 0.0, 0.0, 0.0, 1000.0])
    basis = fees = taxes = turnover = 0.0
    returns = []
    deposits = 1000.0
    idle = []
    for i, (d, spy, bills, div) in enumerate(g.iloc[1:].itertuples(name=None), 1):
        if d in signals and i > 1:
            deposits += 100
            values[-1] += 100
        opening = values.sum()
        idle.append(values[-1] / opening)
        dividend = div * values[0]
        interest = (bills - 1) * values[-1]
        income_tax = rate * (dividend + max(interest, 0))
        taxes += income_tax
        values[0] = values[0] * spy - rate * dividend
        basis += dividend * (1 - rate)
        values[-1] += interest - rate * max(interest, 0)
        final = i == len(g) - 1
        sell = final or (arm == "exit" and signals.get(d, False))
        buy = d in signals and (arm == "hold" or not signals[d])
        if sell or buy:
            before = values.sum()
            equity = values[0]
            values, volume = core.trade(values, np.array([float(not sell), 0, 0, 0]))
            fee = volume * core.COST
            gain_tax = rate * max(0, equity - fee - basis) if sell else 0.0
            values[-1] -= gain_tax
            taxes += gain_tax
            basis = 0.0 if sell else basis + volume + fee
            turnover += volume / before
            fees += fee
            if abs(before - fee - gain_tax - values.sum()) > 1e-7 or min(values) < -1e-8:
                raise ArithmeticError("funding mismatch")
        returns.append(values.sum() / opening - 1)
    r = np.array(returns)
    if deposits != 26000 or values[0] != 0 or not np.isfinite(r).all():
        raise ValueError("incomplete path")
    if arm == "hold" and rate == 0:
        # Independent lump-by-lump terminal identity.
        growth = g.spy.iloc[::-1].cumprod().iloc[::-1] / g.spy
        expected = sum(
            (1000 if j == 0 else 100) * g.bills[d] * growth[d] for j, d in enumerate(signals)
        )
        np.testing.assert_allclose(values.sum(), expected * (1 - core.COST) / (1 + core.COST))
    out = dict(
        net=values.sum(),
        profit=values.sum() - deposits,
        twr=ep.cum_returns_final(r),
        drawdown=ep.max_drawdown(r),
        es=ep.conditional_value_at_risk(r),
        fees=fees,
        taxes=taxes,
        turnover=turnover,
        mean_cash=np.mean(idle),
        cash_days=sum(x > 0.999999 for x in idle),
        ordinary=ep.cum_returns_final(r[~crisis[1:]]),
        crisis=ep.cum_returns_final(r[crisis[1:]]),
    )
    return {k: round(float(v), 6) for k, v in out.items()}


def deferred_effects(g, signals, paths):
    """Check the untaxed gap independently by following each deposit to liquidation."""
    equity = g.spy.cumprod()
    bills = g.bills.cumprod()
    effects = {}
    for i, (d, defensive) in enumerate(signals.items()):
        if not defensive:
            continue
        resume = next((t for t, off in signals.items() if t > d and not off), None)
        if resume is None:
            raise ValueError("frozen sample must have complete windows")
        direct = equity.iloc[-1] / equity[d]
        delayed = bills[resume] / bills[d] * equity.iloc[-1] / equity[resume]
        amount = (1000 if i == 0 else 100) * g.bills[d]
        effect = amount * (delayed - direct) * (1 - core.COST) / (1 + core.COST)
        key = str(resume.date())
        effects[key] = effects.get(key, 0.0) + effect
    np.testing.assert_allclose(
        sum(effects.values()), paths["defer"]["net"] - paths["hold"]["net"], atol=2e-6
    )
    return {k: round(float(v), 2) for k, v in effects.items()}


def run():
    g = sample()
    signals = windows(g)
    g = g.loc["2005-12-30":]
    flags = pd.Series(signals).reindex(g.index, method="ffill", fill_value=False).to_numpy()
    crisis, info = diagnose(g, flags)
    info["paths"] = {
        str(rate): {k: path(g, signals, crisis, k, rate) for k in ("hold", "defer", "exit")}
        for rate in (0.0, 0.2)
    }
    info["deferred_terminal_effect_by_reentry_untaxed"] = deferred_effects(
        g, signals, info["paths"]["0.0"]
    )
    return info


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
