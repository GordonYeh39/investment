"""Lifecycle v1: immutable pre-open events, one valuation per exchange close."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, timezone, timedelta
from typing import Literal

import exchange_calendars as xc
import numpy as np

from pydantic import AwareDatetime, Field, PositiveFloat, model_validator

from inv.daily import agent
from inv.ingest.point import digest
from inv.ingest.point_sources import UNIVERSE
from inv.kernel import COST
from inv.performance.contracts import Record, BatchProof
from inv.performance.evaluation import evaluate, Path as ReturnPath
from inv.performance.providers import Bundle, Reference
from inv.prospective import CAL


CONTROL_ONLY = {"life-v1-hold-VTI": "VTI", "life-v1-hold-QQQ": "QQQ"}


def horizon_calendar(day):
    """Default XNYS ends about a year ahead, too soon for 252 future sessions."""
    return xc.get_calendar("XNYS", start=day - timedelta(days=10), end=day + timedelta(days=550))


class Forecast(Record):
    target: Literal["return", "direction", "fundamental", "catalyst"]
    claim: str
    start: date
    end: date
    benchmark: Literal["sp500_tr", "cash"] = "sp500_tr"
    reference: Literal["close total return", "published event"] = "close total return"

    @model_validator(mode="after")
    def convention(self):
        if (self.target in {"catalyst", "fundamental"}) != (self.reference == "published event"):
            raise ValueError("wrong forecast reference")
        return self

    direction: Literal[-1, 0, 1] | None = None
    estimate: float | None = None
    interval: tuple[float, float] | None = None


class Thesis(Record):
    opportunity: str
    parent: str | None = None
    asset: str
    support: str
    contrary: str
    scenarios: str
    downside: str
    entry_from: date
    entry_until: date
    condition: str
    horizon: str
    exit: str
    invalidation: str
    funding: Literal["settled cash"] = "settled cash"
    alternative: Literal["cash", "sp500_tr"] = "cash"
    status: Literal["watch", "rejected", "invalidated"] = "watch"
    prediction: Forecast


class Instruction(Record):
    opportunity: str
    action: Literal["BUY", "SELL"]
    size_usd: PositiveFloat
    # Observed condition at the previous close, never a limit fill.
    max_prior_close: PositiveFloat | None = None


class Batch(Record):
    policy: str
    packet: str = Field(pattern="^[0-9a-f]{64}$")
    frozen: AwareDatetime
    target: date
    theses: tuple[Thesis, ...] = ()
    orders: tuple[Instruction, ...] = ()
    rationale: str

    @model_validator(mode="after")
    def coherent(self):
        if (
            not CAL.session_close(CAL.previous_session(self.target))
            <= self.frozen
            < CAL.session_open(self.target)
        ):
            raise ValueError("outside pre-open decision window")
        # Single-fund reference policies do not expand the AI mandate.
        reference = CONTROL_ONLY.get(self.policy)
        allowed = {reference} if reference else UNIVERSE
        for t in self.theses:
            f = t.prediction
            calendar = CAL if f.end <= CAL.last_session.date() else horizon_calendar(f.end)
            if (
                t.asset not in allowed
                or t.entry_until < t.entry_from
                or not self.target <= f.start < f.end
                or not (
                    CAL if f.start <= CAL.last_session.date() else horizon_calendar(f.start)
                ).is_session(f.start)
                or not calendar.is_session(f.end)
                or (f.interval and f.interval[1] < f.interval[0])
            ):
                raise ValueError("invalid thesis or prediction dates")
        return self


@dataclass
class Lot:
    thesis: Thesis
    status: str
    units: float = 0
    basis: float = 0
    deployed: float = 0
    realized: float = 0
    income: float = 0
    entered: date | None = None
    exited: date | None = None


def values(lots, cash, prices):
    v = {"cash": cash}
    for lot in lots.values():
        if lot.units:
            k = lot.thesis.asset
            v[k] = v.get(k, 0.0) + lot.units * prices[k]
    return v


def execute(lots, cash, orders, day, prior, prices):
    """Process frozen sequence. Sale proceeds enter NAV but cannot fund today's buys."""
    available = cash
    results = []
    # For a fully funded unlevered book, total one-side turnover <= opening NAV:
    # purchases use opening cash and sales can only use opening inventory.
    floor = sum(values(lots, cash, prices).values()) * (1 - COST)
    traded = {}
    for b, i, d, frozen_thesis in orders:
        key = d.opportunity
        lot = lots[key]
        t = lot.thesis
        k = t.asset
        buy = d.action == "BUY"
        price = float(prices[k])
        reason = None
        amount = 0.0
        if k in traded and traded[k] != d.action:
            reason = "opposing instructions at one close"
        elif buy and (
            lot.status in {"closed", "expired", "rejected", "invalidated"}
            # A later pre-open batch cannot relax the original order window.
            or not frozen_thesis.entry_from <= day <= frozen_thesis.entry_until
            or not t.entry_from <= day <= t.entry_until
        ):
            reason = "inactive or outside entry window"
        elif buy and d.max_prior_close is not None and prior[k] > d.max_prior_close:
            reason = "prior close condition"
        elif buy:
            v = values(lots, cash, prices)
            limit = 0.10 if k in agent.STOCKS else 0.25 if k in agent.SECTORS else 1.0
            capacity = max(0.0, limit * floor - v.get(k, 0))
            amount = min(d.size_usd, available / (1 + COST), capacity)
            if amount < d.size_usd:
                reason = "cash" if available / (1 + COST) <= capacity else "concentration"
        else:
            amount = min(d.size_usd, lot.units * price)
            if amount < d.size_usd:
                reason = "inventory"
        if 0 < amount < 1e-9:
            reason = "below accounting precision"
            amount = 0.0
        fee = amount * COST
        impact = (-amount if buy else amount) - fee
        qty = amount / price
        if amount:
            traded[k] = d.action
            if buy:
                available = max(0.0, available + impact)
                lot.entered = lot.entered or day
                lot.units += qty
                lot.basis -= impact
                lot.deployed -= impact
                lot.status = "active"
            else:
                fraction = min(1.0, amount / (lot.units * price))
                lot.realized += impact - lot.basis * fraction
                lot.basis *= 1 - fraction
                lot.units *= 1 - fraction
                if not lot.units:
                    lot.exited = day
                    lot.status = "closed"
                elif lot.status != "invalidated":
                    lot.status = "partially exited"
            cash = max(0.0, cash + impact)
        results.append(
            dict(
                order=f"{b.digest()}/{i}",
                decision=b.digest(),
                packet=b.packet,
                opportunity=key,
                asset=k,
                side=d.action,
                requested=d.size_usd,
                unfilled=d.size_usd - amount,
                reason=reason,
                fill=None
                if not amount
                else dict(
                    at=CAL.session_close(day).isoformat(),
                    price=price,
                    quantity=qty,
                    fraction=None if buy else fraction,
                    notional=amount,
                    cost=fee,
                    cash_impact=impact,
                ),
            )
        )
    return cash, results


