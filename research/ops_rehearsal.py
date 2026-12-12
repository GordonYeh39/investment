"""Historical operational check and unsigned registration materials. No forward writes."""

from datetime import date
import argparse
import json
from pathlib import Path
from hashlib import sha256
import subprocess

import numpy as np
from econ_01 import CACHE, panel, START
from portfolio_v1 import DAYS, ROOT, CAL, prices
from inv.daily import agent, lifecycle
from inv.daily.controls import draft
from inv.ingest.point import digest

ARMS = ("SPY", "VTI", "QQQ", "MTUM")


def plan_for(k, start, end, scope):
    return agent.mandate(start, end, scope).model_copy(update={"version": "life-v1-hold-" + k})


def package(start):
    calendar = lifecycle.horizon_calendar(start)
    if not calendar.is_session(start):
        raise ValueError("funding must be an exchange session")
    ends = calendar.sessions_window(start, 253)[1:]
    assert len(ends) == 252
    files = ["research/OPS-01.md", "research/ops_rehearsal.py", "research.lock"]
    files += [str(p) for p in sorted(Path("src/inv").rglob("*.py"))]
    arms = {}
    for k in ARMS:
        plans = [plan_for(k, start, t.date(), "forward") for t in ends]
        arms[k] = dict(
            initial_usd=1000,
            mandate=plans[-1].model_dump(mode="json"),
            prefixes={str(p.end): p.digest() for p in plans},
        )
    return dict(
        status="UNSIGNED_NOT_FUNDED",
        experiment="OPS-01",
        before=calendar.session_open(start).isoformat(),
        first_target=str(ends[0].date()),
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        content={f: sha256(Path(f).read_bytes()).hexdigest() for f in files},
        reviewer=None,
        registered=None,
        arms=arms,
    )


def rehearse():
    g = panel().rename(columns={"SP500TR": "sp500_tr"})
    start = CAL.session_offset(DAYS[0], -251)
    for k in ARMS:
        plan = plan_for(k, DAYS[0].date(), DAYS[-1].date(), "historical")
        px = prices((CACHE if k in ("VTI", "QQQ") else ROOT) / k, k).loc[DAYS].to_frame(k)
        tape = g.loc[start:, sorted({k, "SPY", "IEF", "cash", "sp500_tr"})]
        np.testing.assert_allclose(
            px[k].pct_change().iloc[1:] + 1, tape.loc[DAYS[1:], k], atol=1e-10
        )
        batches, packets = [], {}
        book = agent.funded(plan).book
        for i, stamp in enumerate(DAYS[1:], 1):
            prev = CAL.session_close(DAYS[i - 1])
            record = dict(
                kind="reconstruction",
                session=str(stamp.date()),
                cutoff=prev.isoformat(),
                prior=px.iloc[i - 1].to_dict(),
            )
            pin = digest(record)
            packets[pin] = record
            batches.append(draft(k, book, stamp.date(), pin, prev.to_pydatetime()))
            current = plan_for(k, plan.start, stamp.date(), "historical")
            rows, report = lifecycle.run(
                current, current.digest(), batches, packets, tape.loc[:stamp], px.loc[:stamp]
            )
            row = rows[-1]
            values = {k: row["positions"][plan.version]["value"], "cash": row["cash"]}
            marks = [
                *book.holdings.snapshots,
                agent.mark(CAL.session_close(stamp), values, row["valuation_cost"] / agent.COST),
            ]
            book = agent.book(plan, "candidate", marks)
        assert len(rows) == 9 and sum(len(x["orders"]) for x in rows) == 1
        assert rows[0]["orders"][0]["fill"] and row["predictions"][0]["state"] == "pending"
        assert report and all(x["decisions"] for x in rows)
        print(k, round(row["nav"], 4), row["summary"], round(row["benchmarks"]["sp500_tr"], 4))
        # Single funding buy cannot reuse sale proceeds. Bound mandate clipping separately.
        cash = 1000 * g.loc[START:, "cash"].iloc[1]
        dollars = min(1000, cash / 1.001, cash * 0.999)
        rest = cash - dollars * 1.001
        terminal = (
            dollars * g.loc[START:, k].iloc[2:].prod()
            + rest * g.loc[START:, "cash"].iloc[2:].prod()
        )
        historical = json.loads(Path("research/ECON-01.json").read_text())["results"][k]["nav"]
        print("ECON-01 buy-cap delta USD", round(terminal - historical, 6))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--package", type=date.fromisoformat)
    a = p.parse_args()
    if a.package:
        data = package(a.package)
        print(json.dumps({"digest": digest(data), "package": data}, sort_keys=True))
    else:
        rehearse()
