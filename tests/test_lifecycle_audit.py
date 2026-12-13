"""Clock boundaries on a synthetic XNYS path, without prospective claims."""

from datetime import timedelta

import numpy as np
import pandas as pd
import pytest

from inv.daily import agent
from inv.daily.lifecycle import Batch, Thesis, run, score
from inv.ingest.canonical import digest
from inv.prospective import CAL


def scenario():
    days = CAL.sessions_in_range("2026-01-05", "2026-04-06")
    start, entry, end = (days[i].date() for i in (0, 1, -1))
    plan = agent.mandate(start, end).model_copy(update={"version": "life-v1-audit"})
    packet = dict(
        session=str(entry), kind="reconstruction", cutoff=CAL.session_close(start).isoformat()
    )
    idea = Thesis(
        opportunity="watch",
        asset="SPY",
        support="example",
        contrary="example",
        scenarios="flat",
        downside="loss",
        entry_from=entry,
        entry_until=entry,
        condition="at close",
        horizon="quarter",
        exit="review",
        invalidation="invalid",
        prediction=dict(target="direction", claim="up", direction=1, start=entry, end=end),
    )
    batch = Batch(
        policy=plan.version,
        packet=digest(packet),
        frozen=CAL.session_close(start) + timedelta(minutes=1),
        target=entry,
        rationale="test",
        theses=(idea,),
        orders=[dict(opportunity="watch", action="BUY", size_usd=100)],
    )
    marks = pd.DataFrame({"SPY": 100.0}, index=days)
    warm = CAL.sessions_in_range(CAL.session_offset(start, -251), end)
    gross = pd.DataFrame({"SPY": 1.0, "IEF": 1.0, "cash": 1.0, "sp500_tr": 1.0}, index=warm)
    gross.iloc[:252, 0] += np.linspace(-0.01, 0.01, 252)
    return plan, batch, {digest(packet): packet}, gross, marks


def test_same_close_revision_cannot_unlock_frozen_buy():
    plan, b, packets, g, px = scenario()
    idea = b.theses[0]
    future = px.index[2].date()
    old = idea.model_copy(update={"entry_from": future, "entry_until": future})
    original = b.model_copy(update={"theses": (old,)})
    revision = b.model_copy(
        update={
            "theses": (idea.model_copy(update={"parent": old.digest()}),),
            "orders": (),
            "frozen": b.frozen + timedelta(minutes=1),
        }
    )
    rows, report = run(plan, plan.digest(), [revision, original], packets, g, px)
    order = rows[0]["orders"][0]
    assert order["fill"] is None and order["unfilled"] == 100 and order["reason"]
    assert all(not row["decisions"] and row["nav"] == 1000 for row in rows[1:])
    assert report.periods == len(px) - 1
    assert [x["state"] for x in rows[-2]["predictions"]] == ["pending"] * 2
    assert [x["state"] for x in rows[-1]["predictions"]] == ["matured"] * 2


@pytest.mark.parametrize("kind,value", [("fundamental", 0.0), ("catalyst", False)])
def test_event_requires_observation_and_source(kind, value):
    plan, b, _, g, _ = scenario()
    idea = b.theses[0]
    pred = idea.prediction.model_copy(
        update={"target": kind, "reference": "published event", "direction": None}
    )
    t = idea.model_copy(update={"prediction": pred})
    b = b.model_copy(update={"theses": (t,), "orders": ()})
    key = digest([b.digest(), t.digest()])
    event = dict(source="filing", observed=CAL.session_close(plan.end), outcome=value)

    def status(end, **changes):
        return score([(b, t)], g, end, {key: {**event, **changes}})[0]["state"]

    assert status(b.target) == "pending"
    assert status(plan.end) == "matured"
    assert status(plan.end, observed=event["observed"] + timedelta(seconds=1)) == "missing"
    assert status(plan.end, source=" ") == "missing"
    assert status(plan.end, outcome=None) == "missing"
    assert status(plan.end, outcome=float("nan")) == "missing"


def test_quarterly_reject_and_open_lot_survive_inactive_sessions():
    plan, b, packets, g, px = scenario()
    idea = b.theses[0]
    rejected = idea.model_copy(update={"opportunity": "skip", "status": "rejected"})
    b = b.model_copy(update={"theses": (idea, rejected)})
    rows, report = run(plan, plan.digest(), [b], packets, g, px)
    assert report.candidate.wealth == pytest.approx(999.90)
    assert all(not row["orders"] for row in rows[1:])
    end = rows[-1]
    assert end["positions"]["watch"]["status"] == "active"
    assert end["positions"]["skip"]["deployed"] == 0
    assert end["positions"]["skip"]["status"] == "rejected"
    assert len(end["predictions"]) == 2
    assert all(p["state"] == "matured" and not p["direction_correct"] for p in end["predictions"])