def score(predictions, gross, end, events):
    out = []
    for b, t in predictions:
        f = t.prediction
        row = dict(
            id=digest([b.digest(), t.digest()]),
            opportunity=t.opportunity,
            packet=b.packet,
            decision=b.digest(),
            forecast_at=b.frozen.isoformat(),
            thesis=t.digest(),
            evaluation_end=f.end.isoformat(),
            state="pending",
        )
        out.append(row)
        if f.end > end:
            continue
        period = gross.loc[str(f.start) : str(f.end)].iloc[1:]
        row["benchmark_return"] = float(period[f.benchmark].prod() - 1)
        row["state"] = "matured"
        if f.target in {"fundamental", "catalyst"}:
            event = events.get(row["id"]) or {}
            observed = event.get("observed")
            source = event.get("source")
            value = event.get("outcome")
            # False and zero are observations. Empty, non-finite or ungrounded values are not.
            numeric = type(value) in (int, float) and np.isfinite(value)
            categorical = f.target == "catalyst" and (
                isinstance(value, bool) or (isinstance(value, str) and value.strip())
            )
            if not (
                isinstance(observed, datetime)
                and observed.utcoffset() is not None
                and CAL.session_close(f.start) <= observed <= CAL.session_close(f.end)
                and isinstance(source, str)
                and source.strip()
                and (numeric or categorical)
            ):
                row["state"] = "missing"
                continue
            row.update(evidence=source, observed=observed.isoformat(), outcome=value)
            if f.target == "catalyst":
                continue
            actual = float(value)
        else:
            actual = float(period[t.asset].prod() - 1)
        row["actual"] = actual
        if f.direction is not None:
            row["direction_correct"] = bool(np.sign(actual) == f.direction)
        if f.estimate is not None:
            row["error"] = actual - f.estimate
        if f.interval:
            row["covered"] = f.interval[0] <= actual <= f.interval[1]
    return out


