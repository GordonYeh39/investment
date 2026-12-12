"""Read-only benchmark-v1 review. Never infer a mark from an unfilled target."""

import json
from pathlib import Path

import pandas as pd

from inv import core_forward as pilot
from inv import prospective as p
from inv.experiment import digest
from inv.kernel import COST


def verified_history() -> list[dict]:
    """Baseline CI checks the anchor, hash chain, attempts and accounting first.

    Each subsequent frozen record required the preceding receipt. The last
    publication has no successor yet, so verify its receipt independently.
    """
    files = sorted((pilot.ROOT / "records").glob("*.json"))
    if not files:
        raise ValueError("no pilot freeze")
    # Mirror the original engine fingerprint without modifying its source.
    sources = (pilot, pilot.core, pilot.kernel, p, pilot.history)
    engine = digest(
        b"".join(Path(m.__file__).read_bytes() for m in sources)
        + Path("research.lock").read_bytes()
    )
    row, committed = p.receipt_for(files[-1], engine)
    frozen = pd.Timestamp(row["frozen"])
    if committed is None or not frozen.floor("s") <= committed < p.CAL.session_open(row["target"]):
        raise ValueError("late or unverified publication")
    return [json.loads(path.read_bytes()) for path in files[:-1]] + [row]


def summary(rows: list[dict], now: pd.Timestamp) -> str:
    """Report net liquidation wealth. This closed pilot has no external flows."""
    latest = rows[-1]
    start = rows[0]["start"]
    marks = [r for r in rows if r["marked"] is not None]
    expected = (
        p.CAL.sessions_in_range(start, latest["asof"]).strftime("%Y-%m-%d").tolist()
        if latest["asof"] >= start
        else []
    )
    if [r["marked"] for r in marks] != expected or any(r["marked"] != r["asof"] for r in marks):
        raise ValueError("missing or misaligned mark")
    cutoff, _, deadline = pilot.cutoff(now)
    lines = [
        "## Benchmark pilot · no candidate or AI performance",
        f"Validated through {latest['asof']} · first modeled close {start}",
    ]
    if cutoff > latest["asof"]:
        due = str(p.CAL.next_session(marks[-1]["marked"]).date()) if marks else start
        if cutoff > due or (cutoff == due and now >= deadline):
            raise ValueError("missed observation window; quarantine without backfill")
        lines.append(
            f"Observation due through {cutoff} before {deadline}."
            if now < deadline
            else "Window closed. Wait for the next eligible close."
        )
    if not marks:
        lines.append("PENDING · zero marks. No return or fill observed.")
        return "\n\n".join(lines)

    lines.append(f"{len(marks)} marks · {len(marks) - 1} holding intervals · USD")
    if len(marks) == 1:
        lines.append("Opening costs only. First holding return pending.")
    for name in ("cash", "spy", "core"):
        book = marks[-1]["books"][name]
        path = pd.Series([1000.0] + [r["books"][name]["nav"] for r in marks])
        nav = path.iloc[-1]
        reserve = sum(book["values"][:4]) * COST
        gap = (nav - marks[-1]["books"]["core"]["nav"]) / 1000
        daily = f"{nav / path.iloc[-2] - 1:+.3%}" if len(marks) > 1 else "pending"
        lines.append(
            f"**{name}** · NAV {nav:.2f} · last session {daily} · "
            f"since funding {nav / 1000 - 1:+.3%} · vs 60/40 {gap:+.3%} · "
            f"max drawdown {(path / path.cummax() - 1).min():.3%} · "
            f"paid {book['fees']:.2f} · exit reserve {reserve:.2f}"
        )
    return "\n\n".join(lines)


if __name__ == "__main__":
    print(summary(verified_history(), pd.Timestamp.now(tz="UTC")))
