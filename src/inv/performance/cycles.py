"""Offline, single-asset paper review. No broker access or forward attestation."""

from __future__ import annotations

import hashlib
import hmac
from decimal import Decimal
from pathlib import Path
from typing import Literal

import empyrical as ep
from pydantic import AwareDatetime, Field, model_validator

from inv.prospective import CAL

from .contracts import Book, Record
from .evaluation import Path as Valuations
from .providers import _read


class Close(Record):
    at: AwareDatetime
    frozen: AwareDatetime
    action: Literal["WAIT", "HOLD", "BUY", "SELL", "SHORT", "COVER"]
    units: Decimal = Field(ge=0)
    price: Decimal = Field(gt=0)
    cost: Decimal = Field(ge=0)
    dividend_per_unit: Decimal = Field(ge=0)
    borrow_available: bool = False
    borrow_cost: Decimal | None = Field(default=None, ge=0)
    actions_reconciled: Literal[True]


class Tape(Record):
    version: str = Field(min_length=1)
    asset: str = Field(min_length=1)
    ibkr_version: str = Field(min_length=1)
    short_enabled: bool = False
    closes: tuple[Close, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def sequence(self):
        last = None
        for row in self.closes:
            day = CAL.minute_to_session(row.at, direction="previous")
            previous = CAL.session_close(CAL.previous_session(day))
            if (
                row.at != CAL.session_close(day)
                or not previous <= row.frozen < CAL.session_open(day)
                or (last is not None and previous != last)
            ):
                raise ValueError("late decision or skipped close")
            last = row.at
        return self


class Cycle(Record):
    start: AwareDatetime
    end: AwareDatetime
    direction: Literal["long", "short"]
    opening_equity: Decimal
    net_pnl: Decimal
    net_return: float
    ibkr_twr: float | None
    excess: float | None
    verdict: Literal["AHEAD", "NOT_AHEAD", "NO_IBKR"]


class Review(Record):
    scope: Literal["offline"] = "offline"
    tape_digest: str
    ibkr_digest: str | None
    cycles: tuple[Cycle, ...]
    open_units: Decimal
    nav: Decimal


def position_after(position: Decimal, row: Close, short_enabled: bool) -> Decimal:
    if row.action in {"WAIT", "HOLD"}:
        if row.units or row.cost or (row.action == "WAIT" and position):
            raise ValueError("invalid non-trade")
        return position
    if not row.units:
        raise ValueError("missing quantity")
    if row.action == "BUY" and position >= 0:
        return position + row.units
    if row.action == "SELL" and row.units <= position:
        return position - row.units
    if row.action == "SHORT" and position <= 0 and short_enabled and row.borrow_available:
        return position - row.units
    if row.action == "COVER" and row.units <= -position:
        return position + row.units
    raise ValueError("unsupported action for existing position or unavailable borrow")


def evaluate_cycles(tape: Tape, ibkr: Book | None = None) -> Review:
    """From flat to flat on USD 1,000. Full equity is reserved, idle cash earns zero."""
    reference = None
    if ibkr is not None:
        if (ibkr.role, ibkr.scope, ibkr.version) != ("ibkr", "actual", tape.ibkr_version):
            raise ValueError("wrong incumbent")
        reference = Valuations(ibkr, tuple(row.at for row in tape.closes))

    cycles = []
    units = Decimal(0)
    cash = Decimal(1000)
    for i, row in enumerate(tape.closes):
        after = position_after(units, row, tape.short_enabled)
        if units < 0 and row.borrow_cost is None:
            raise ValueError("missing short carry")
        if units >= 0 and row.borrow_cost:
            raise ValueError("unexpected borrow charge")
        if not units and after:
            entry, equity = i, cash
        # Distribution belongs to the position held before this close.
        cash += units * row.dividend_per_unit - (row.borrow_cost or 0)
        cash -= (after - units) * row.price + row.cost
        nav = cash + after * row.price
        if nav <= 0 or (abs(after) > abs(units) and abs(after) * row.price > nav):
            raise ValueError("insufficient equity or leverage at entry")
        if units and not after:
            net = float(cash / equity - 1)
            # Entry is at close i0. r[i0] is the NEXT interval.
            twr = None if reference is None else float(ep.cum_returns_final(reference.r[entry:i]))
            excess = None if twr is None else net - twr
            cycles.append(
                Cycle(
                    start=tape.closes[entry].at,
                    end=row.at,
                    direction="long" if units > 0 else "short",
                    opening_equity=equity,
                    net_pnl=cash - equity,
                    net_return=net,
                    ibkr_twr=twr,
                    excess=excess,
                    verdict="NO_IBKR"
                    if twr is None
                    else "AHEAD"
                    if net > twr + 1e-12
                    else "NOT_AHEAD",
                )
            )
        units = after
    return Review(
        tape_digest=tape.digest(),
        ibkr_digest=ibkr.digest() if ibkr else None,
        cycles=cycles,
        open_units=units,
        nav=nav,
    )


class ReviewInput(Record):
    tape: Tape
    ibkr: Book | None = None


def private_review(path: Path, sha256: str) -> Review:
    """Verify a pinned owner-only export outside Git and return results in memory."""
    try:
        raw = _read(path)
        if hmac.compare_digest(hashlib.sha256(raw).hexdigest(), sha256):
            inputs = ReviewInput.model_validate_json(raw)
            return evaluate_cycles(inputs.tape, inputs.ibkr)
    except (ValueError, OSError, ArithmeticError, TypeError):
        pass
    raise ValueError("private cycle review rejected")
