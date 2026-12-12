"""Post-close only. No decision generation or imputation."""

from datetime import datetime, timezone
import math
import pandas as pd

from inv import core
from inv.daily.agent import settle
from inv.ingest.point import load, now
from inv.prospective import CAL


def factors(path, pin, instruments):
    packet = load(path, pin)
    day = packet["session"]
    cutoff = datetime.fromisoformat(packet["cutoff"])
    if packet["kind"] != "outcome" or not CAL.session_close(day) <= cutoff <= now():
        raise ValueError("require collected outcome")
    data = {
        r["identity"]: r["content"]
        for r in packet["manifest"]
        if r["status"] == "captured"
        and CAL.session_close(day) <= datetime.fromisoformat(r["retrieved"]) <= cutoff
    }
    rates = dict(data["fred/DTB3"]["observations"])
    days = CAL.sessions_in_range(CAL.previous_session(day), day)
    row = {
        "cash": core.cash(days, pd.Series(list(rates.values()), index=pd.to_datetime(list(rates))))[
            -1
        ]
    }
    closes, dividends, previous = {}, {}, {}
    for symbol in sorted(set(instruments) | {"SPY", "IEF", "^SP500TR"}):
        q = data["price/" + symbol]
        income = 0.0
        for kind, events in q["actions"].items():
            for event in events.values():
                if datetime.fromtimestamp(event["date"], timezone.utc).date().isoformat() == day:
                    if kind != "dividends" or event["amount"] < 0:
                        raise ValueError("review corporate action")
                    income += event["amount"]
        prior = q["previous_close"]
        closes[symbol] = q["close"]
        previous[symbol] = prior
        if income:
            dividends[(days[-1].date(), symbol)] = income
        if q["session"] != day or not math.isclose(
            q["close"] / (prior - income), 1 + q["adjusted_returns"]["1"], rel_tol=1e-5
        ):
            raise ValueError("unreconciled close")
        row["sp500_tr" if symbol == "^SP500TR" else symbol] = (q["close"] + income) / prior
    result = pd.DataFrame([row], index=days[-1:])
    result.attrs.update(closes=closes, previous=previous, dividends=dividends)
    return result


def advance(path, pin, plan, plan_pin, pending, prior, trust, extras=()):
    """Only append to an independently verified prefix. Existing v1 verifies receipts."""
    if plan.scope != "forward" or trust is None:
        raise ValueError("no approved forward cohort")
    row = factors(path, pin, set(prior.columns) - {"cash", "sp500_tr"})
    if row.index[-1].date() != plan.end or datetime.fromisoformat(
        load(path, pin)["cutoff"]
    ) >= CAL.session_open(CAL.next_session(plan.end)):
        raise ValueError("late or mismatched outcome")
    return settle(plan, plan_pin, pending, pd.concat([prior, row]), trust=trust, extras=extras)


def settle_lifecycle(
    plan, plan_pin, batches, packets, warmup, opening_prices, observations, trust, **kwargs
):
    """Join a verified 252-factor warmup with pinned, independently collected closes."""
    from inv.daily.lifecycle import run

    if plan.scope != "forward" or trust is None:
        raise ValueError("registration required")
    prices = [opening_prices]
    gross = [warmup]
    dividends = {}
    pins = {}
    days = CAL.sessions_in_range(plan.start, plan.end)
    for day, (path, pin) in zip(days[1:], observations, strict=True):
        obs = load(path, pin)
        frame = factors(path, pin, opening_prices.keys())
        if frame.index[-1] != day or datetime.fromisoformat(obs["cutoff"]) >= CAL.session_open(
            CAL.next_session(day)
        ):
            raise ValueError("late or missing outcome")
        for k in opening_prices:
            if not math.isclose(prices[-1][k], frame.attrs["previous"][k], rel_tol=1e-7):
                raise ValueError("revised price or split requires review")
        prices.append({k: frame.attrs["closes"][k] for k in opening_prices})
        gross.append(frame)
        dividends.update(frame.attrs["dividends"])
        pins[str(day.date())] = pin
    return run(
        plan,
        plan_pin,
        batches,
        packets,
        pd.concat(gross),
        pd.DataFrame(prices, index=days),
        trust=trust,
        outcomes=pins,
        dividends=dividends,
        **kwargs,
    )
