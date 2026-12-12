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
    for symbol in set(instruments) | {"SPY", "IEF", "^SP500TR"}:
        q = data["price/" + symbol]
        income = 0.0
        for kind, events in q["actions"].items():
            for event in events.values():
                if datetime.fromtimestamp(event["date"], timezone.utc).date().isoformat() == day:
                    if kind != "dividends" or event["amount"] < 0:
                        raise ValueError("review corporate action")
                    income += event["amount"]
        prior = q["previous_close"]
        if q["session"] != day or not math.isclose(
            q["close"] / (prior - income), 1 + q["adjusted_returns"]["1"], rel_tol=1e-5
        ):
            raise ValueError("unreconciled close")
        row["sp500_tr" if symbol == "^SP500TR" else symbol] = (q["close"] + income) / prior
    return pd.DataFrame([row], index=days[-1:])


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
