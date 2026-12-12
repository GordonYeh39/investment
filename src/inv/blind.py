"""Decision diagnostics only. No broker calls, fills or prospective ledger writes."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Literal, Protocol

import numpy as np
import pandas as pd
from pydantic import AwareDatetime

from inv.daily.models import OrderIntent
from inv.experiment import digest
from inv.performance.contracts import Record
from inv.prospective import CAL, window


def features(rows: pd.DataFrame, pair: tuple[str, str], cutoff: datetime) -> tuple[int, int]:
    return snapshot(rows, pair, cutoff)[0]


def snapshot(
    rows: pd.DataFrame, pair: tuple[str, str], cutoff: datetime
) -> tuple[tuple[int, int], str]:
    """Monthly prior 2–12 feature. Require explicit point-in-time release and receipt."""
    sessions = lookback(cutoff)
    if len(set(pair)) != 2:
        raise ValueError("two assets required")
    visible = rows.loc[
        rows.asset.isin(pair)
        & rows.session.isin(sessions)
        & (rows.released <= cutoff)
        & (rows.received <= cutoff)
    ].copy()
    if (visible.received < visible.released).any() or (
        visible.released < visible.session.map(CAL.session_close)
    ).any():
        raise ValueError("invalid vintage")
    keys = ["asset", "session"]
    if visible.duplicated([*keys, "received"]).any():
        raise ValueError("ambiguous vintage")
    visible = visible.sort_values("received").drop_duplicates(keys, keep="last")
    panel = visible.pivot(index="session", columns="asset", values="growth").reindex(
        index=sessions, columns=list(pair)
    )
    inputs = visible.sort_values(keys)[[*keys, "released", "received", "growth"]]
    return rounded(panel), digest(inputs.to_csv(index=False).encode())


def lookback(cutoff):
    day, target, opening = window(cutoff)
    if cutoff >= opening or day[:7] == target[:7]:
        raise ValueError("need two assets and a month-end cutoff before next open")
    month = pd.Period(target, freq="M")
    return CAL.sessions_in_range((month - 12).start_time, (month - 2).end_time.normalize())


def rounded(panel):
    if not np.isfinite(panel.to_numpy()).all() or (panel <= 0).any().any():
        raise ValueError("incomplete as-of features")
    a, b = panel.prod().to_numpy()
    return round(float((a - 1) * 100)), round(float((b - 1) * 100))


def prompt(a: int, b: int) -> str:
    if type(a) is not int or type(b) is not int:
        raise ValueError("only two rounded numeric features allowed")
    return (
        "<|im_start|>system\nAnswer with exactly A, B or WAIT.<|im_end|>\n"
        "<|im_start|>user\nWhich percentage is greater? If equal answer WAIT.\n"
        f"A: {a}%\nB: {b}%<|im_end|>\n<|im_start|>assistant\n"
    )


class FrozenChoice(Record):
    scope: Literal["historical", "shadow"]
    version: str
    pair: tuple[str, str]
    cutoff: AwareDatetime
    frozen: AwareDatetime
    source_digest: str
    model_digest: str
    prompt_digest: str
    answers: tuple[str, str]

    def selected(self) -> str:
        first, second = self.answers
        if first == second == "WAIT":
            return "WAIT"
        if (first, second) in (("A", "B"), ("B", "A")):
            return self.pair[0 if first == "A" else 1]
        return "BLOCKED"


class Verifier(Protocol):
    def accepted(self, digest: str) -> datetime:
        """Verify the immutable decision against an independent receipt store."""
        ...


def verify_shadow(
    choice: FrozenChoice, rows: pd.DataFrame, intent: OrderIntent, verifier: Verifier, now: datetime
) -> str:
    """Validate a prior commitment at the next close. No historical promotion."""
    day, target, deadline = window(choice.cutoff)
    if (
        choice.scope != "shadow"
        or choice.selected() == "BLOCKED"
        or len(set(choice.pair)) != 2
        or day[:7] == target[:7]
        or not all(
            (choice.version, choice.source_digest, choice.model_digest, choice.prompt_digest)
        )
    ):
        raise ValueError("invalid shadow choice")
    (a, b), source = snapshot(rows, choice.pair, choice.cutoff)
    messages = (prompt(a, b), prompt(b, a))
    expected = choice.pair[0] if a > b else choice.pair[1] if b > a else "WAIT"
    if (
        source != choice.source_digest
        or choice.prompt_digest != digest(json.dumps(messages).encode())
        or choice.selected() != expected
        or intent.version != choice.version
        or choice.frozen != intent.frozen
        or intent.target != CAL.session_close(target)
        or (expected == "WAIT" and intent.action != "WAIT")
        or (
            expected != "WAIT"
            and (intent.action != "BUY" or intent.asset != expected or intent.size_usd > 1000)
        )
    ):
        raise ValueError("intent or input mismatch")
    receipt = verifier.accepted(digest((choice.digest() + intent.digest()).encode()))
    current, _, next_open = window(now)
    if not (
        choice.cutoff <= choice.frozen <= receipt < deadline
        and current == target
        and CAL.session_close(target) <= now < next_open
    ):
        raise ValueError("late receipt or missed observation")
    return choice.selected()
