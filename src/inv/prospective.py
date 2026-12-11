"""On-demand prospective observations. Never walk through missing sessions."""

import io
import json
import os
import subprocess
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import exchange_calendars as xc
import httpx
import pandas as pd

from inv import history, kernel
from inv.experiment import digest, download, encode, save

ROOT = Path("prospective")
CAL = xc.get_calendar("XNYS")


def window(now):
    day = CAL.minute_to_session(pd.Timestamp(now).floor("min"), direction="previous")
    if CAL.session_close(day) > now:
        day = CAL.previous_session(day)
    target = CAL.next_session(day)
    return str(day.date()), str(target.date()), CAL.session_open(target)


def prefix(frame):
    return digest(frame.to_csv().encode())


def advance(frame, now, previous=None, committed=None):
    day, target, opening = window(now)
    if now >= opening or str(frame.index[-1].date()) != day:
        raise ValueError("outside decision window or stale inputs")
    if previous:
        if previous["target"] > day:
            raise ValueError("already frozen")
        old = previous["day"]
        if window(pd.Timestamp(previous["frozen"]))[:2] != (old, previous["target"]):
            raise ValueError("invalid prior timestamp")
        if previous["prefix"] != prefix(frame.loc[:old]):
            raise ValueError("revised historical inputs")
    flag = bool(kernel.signals(frame)[-1])
    row = {
        "day": day,
        "target": target,
        "before": opening.isoformat(),
        "frozen": now.isoformat(),
        "prefix": prefix(frame),
        "signal": flag,
        "books": {},
    }
    for version, hold in kernel.VERSIONS.items():
        book = kernel.Book()
        status = "initial"
        count = 0
        if previous:
            prior = previous["books"][version]
            book = kernel.Book(**prior["state"])
            count = prior["fills"]
            if prior["decision"] != book.decision(previous["signal"]):
                raise ValueError("inconsistent decision")
            deadline = CAL.session_open(previous["target"])
            if (
                previous["target"] != day
                or committed is None
                or not (pd.Timestamp(previous["frozen"]).floor("s") <= committed < deadline)
            ):
                if book.remaining:
                    raise ValueError("unobserved position interval: quarantine cohort")
                status = "missed"
            else:
                status = prior["decision"]
                book = book.settle(status, frame.adj.iloc[-1] / frame.adj.iloc[-2], hold)
                count += int(status in ("buy", "sell"))
        row["books"][version] = {
            "state": asdict(book),
            "nav": round(book.nav(), 2),
            "settled": status,
            "fills": count,
            "decision": book.decision(flag),
        }
    return row


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def main():
    if (
        os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("GITHUB_REF") != "refs/heads/research/experiment-runner"
    ):
        raise RuntimeError("prospective records require the runner workflow")
    run = os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    log = {"run": run, "commit": git("rev-parse", "HEAD"), "sources": {}}
    stage = "window"
    try:
        day, target, opening = window(datetime.now(timezone.utc))
        path = ROOT / "decisions" / (day + ".json")
        if path.exists():
            print("Already frozen for", day)
            return
        if datetime.now(timezone.utc) >= opening:
            print("Window closed. No simulated execution.")
            return
        engine = digest(
            Path(kernel.__file__).read_bytes()
            + Path(history.__file__).read_bytes()
            + Path(__file__).read_bytes()
        )
        previous = committed = None
        files = sorted(path.parent.glob("*.json"))
        if files:
            last = files[-1]
            previous = json.loads(last.read_bytes())
            if git("log", "-1", "--format=%P", "--", str(last)) != previous["commit"]:
                raise ValueError("decision edited or invalid parent")
            if previous["engine"] != engine:
                raise ValueError("new version required")
            committed = pd.Timestamp(git("log", "-1", "--format=%cI", "--", str(last)))
            stage = "prior workflow receipt"
            run_id, attempt = previous["run"].split("-")
            if not run_id.isdigit() or not attempt.isdigit():
                raise ValueError("invalid run id")
            receipt = (
                httpx.get(
                    f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{run_id}/attempts/{attempt}",
                    headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]},
                    timeout=20,
                )
                .raise_for_status()
                .json()
            )
            if (
                receipt["head_sha"] != previous["commit"]
                or receipt["conclusion"] != "success"
                or receipt["head_branch"] != "research/experiment-runner"
                or git("log", "-1", "--format=%ce", "--", str(last))
                != "41898282+github-actions[bot]@users.noreply.github.com"
            ):
                raise ValueError("unverified prior workflow")
            published = pd.Timestamp(receipt["updated_at"])
            if (
                not pd.Timestamp(receipt["run_started_at"])
                <= pd.Timestamp(previous["frozen"])
                <= published
            ):
                raise ValueError("timestamp outside originating run")
            if published >= CAL.session_open(previous["target"]):
                committed = None
            log["prior"] = digest(last.read_bytes())
        raw = {}
        urls = history.urls(day)
        for stage in ["SP500", "VIXCLS", *urls]:
            data = history.fetch(urls[stage]) if stage in urls else download(stage)
            log["sources"][stage] = digest(data)
            save(history.ROOT / "raw" / digest(data), data)
            raw[stage] = data
            if stage in ("SP500", "VIXCLS"):
                ref = pd.read_csv(io.BytesIO(data))
                latest = pd.to_datetime(ref.dropna().observation_date).max()
                if pd.isna(latest):
                    raise ValueError("empty reference")
                if latest < pd.Timestamp(day):
                    log["waiting"] = {
                        "series": stage,
                        "through": str(latest.date()),
                        "required": day,
                    }
                    print(
                        "WAITING",
                        stage,
                        "through",
                        latest.date(),
                        "need",
                        day,
                        "No decision or fill.",
                    )
                    return
        stage = "validation"
        frame, _ = history.market(raw, day)
        stage = "freeze"
        row = advance(frame, datetime.now(timezone.utc), previous, committed)
        save(path, encode({**row, **log, "engine": engine}))
        print("Frozen", day, "for", target)
        for v, b in row["books"].items():
            print(v, b["settled"], b["nav"], "USD, next", b["decision"])
    except Exception as exc:
        log["failure"] = [stage, type(exc).__name__]
        print("No new evidence.", stage, type(exc).__name__)
        raise
    finally:
        log["finished"] = datetime.now(timezone.utc).isoformat()
        save(ROOT / "attempts" / (run + ".json"), encode(log))


if __name__ == "__main__":
    main()