def attribution(rows, returns, lots):
    """Shadow the same cash budgets and sell fractions, never fund hypothetical trades."""
    for key, lot in lots.items():
        k = lot.thesis.asset
        balances = {name: 0.0 for name in returns if not name.startswith("asset:")}
        realized = balances.copy()
        for i, row in enumerate(rows):
            if key not in row["positions"]:
                continue
            pos = row["positions"][key]
            for name in balances:
                r = returns[name]
                balances[name] *= 1 + r[i]
                for x in row["orders"]:
                    f = x["fill"]
                    if x["opportunity"] != key or not f:
                        continue
                    fee = COST if name == "SPY" else 0.0
                    if x["side"] == "BUY":
                        budget = -f["cash_impact"]
                        balances[name] += budget / (1 + fee)
                        realized[name] -= budget
                    else:
                        sale = balances[name] * f["fraction"]
                        realized[name] += sale * (1 - fee)
                        balances[name] -= sale
            if not pos["deployed"]:
                continue
            match = {name: float(balances[name] + realized[name]) for name in balances}
            pos.update(
                matched_pnl=match,
                net_return=pos["pnl"] / pos["deployed"],
                selection_vs_spy=pos["pnl"] - match["SPY"],
                half_size_pnl=(pos["pnl"] + match["cash"]) / 2,
            )
            # One-close delay for each entry or sale: change in wealth at the next close.
            # Keep these local contrasts separate from the cumulative substitution.
            if i:
                for x in rows[i - 1]["orders"]:
                    f = x["fill"]
                    if x["opportunity"] == key and f:
                        gain = returns["asset:" + k][i]
                        factor = 1 + returns["cash"][i]
                        if x["side"] == "BUY":
                            pos.setdefault("timing", {})[x["order"]] = f["notional"] * (
                                1 + gain - factor
                            )
                        else:
                            pos.setdefault("exit", {})[x["order"]] = f["cash_impact"] * (
                                factor - 1 - gain
                            )


