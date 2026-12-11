"""Forward cohort with a fixed one-session reporting lag and pre-open receipts."""

import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from inv import core, history, kernel
from inv import prospective as p
from inv.experiment import digest, encode, save

ROOT = Path("prospective/benchmark-v1")
NAMES = ("cash", "spy", "core", "equal", "trend", "matched")


def cutoff(now):
    day, target, deadline = p.window(now)
    return str(p.CAL.previous_session(day).date()), target, deadline


def weights(data: pd.DataFrame) -> dict:
    # Last completed month only, even for a mid-month cohort launch.
    month_end = data.index.month[-1] != p.CAL.next_session(data.index[-1]).month
    if month_end:
        placeholder = pd.DataFrame(
            1.0, index=[p.CAL.next_session(data.index[-1])], columns=data.columns
        )
        data = pd.concat([data, placeholder])
    trend = list(core.targets(data).values())[-1]
    return {
        "cash": [0] * 4,
        "spy": [1, 0, 0, 0],
        "core": [0.6, 0, 0.4, 0],
        "equal": [0.25] * 4,
        "trend": trend.tolist(),
        "matched": [float(trend.sum() / 4)] * 4,
    }


def observe(data: pd.DataFrame, now, prior=None, receipt=None, *, benchmarks_only=False) -> dict:
    asof, target, deadline = cutoff(now)
    if now >= deadline or str(data.index[-1].date()) != asof:
        raise ValueError("stale or late")
    launch = prior is None
    queue = []
    cohort = NAMES[:3] if benchmarks_only else NAMES
    books = {name: {"values": [0, 0, 0, 0, 1000.0], "nav": 1000.0, "fees": 0.0} for name in cohort}
    marked = None
    start = target
    if prior:
        frozen = pd.Timestamp(prior["frozen"])
        old, oldtarget, limit = cutoff(frozen)
        if (
            receipt is None
            or not frozen.floor("s") <= receipt < limit
            or (old, oldtarget) != (prior["asof"], prior["target"])
        ):
            raise ValueError("unverified prior receipt")
        if set(prior["books"]) != set(cohort):
            raise ValueError("cohort changed")
        start = prior["start"]
        if asof <= old or (
            asof >= start
            and asof != start
            and str(p.CAL.previous_session(asof).date()) != prior["marked"]
        ):
            raise ValueError("duplicate or missed mark: quarantine")
        if p.prefix(data.loc[:old]) != prior["prefix"]:
            raise ValueError("revised inputs")
        queue = prior["pending"].copy()
        books = prior["books"].copy()
        if asof >= start:
            marked = asof
            if queue and queue[0]["target"] < asof:
                raise ValueError("expired decision")
            instruction = queue.pop(0)["weights"] if queue and queue[0]["target"] == asof else {}
            for name, book in books.items():
                values = np.array(book["values"], dtype=float)
                if asof != start:
                    values *= data.iloc[-1].to_numpy()
                turnover = 0.0
                if name in instruction:
                    values, turnover = core.trade(values, np.array(instruction[name]))
                books[name] = {
                    "values": values.tolist(),
                    "fees": book["fees"] + turnover * kernel.COST,
                    "nav": float(values.sum() - values[:4].sum() * kernel.COST),
                }
    # Monthly rebalances use the last completed month and execute two sessions later.
    if launch or data.index[-1].month != p.CAL.next_session(asof).month:
        w = (
            {"cash": [0] * 4, "spy": [1, 0, 0, 0], "core": [0.6, 0, 0.4, 0]}
            if benchmarks_only
            else weights(data)
        )
        if not launch:
            w.pop("spy")
        queue.append({"target": target, "weights": w})
    return {
        "asof": asof,
        "target": target,
        "start": start,
        "marked": marked,
        "frozen": now.isoformat(),
        "deadline": deadline.isoformat(),
        "prefix": p.prefix(data),
        "pending": queue,
        "books": books,
    }


def main():
    if (
        os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("GITHUB_REF") != "refs/heads/research/experiment-runner"
    ):
        raise RuntimeError("runner only")
    run = os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    log = {"run": run, "commit": p.git("rev-parse", "HEAD")}
    stage = "window"
    try:
        asof, _, deadline = cutoff(datetime.now(timezone.utc))
        path = ROOT / "records" / (asof + ".json")
        if path.exists() or datetime.now(timezone.utc) >= deadline:
            log["status"] = "duplicate or closed"
            print(log["status"])
            return
        engine = digest(
            b"".join(
                Path(file).read_bytes()
                for file in [
                    __file__,
                    core.__file__,
                    kernel.__file__,
                    p.__file__,
                    history.__file__,
                    "research.lock",
                ]
            )
        )
        prior = receipt = None
        stage = "receipt"
        files = sorted(path.parent.glob("*.json"))
        if files:
            prior, receipt = p.receipt_for(files[-1], engine)
            log["prior"] = digest(files[-1].read_bytes())
        stage = "acquisition"
        folder = Path(".research/observations") / run
        core.acquire(folder, asof)
        log["received"] = datetime.now(timezone.utc).isoformat()
        log["sources"] = {file.name: digest(file.read_bytes()) for file in sorted(folder.iterdir())}
        stage = "validation"
        data, events = core.panel(folder, asof)
        stage = "observation"
        record = observe(data, datetime.now(timezone.utc), prior, receipt, benchmarks_only=True)
        save(path, encode({**record, **log, "engine": engine, "distributions": events}))
        log["status"] = "recorded"
        print(
            "Validated through",
            asof,
            "· first modeled close",
            record["start"],
            "· marked",
            record["marked"],
        )
        for name, b in record["books"].items():
            print(f"- {name} USD {b['nav']:.2f}")
    except Exception as exc:
        log["failure"] = [stage, type(exc).__name__]
        print("No observation", stage, type(exc).__name__)
        raise
    finally:
        log["finished"] = datetime.now(timezone.utc).isoformat()
        save(ROOT / "attempts" / (run + ".json"), encode(log))


if __name__ == "__main__":
    main()
