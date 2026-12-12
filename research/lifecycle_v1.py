"""Run with the same private Yahoo/FRED files as portfolio_v1. Scripted operations only."""

from pathlib import Path
import argparse

import numpy as np
import pandas as pd
from portfolio_v1 import DAYS, prices, ROOT, market, CAL

from inv.daily import agent
from inv.daily.lifecycle import Batch, Thesis, run
from inv.daily.archive import publish, retrieve
from inv.ingest.point import digest


def scenario(px):
    packets = {}
    batches = []
    policy = "life-v1-replay"

    def add(i, orders=(), theses=(), minute=1):
        prior = DAYS[i - 1]
        day = DAYS[i].date()
        at = CAL.session_close(prior)
        packet = dict(
            session=str(day),
            kind="reconstruction",
            cutoff=at.isoformat(),
            close=px.loc[prior].to_dict(),
        )
        pin = digest(packet)
        packets[pin] = packet
        batches.append(
            Batch(
                policy=policy,
                packet=pin,
                frozen=at + pd.Timedelta(minutes=minute),
                target=day,
                theses=theses,
                rationale="Prescribed historical accounting check",
                orders=[
                    dict(opportunity=k, action=side, size_usd=size, max_prior_close=cap)
                    for k, side, size, cap in orders
                ],
            )
        )

    def idea(key, asset, start, end, until, parent=None):
        return Thesis(
            opportunity=key,
            asset=asset,
            parent=parent,
            support="Prior close in reconstructed packet",
            contrary="No point-in-time issuer research",
            scenarios="Scripted positive direction for scoring only",
            downside="Loss of invested capital",
            entry_from=DAYS[start].date(),
            entry_until=DAYS[until].date(),
            condition="Prior observed close qualifies unless capped",
            horizon="Through specified review",
            exit="Scripted reduction or end of test",
            invalidation="Missing thesis evidence",
            prediction=dict(
                start=DAYS[start].date(),
                end=end,
                target="direction",
                claim="Signed total return to review close",
                direction=1,
            ),
        )

    a = idea("energy", "XLE", 2, DAYS[9].date(), 5)
    b = idea("value", "IWD", 2, "2026-12-18", 5)
    c = idea("market", "SPY", 2, DAYS[6].date(), 2)
    add(2, [("energy", "BUY", 100, None), ("value", "BUY", 150, None)], [a, b])
    add(2, [("market", "BUY", 75, 1)], [c], 2)
    add(3, [("energy", "BUY", 50, None)])
    revision = idea("energy", "XLE", 4, "2026-12-16", 5, a.digest()).model_copy(
        update={
            "scenarios": "Scripted revision, downside risk increased",
            "prediction": a.prediction.model_copy(
                update={
                    "direction": -1,
                    "start": DAYS[4].date(),
                    "end": pd.Timestamp("2026-12-16").date(),
                }
            ),
        }
    )
    add(4, theses=[revision])
    add(6, [("energy", "SELL", 50, None)])
    add(7, [("energy", "SELL", 1000, None)])
    return policy, batches, packets


def audit(root):
    g = market()
    px = pd.DataFrame({k: prices(ROOT / k, k).loc[DAYS] for k in ["XLE", "IWD", "SPY"]})
    policy, batches, packets = scenario(px)
    plan = agent.mandate(DAYS[0].date(), DAYS[-1].date()).model_copy(update={"version": policy})
    rows, report = run(plan, plan.digest(), batches, packets, g, px)
    assert rows[0]["orders"] == [] and len(rows[1]["decisions"]) == 2
    assert rows[1]["orders"][2]["fill"] is None
    assert rows[5]["positions"]["energy"]["status"] == "partially exited"
    assert rows[6]["positions"]["energy"]["status"] == "closed"
    assert rows[6]["predictions"][0]["state"] == "pending"
    assert rows[-1]["predictions"][0]["state"] == "matured"
    assert rows[-1]["positions"]["value"]["status"] == "active"
    assert rows[-1]["positions"]["market"]["status"] == "expired"
    # Independent self-financing check on this dividend-free slice.
    cash = 1000.0
    units = {k: 0.0 for k in px}
    np.testing.assert_allclose(px.pct_change().iloc[1:] + 1, g.loc[DAYS[1:], px.columns])
    for row, day in zip(rows, DAYS[1:], strict=True):
        cash *= g.cash[day]
        for x in row["orders"]:
            if f := x["fill"]:
                sign = 1 if x["side"] == "BUY" else -1
                units[x["asset"]] += sign * f["quantity"]
                cash -= f["quantity"] * f["price"] * (sign + 0.001)
        np.testing.assert_allclose(
            [cash, cash + sum(units[k] * px.loc[day, k] for k in units)],
            [row["cash"], row["nav"]],
            atol=1e-8,
            rtol=0,
        )
        print(row["day"], len(row["decisions"]), len(row["orders"]), round(row["nav"], 4))
    # A longer tape must never change already observable results, including after exit.
    earlier = plan.model_copy(update={"end": DAYS[7].date()})
    prefix, _ = run(earlier, earlier.digest(), batches, packets, g.loc[: DAYS[7]], px.iloc[:8])
    assert prefix == rows[:7]
    for bad in [g.iloc[:-1], g.assign(XLE=g.XLE * 1.01)]:
        try:
            run(plan, plan.digest(), batches, packets, bad, px)
        except ValueError as exc:
            print("blocked", exc)
        else:
            raise AssertionError("invalid marks accepted")
    print(rows[-1]["positions"])
    print([(x["opportunity"], x["state"], x.get("actual")) for x in rows[-1]["predictions"]])
    print(report.candidate)
    print([(x.role, x.benchmark.wealth) for x in report.comparisons])
    for p in packets.values():
        publish(
            root,
            dict(
                kind="reconstructed-input",
                policy=policy,
                opportunities=[],
                day=p["session"],
                packet=p,
            ),
        )
    publish(
        root,
        dict(
            kind="historical-review",
            day=str(plan.end),
            policy=policy,
            opportunities=list(rows[-1]["positions"]),
            performance=report.model_dump(mode="json"),
            plan=plan.model_dump(mode="json"),
        ),
    )
    for row in rows:
        publish(root, row)
    saved = list(retrieve(root, policy=policy))
    ids = {digest(x["packet"]) for x in saved if x["kind"] == "reconstructed-input"}
    assert ids == packets.keys()
    assert all(d["packet"] in ids for x in saved for d in x.get("decisions", []))
    for state in ("pending", "matured"):
        results = list(retrieve(root, policy=policy, state=state))
        assert len(results) == 2 and all(x["packet"] in ids for x in results)
    print("verified", len(saved), len(list(retrieve(root, policy=policy, opportunity="energy"))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    audit(parser.parse_args().root)
