"""AI Portfolio v1. Settle sealed dollar instructions on validated total-return factors."""

from datetime import datetime, timezone
from typing import Protocol

import numpy as np
import pandas as pd

from inv import core
from inv.kernel import COST
from inv.performance.contracts import (
    Binding,
    Book,
    Criteria,
    Index,
    InvestmentProfile,
    NAVHistory,
    Plan,
    PortfolioSnapshot,
    ReceiptVerifier,
)
from inv.prospective import CAL
from .models import Fill, Paper, OrderIntent
from .pipeline import check_history, _relative

STOCKS = set(
    "GS CAT AMGN MSFT V TRV UNH HD SHW AAPL JPM AXP MCD IBM GOOGL JNJ AMZN HON CVX MMM PG CRM BA MRK DIS NVDA WMT CSCO KO NKE".split()
)
SECTORS = set("XLB XLC XLE XLF XLI XLK XLP XLRE XLU XLV XLY".split())
FUNDS = set("SPY EFA IEF IWD IWF QUAL MTUM RSP IWM".split())
CONTROLS = dict(
    sp500_tr="SP500TR", cash="DTB3-7d", passive="SPY-beta252", non_ai="SPY60-IEF40-monthly"
)


class Trust(ReceiptVerifier, Protocol):
    def accepted(self, plan: Plan, digest: str) -> datetime:
        """Check approved registration, policy and model packet bound to pending Paper."""
        ...

    def published(self, pending: Paper, gross: pd.DataFrame) -> datetime:
        """Verify original observations and all prior prefixes against immutable receipts."""
        ...


def mandate(start, end, scope="historical", extra=()):
    if any(b.role not in {"ibkr", "previous"} for b in extra):
        raise ValueError("unexpected reference")
    if scope not in {"historical", "forward"}:
        raise ValueError("paper only")
    return Plan(
        version="AI-v1" if scope == "forward" else "accounting-replay-v1",
        level="A",
        scope=scope,
        start=start,
        end=end,
        primary="sp500_tr",
        profile=InvestmentProfile(
            currency="USD",
            mandate="return-seeking v1",
            nasdaq_applicable=False,
            risk_match_method=CONTROLS["passive"],
        ),
        cohorts=tuple(Binding(role=k, version=v) for k, v in CONTROLS.items()) + tuple(extra),
        previous_version=next((b.version for b in extra if b.role == "previous"), None),
        criteria=Criteria(
            min_periods=252,
            block=21,
            min_excess=0,
            min_ir=0,
            max_tracking_error=0.20,
            max_drawdown_loss=0.25,
            max_tail_loss=0.05,
        ),
    )


def order(values, d):
    """Clip to available cash, inventory and post-fee concentration headroom."""
    if d.action in {"HOLD", "WAIT"}:
        return 0.0
    key = d.asset
    if key not in STOCKS | SECTORS | FUNDS:
        raise ValueError("outside mandate")
    held = values.get(key, 0.0)
    if d.action == "SELL":
        if held <= 0:
            raise ValueError("no inventory")
        return -min(held, d.size_usd)
    limit = 0.10 if key in STOCKS else 0.25 if key in SECTORS else 1.0
    room = (limit * sum(values.values()) - held) / (1 + limit * COST)
    return max(0.0, min(room, d.size_usd, values["cash"] / (1 + COST)))


def mark(at, values, volume):
    return PortfolioSnapshot(
        at=at,
        cash=values["cash"],
        holdings=[
            dict(asset=k, value=v) for k, v in sorted(values.items()) if k != "cash" and v > 0
        ],
        traded=volume,
        cost=volume * COST,
        actions_reconciled=True,
    )


def book(plan, role, marks):
    return Book(
        role=role,
        version=CONTROLS.get(role, plan.version),
        scope=plan.scope,
        risk_match_method=CONTROLS["passive"] if role == "passive" else None,
        currency="USD",
        basis="net_total_return",
        external=dict(flows=[]),
        holdings=dict(snapshots=marks),
        nav=NAVHistory(
            closes=[m.at for m in marks],
            values=[m.cash + sum(p.value for p in m.holdings) for m in marks],
        ),
    )


def funded(plan):
    return Paper(
        book=book(plan, "candidate", [mark(CAL.session_close(plan.start), {"cash": 1000.0}, 0)]),
        decisions=[],
        fills=[],
    )


def pending_paper(paper: Paper, decision: OrderIntent) -> Paper:
    """Append one intent before the open. Archive this digest separately before settlement."""
    book = paper.book
    last = book.holdings.snapshots[-1]
    day = CAL.next_session(last.at.date())
    if (
        book.scope == "actual"
        or book.role != "candidate"
        or decision.version != book.version
        or decision.action == "BLOCKED"
        or len(paper.decisions) + 1 != len(book.nav.closes)
        or decision.target != CAL.session_close(day)
        or not last.at <= decision.frozen < CAL.session_open(day)
        or decision.action == "WAIT"
        and last.holdings
    ):
        raise ValueError("invalid pending decision")
    values = {p.asset: p.value for p in last.holdings}
    values["cash"] = last.cash
    if decision.asset and not order(values, decision):
        raise ValueError("no funded capacity")
    return paper.model_copy(update={"decisions": paper.decisions + (decision,)})


