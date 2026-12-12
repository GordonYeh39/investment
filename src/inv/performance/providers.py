"""In-memory providers and an explicitly local, read-only POSIX snapshot boundary."""

from __future__ import annotations

import hashlib
import hmac
import os
import stat
from pathlib import Path

from pydantic import model_validator

from .contracts import Binding, Book, Index, Record


class Reference(Record):
    binding: Binding
    data: Book | Index


class Bundle(Record):
    candidate: Book
    references: tuple[Reference, ...]

    @model_validator(mode="after")
    def unique(self):
        if len({r.binding.role for r in self.references}) != len(self.references):
            raise ValueError("repeated benchmark")
        return self

    def portfolio(self, version: str) -> Book:
        if version != self.candidate.version:
            raise ValueError("missing candidate")
        return self.candidate

    def benchmark(self, binding: Binding) -> Book | Index:
        for ref in self.references:
            if ref.binding == binding:
                return ref.data
        raise ValueError("missing benchmark")


def _read(path: Path) -> bytes:
    if (
        os.environ.get("CI")
        or os.environ.get("GITHUB_ACTIONS")
        or path.anchor != "/"
        or ".." in path.parts
    ):
        raise ValueError
    directory = os.open("/", os.O_DIRECTORY)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=directory)
            os.close(directory)
            directory = child
            try:
                os.stat(".git", dir_fd=directory, follow_symlinks=False)
            except FileNotFoundError:
                continue
            raise ValueError
        parent = os.fstat(directory)
        if parent.st_uid != os.getuid() or stat.S_IMODE(parent.st_mode) != 0o700:
            raise ValueError
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(path.name, flags, dir_fd=directory), "rb") as stream:
            info = os.fstat(stream.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.getuid()
                or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) not in (0o400, 0o600)
            ):
                raise ValueError
            return stream.read()
    finally:
        os.close(directory)


def private_snapshot(path: Path, sha256: str) -> Bundle:
    """Use a separately trusted digest. Never log input, path or validation exceptions."""
    try:
        raw = _read(path)
        if hmac.compare_digest(hashlib.sha256(raw).hexdigest(), sha256):
            return Bundle.model_validate_json(raw)
    except (OSError, ValueError, TypeError):
        pass
    raise ValueError("private snapshot rejected")


def combined(version: str, left: Book, right: Book) -> Book:
    """Aggregate unscaled simultaneous books. Opposite same-close transfers net out."""
    from collections import defaultdict

    from .contracts import (
        CashFlowHistory,
        Flow,
        HoldingsHistory,
        NAVHistory,
        PortfolioSnapshot,
        Position,
    )

    times = left.nav.closes
    if (
        {left.role, right.role} != {"ibkr", "robinhood"}
        or left.scope != "actual"
        or right.scope != "actual"
    ):
        raise ValueError("two distinct actual sources required")
    flows = defaultdict(float)
    for book in (left, right):
        if (
            book.nav.closes != times
            or len(book.nav.values) != len(times)
            or tuple(m.at for m in book.holdings.snapshots) != times
        ):
            raise ValueError("unaligned components")
        for f in book.external.flows:
            flows[f.at] += f.amount
    snapshots = []
    for a, b in zip(left.holdings.snapshots, right.holdings.snapshots):
        by_asset = defaultdict(float)
        for p in a.holdings + b.holdings:
            by_asset[p.asset] += p.value
        snapshots.append(
            PortfolioSnapshot(
                at=a.at,
                cash=a.cash + b.cash,
                cost=a.cost + b.cost,
                traded=a.traded + b.traded,
                actions_reconciled=True,
                holdings=tuple(Position(asset=k, value=v) for k, v in sorted(by_asset.items())),
            )
        )
    return Book(
        role="combined",
        version=version,
        scope="actual",
        currency="USD",
        basis="net_total_return",
        nav=NAVHistory(
            closes=times, values=tuple(x + y for x, y in zip(left.nav.values, right.nav.values))
        ),
        holdings=HoldingsHistory(snapshots=tuple(snapshots)),
        external=CashFlowHistory(
            flows=tuple(Flow(at=t, amount=v) for t, v in sorted(flows.items()) if v)
        ),
    )