def run(
    plan,
    pin,
    batches,
    packets,
    gross,
    prices,
    *,
    extras=(),
    trust=None,
    events=None,
    dividends=None,
    outcomes=None,
):
    """Replay a full verified prefix. Index gross by session, including 252 trailing factors."""
    dividends = dividends or {}
    outcomes = outcomes or {}
    forward = plan.scope == "forward"
    if plan.scope == "actual" or plan.digest() != pin or not plan.version.startswith("life-v1-"):
        raise ValueError("wrong lifecycle mandate")
    expected_plan = agent.mandate(
        plan.start, plan.end, plan.scope, [r.binding for r in extras]
    ).model_copy(update={"version": plan.version})
    if plan != expected_plan:
        raise ValueError("changed controls")
    if forward and trust is None:
        raise ValueError("missing trusted receipts")
    days = CAL.sessions_in_range(plan.start, plan.end)
    expected = CAL.sessions_in_range(CAL.session_offset(days[0], -251), days[-1])
    assets = {t.asset for b in batches for t in b.theses}
    if (
        not days.equals(prices.index)
        or not gross.index.equals(expected)
        or not assets <= set(prices)
        or not assets | {"SPY", "IEF", "sp500_tr", "cash"} <= set(gross)
        or not np.isfinite(gross.values).all()
        or not np.isfinite(prices.values).all()
        or (prices.values <= 0).any()
        or (gross.values <= 0).any()
    ):
        raise ValueError("missing or invalid valuation")
    if forward and (CAL.session_close(days[-1]) > datetime.now(timezone.utc)):
        raise ValueError("future close")
    queue = {}
    ids = set()
    if not prices.columns.is_unique or not gross.columns.is_unique:
        raise ValueError("duplicate instrument")
    for b in sorted(batches, key=lambda x: (x.frozen, x.digest())):
        packet = packets[b.packet]
        if (
            b.policy != plan.version
            or b.digest() in ids
            or b.target <= plan.start
            or b.target > plan.end
            or digest(packet) != b.packet
            or packet["session"] != str(b.target)
            or packet["kind"] != ("premarket" if forward else "reconstruction")
            or datetime.fromisoformat(packet["cutoff"]) > b.frozen
        ):
            raise ValueError("unbound or duplicate decision")
        ids.add(b.digest())
        queue.setdefault(b.target, []).append(b)
    if forward:
        if set(outcomes) != {str(day.date()) for day in days[1:]} or not trust.verify_inputs(
            plan, batches, packets, gross, prices, outcomes, events or {}
        ):
            raise ValueError("unverified batch or valuation")
    opening = agent.funded(plan).book.holdings.snapshots[0]
    paths = {k: [opening] for k in ("candidate", "passive", "non_ai")}
    controls = {k: np.array([0.0, 0.0, 0.0, 0.0, 1000.0]) for k in ("passive", "non_ai")}
    lots = {}
    forecasts = []
    rows = []
    cash = 1000.0
    interest = 0.0
    for i, stamp in enumerate(days[1:], 252):
        day = stamp.date()
        at = CAL.session_close(day)
        prior = prices.iloc[i - 252]
        px = prices.loc[stamp]
        row = gross.iloc[i]
        for asset in assets:
            dividend = dividends.get((day, asset), 0.0)
            if dividend < 0 or not np.isclose(
                prior[asset] * row[asset], px[asset] + dividend, rtol=0, atol=1e-7
            ):
                raise ValueError("missing or inconsistent income or corporate action")
        orders = []
        decisions = queue.get(day, [])
        for b in decisions:
            for t in b.theses:
                old = lots.get(t.opportunity)
                if old:
                    if (
                        old.thesis.digest() == t.digest()
                        or old.thesis.digest() != t.parent
                        or old.thesis.asset != t.asset
                        or old.status in {"closed", "expired", "rejected", "invalidated"}
                    ):
                        raise ValueError("invalid parent")
                    old.thesis = t
                    if t.status != "watch":
                        if old.units and t.status == "rejected":
                            raise ValueError("cannot reject held asset")
                        old.status = t.status
                elif t.parent:
                    raise ValueError("missing parent")
                else:
                    lots[t.opportunity] = Lot(t, t.status)
                forecasts.append((b, t))
            for j, d in enumerate(b.orders):
                if d.opportunity not in lots:
                    raise ValueError("unknown opportunity")
                orders.append((b, j, d, lots[d.opportunity].thesis))
        preview = deepcopy(lots)
        funds, _ = execute(preview, cash, orders, day, prior, prior)
        v = values(preview, funds, prior)
        h = gross.iloc[i - 252 : i]
        if h.SPY.var() <= 0:
            raise ValueError("undefined control beta")
        beta = sum(v[k] * h[k].cov(h.SPY) for k in v if k != "cash") / (
            h.SPY.var() * sum(v.values())
        )
        accrual = cash * (row.cash - 1)
        cash += accrual
        interest += accrual
        income = {}
        for key, lot in lots.items():
            k = lot.thesis.asset
            if lot.units:
                # Split-normalized prices. Reinvest verified distributions at close.
                pay = lot.units * dividends.get((day, k), 0.0)
                if pay > 1e-8:
                    income[key] = float(pay)
                    lot.income += pay
                    lot.basis += pay
                    lot.units += pay / px[k]
        cash, results = execute(lots, cash, orders, day, prior, px)
        v = values(lots, cash, px)
        volume = sum(x["fill"]["notional"] for x in results if x["fill"])
        paths["candidate"].append(agent.mark(at, v, volume))
        agent.control_marks(controls, paths, row, at, stamp, i, beta)
        positions = {}
        for key, lot in lots.items():
            if lot.status == "watch" and day >= lot.thesis.entry_until:
                lot.status = "expired"
            value = lot.units * px[lot.thesis.asset]
            unrealized = value - lot.basis
            net = lot.realized + unrealized + lot.income
            positions[key] = dict(
                asset=lot.thesis.asset,
                thesis=lot.thesis.digest(),
                entered=str(lot.entered) if lot.entered else None,
                exited=str(lot.exited) if lot.exited else None,
                status=lot.status,
                units=lot.units,
                value=value,
                basis=lot.basis,
                deployed=lot.deployed,
                realized=lot.realized,
                income=lot.income,
                unrealized=unrealized,
                pnl=net,
                contribution=net / 1000,
                holding_days=((lot.exited or day) - lot.entered).days if lot.entered else 0,
            )
        nav = sum(v.values())
        if not np.isclose(
            nav, 1000 + interest + sum(p["pnl"] for p in positions.values()), rtol=0, atol=1e-7
        ):
            raise ValueError("unbalanced ledger")
        rows.append(
            dict(
                kind=plan.scope,
                day=str(day),
                policy=plan.version,
                opportunities=sorted(lots),
                decisions=[dict(id=b.digest(), **b.model_dump(mode="json")) for b in decisions],
                valuation_cost=volume * COST,
                exposure=1 - cash / nav,
                raw_beta=beta,
                orders=results,
                positions=positions,
                valued_at=at.isoformat(),
                outcome=outcomes.get(str(day)),
                close_digest=digest([px.to_dict(), row.to_dict()]),
                interest=accrual,
                distributions=income,
                cash=cash,
                nav=nav,
                predictions=score(forecasts, gross, day, events or {}),
            )
        )
    candidate = agent.book(plan, "candidate", paths["candidate"])
    refs = agent.references(plan, paths, candidate, gross, days, controls, extras)
    bundle = Bundle(
        candidate=candidate,
        references=[Reference(binding=b, data=refs[b.role]) for b in plan.cohorts],
    )

    class BoundReceipts:
        def verify(self, registered, evidence):
            proof = trust.verify(registered, evidence)
            expected_batches = [b for day in sorted(queue) for b in queue[day]]
            if (
                not isinstance(proof, BatchProof)
                or proof.batch_ids != tuple(b.digest() for b in expected_batches)
                or proof.targets != tuple(b.target for b in expected_batches)
                or tuple(r.frozen for r in proof.decisions)
                != tuple(b.frozen for b in expected_batches)
            ):
                raise ValueError("receipt batch mismatch")
            return proof

    report = (
        evaluate(plan, pin, bundle, bundle, receipts=BoundReceipts() if forward else None)
        if len(days) > 2
        else None
    )
    returns = {k: gross.loc[days[1:], k].values - 1 for k in ("cash", "sp500_tr", "SPY")}
    if "ibkr" in refs:
        returns["ibkr"] = ReturnPath(refs["ibkr"], candidate.nav.closes).r
    returns.update({"asset:" + k: gross.loc[days[1:], k].values - 1 for k in assets})
    attribution(rows, returns, lots)
    for i, row in enumerate(rows, 1):
        row["benchmarks"] = {
            name: float(1000 * np.prod(1 + r[:i])) for name, r in returns.items() if name == "ibkr"
        }
        row["benchmarks"].update({k: r.nav.values[i] for k, r in refs.items() if k != "ibkr"})
        row["summary"] = (
            f"{row['day']} · NAV ${row['nav']:.2f} · {len(row['decisions'])} batches · {sum(x['fill'] is not None for x in row['orders'])} fills"
        )
    return rows, report