def beta(values, d, history):
    # Forecast from the pending instruction at yesterday's prices, never today's fill.
    delta = order(values, d)
    weights = values.copy()
    if delta:
        weights[d.asset] = weights.get(d.asset, 0) + delta
    spy = history.SPY.to_numpy()
    if np.var(spy) == 0:
        raise ValueError("undefined beta")
    return sum(v * np.cov(history[k], spy)[0, 1] for k, v in weights.items() if k != "cash") / (
        np.var(spy, ddof=1) * (sum(values.values()) - abs(delta) * COST)
    )


def settle(
    plan: Plan,
    pin: str,
    pending: Paper,
    gross: pd.DataFrame,
    *,
    trust: Trust | None = None,
    extras=(),
):
    """Advance one close. gross starts with 252 daily factors ending at funding."""
    if plan.digest() != pin or plan != mandate(
        plan.start, plan.end, plan.scope, [r.binding for r in extras]
    ):
        raise ValueError("mandate changed")
    days = CAL.sessions_in_range(plan.start, plan.end)
    expected = CAL.sessions_in_range(CAL.session_offset(days[0], -251), days[-1])
    if (
        not expected.equals(gross.index)
        or not gross.columns.is_unique
        or len(pending.decisions) != len(days) - 1
        or not np.isfinite(gross.values).all()
        or (gross.values <= 0).any().any()
    ):
        raise ValueError("missing or invalid observations")
    required = {"SPY", "IEF", "cash", "sp500_tr"} | {d.asset for d in pending.decisions if d.asset}
    if not required.issubset(gross.columns):
        raise ValueError("missing instrument")
    if plan.scope == "forward":
        if trust is None:
            raise ValueError("missing independent receipts")
        accepted = trust.accepted(plan, pending.digest())
        published = trust.published(pending, gross)
        if not (
            pending.decisions[-1].frozen <= accepted < CAL.session_open(days[-1])
            and CAL.session_close(days[-1]) <= published <= datetime.now(timezone.utc)
            and published < CAL.session_open(CAL.next_session(days[-1]))
        ):
            raise ValueError("late or future evidence")

    opening = funded(plan).book.holdings.snapshots[0]
    paths = {k: [opening] for k in ("candidate", "passive", "non_ai")}
    controls = {k: np.array([0.0, 0.0, 0.0, 0.0, 1000.0]) for k in ("passive", "non_ai")}
    values = {"cash": 1000.0}
    fills = []
    betas = []
    for i, (day, d) in enumerate(zip(days[1:], pending.decisions, strict=True), start=252):
        at = CAL.session_close(day)
        if d.action == "BLOCKED" or (d.action == "WAIT" and len(values) > 1):
            raise ValueError("ineligible decision")
        betas.append(beta(values, d, gross.iloc[i - 252 : i]))
        row = gross.iloc[i]
        values = {k: v * row[k] for k, v in values.items()}
        before = sum(values.values())
        delta = order(values, d)
        volume = abs(delta)
        if volume:
            values[d.asset] = values.get(d.asset, 0.0) + delta
            if not values[d.asset]:
                del values[d.asset]
            values["cash"] = max(0.0, values["cash"] - delta - volume * COST)
            fills.append(
                Fill(
                    decision_digest=d.digest(),
                    asset=d.asset,
                    side=d.action,
                    at=at,
                    notional=volume,
                    cost=volume * COST,
                )
            )
        if not np.isclose(sum(values.values()), before - volume * COST, rtol=0, atol=1e-8):
            raise ValueError("unfunded trade")
        paths["candidate"].append(mark(at, values, volume))
        control_marks(controls, paths, row, at, day, i, betas[-1])

    paper = Paper(
        book=book(plan, "candidate", paths["candidate"]), decisions=pending.decisions, fills=fills
    )
    if pending.book != book(plan, "candidate", paths["candidate"][:-1]) or pending.fills != tuple(
        f for f in fills if f.at != at
    ):
        raise ValueError("changed history")
    check_history(paper, pending)
    sources = references(plan, paths, paper.book, gross, days, controls, extras)
    result = _relative(plan, pin, {"candidate": paper}, sources, trust) if len(days) > 2 else None
    return paper, sources, result, betas


def control_marks(controls, paths, row, at, day, i, target_beta):
    for role, v in controls.items():
        v = v * np.array([row.SPY, row.IEF, 1.0, 1.0, row.cash])
        traded = 0.0
        if role == "passive" or i == 252 or day.month != CAL.previous_session(day).month:
            weights = [np.clip(target_beta, 0, 1), 0] if role == "passive" else [0.6, 0.4]
            v, traded = core.trade(v, np.array([*weights, 0.0, 0.0]))
        controls[role] = v
        paths[role].append(mark(at, dict(SPY=v[0], IEF=v[1], cash=v[-1]), traded))


def references(plan, paths, candidate, gross, days, controls, extras):
    sources = {r.binding.role: r.data for r in extras}
    for b in plan.cohorts:
        if b.role in controls:
            data = book(plan, b.role, paths[b.role])
        elif b.role in {"cash", "sp500_tr"}:
            data = Index(
                binding=b,
                currency="USD",
                basis="total_return",
                nav=NAVHistory(
                    closes=candidate.nav.closes,
                    values=1000 * np.r_[1.0, gross.loc[days[1:], b.role].cumprod()],
                ),
            )
        else:
            continue
        sources[b.role] = data
    return sources
