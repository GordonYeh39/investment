"""Daily close-to-close USD evaluation. Never mutates a portfolio or a ledger."""

from __future__ import annotations

import hashlib
import math
from datetime import timedelta
from typing import Literal

import empyrical as ep
import exchange_calendars as xc
import numpy as np
import pyxirr
from dateutil.relativedelta import relativedelta
from scipy.stats import linregress

from .contracts import (
    INCUMBENTS,
    BenchmarkDataProvider,
    BatchProof,
    Book,
    Index,
    Plan,
    PortfolioDataProvider,
    ReceiptVerifier,
    Record,
    Role,
    Scope,
)
from .providers import combined

YEAR = 252
BASE = 1000.0


class Performance(Record):
    twr: float
    wealth: float
    period_mwr: float | None
    annual_mwr: float | None
    sharpe: float | None
    sortino: float | None
    max_drawdown: float
    es05: float
    gross_turnover: float | None
    normalized_cost: float | None
    mean_exposure: float | None
    last_session_return: float | None = None


class Contrast(Record):
    role: Role
    source_scope: Scope | None
    benchmark: Performance
    excess: float
    tracking_error: float
    information_ratio: float | None
    alpha: float | None
    beta: float | None
    active_annual_ci95: tuple[float, float] | None
    fee_contribution: float
    residual: float


Status = Literal["PASS", "FAIL", "PENDING", "UNDEFINED", "EXCLUDED"]


class Checks(Record):
    scope: Status
    sample: Status
    excess: Status
    information_ratio: Status
    confidence: Status
    tracking_error: Status
    drawdown: Status
    tail_loss: Status


class Report(Record):
    plan_digest: str
    evidence_digest: str
    scope: Scope
    periods: int
    candidate: Performance
    comparisons: tuple[Contrast, ...]
    primary: Role
    criteria_met: bool
    checks: Checks | None = None  # Older archived reports carry only criteria_met.


def _mwr(times, flows, terminal) -> tuple[float | None, float | None]:
    """Report horizon return and suppress annualized investor results before one year."""
    dates = [t.date() for t in times]
    years = (dates[-1] - dates[0]).days / 365
    full_year = dates[-1] >= dates[0] + relativedelta(years=1)
    amounts = -flows.copy()
    amounts[0] = -BASE
    amounts[-1] += terminal
    # No intermediate flows. Avoid ill-conditioned annualization of short windows.
    if not amounts[1:-1].any():
        growth = amounts[-1] / BASE
        return growth - 1, growth ** (1 / years) - 1 if full_year else None
    signs = np.sign(amounts[amounts != 0])
    if signs[-1] < 0 or np.count_nonzero(np.diff(signs)) != 1:
        return None, None
    rate = pyxirr.xirr(dates, amounts, day_count=pyxirr.DayCount.ACT_365F, silent=True)
    if rate is None or not math.isfinite(rate) or rate <= -1:
        return None, None
    residual = pyxirr.xnpv(rate, dates, amounts)
    if not abs(residual) < 1e-6:
        return None, None
    period = math.expm1(math.log1p(rate) * years)
    return period, rate if full_year else None


def _ratio(value):
    return float(value) if np.isfinite(value) else None


class Path:
    def __init__(self, data: Book | Index, times, candidate=None):
        self.scope = data.scope if isinstance(data, Book) else None
        self.times = times
        nav = data.nav
        if nav.closes != times or len(nav.values) != len(times):
            raise ValueError("missing or unsynchronized close")
        values = np.array(nav.values)
        scale = BASE / values[0]
        self.flows = np.zeros(len(times))
        self.fees = np.zeros(len(times) - 1)
        self.cost = self.turnover = self.exposure = None
        if isinstance(data, Book):
            marks = data.holdings.snapshots
            if tuple(m.at for m in marks) != times or marks[0].cost or marks[0].traded:
                raise ValueError("invalid holdings window")
            for m, v in zip(marks, values):
                if not math.isclose(
                    m.cash + math.fsum(p.value for p in m.holdings), v, rel_tol=1e-10
                ):
                    raise ValueError("NAV reconciliation failed")
            self.weights = {p.asset: p.value / values[0] for p in marks[0].holdings}
            offsets = {t: i for i, t in enumerate(times) if i}
            for flow in data.external.flows:
                if flow.at not in offsets:
                    raise ValueError("flow needs a matching post-inception close")
                self.flows[offsets[flow.at]] += flow.amount
            self.r = (values[1:] - self.flows[1:]) / values[:-1] - 1
            self.flows *= scale
            self.terminal = values[-1] * scale
            fees = np.array([m.cost for m in marks[1:]])
            self.fees = fees / values[:-1]
            self.cost = fees.sum() * scale
            self.turnover = np.sum([m.traded for m in marks[1:]] / values[:-1])
            self.exposure = np.mean(1 - np.array([m.cash for m in marks[:-1]]) / values[:-1])
        else:
            self.r = values[1:] / values[:-1] - 1
            self.flows = candidate.flows
            self.terminal = BASE
            for r, f in zip(self.r, self.flows[1:]):
                self.terminal = self.terminal * (1 + r) + f
                if self.terminal <= 0:
                    raise ValueError("benchmark cannot fund withdrawal")
        if not np.all(np.isfinite(self.r)) or np.any(self.r <= -1):
            raise ValueError("nonpositive pre-flow valuation")

    def match(self, other):
        if (
            self.weights.keys() != other.weights.keys()
            or any(
                not math.isclose(w, other.weights[k], rel_tol=1e-10)
                for k, w in self.weights.items()
            )
            or not np.allclose(self.flows, other.flows, rtol=1e-10, atol=1e-9)
        ):
            raise ValueError("unmatched starting allocation or external flows")

    def metrics(self, cash):
        twr = ep.cum_returns_final(self.r)
        excess = self.r - cash
        with np.errstate(invalid="ignore", divide="ignore"):
            sharpe = (
                ep.sharpe_ratio(excess, annualization=YEAR) if np.ptp(excess) > 1e-14 else np.nan
            )
            sortino = (
                ep.sortino_ratio(excess, annualization=YEAR) if np.min(excess) < -1e-14 else np.nan
            )
        period, annual = _mwr(self.times, self.flows, self.terminal)
        return Performance(
            twr=twr,
            wealth=BASE * (1 + twr),
            period_mwr=period,
            annual_mwr=annual,
            sharpe=_ratio(sharpe),
            sortino=_ratio(sortino),
            max_drawdown=ep.max_drawdown(self.r),
            es05=ep.conditional_value_at_risk(self.r, cutoff=0.05),
            gross_turnover=self.turnover,
            normalized_cost=self.cost,
            mean_exposure=self.exposure,
            last_session_return=self.r[-1],
        )


def _interval(active, block):
    # Paired circular blocks. Bound temporary memory for multi-decade inputs.
    n = len(active)
    if n < block * 2:
        return None
    rng = np.random.default_rng(0)
    means = []
    for _ in range(32):
        starts = rng.integers(n, size=(64, math.ceil(n / block), 1))
        indices = ((starts + np.arange(block)) % n).reshape(64, -1)[:, :n]
        means.extend(active[indices].mean(axis=1) * YEAR)
    return tuple(np.quantile(means, [0.025, 0.975]))


def _compare(role, a, b, cash, block):
    active = a.r - b.r
    te = np.std(active, ddof=1) * math.sqrt(YEAR)
    alpha = beta = None
    if np.ptp(b.r - cash) > 1e-14:
        fit = linregress(b.r - cash, a.r - cash)
        beta, alpha = fit.slope, fit.intercept * YEAR
    # Exact product difference, prior candidate wealth and remaining reference growth.
    weights = np.cumprod(np.r_[1, 1 + a.r[:-1]]) * np.cumprod(np.r_[1, 1 + b.r[:0:-1]])[::-1]
    fee = weights @ (b.fees - a.fees)
    return Contrast(
        role=role,
        source_scope=b.scope,
        benchmark=b.metrics(cash),
        excess=ep.cum_returns_final(a.r) - ep.cum_returns_final(b.r),
        tracking_error=te,
        information_ratio=active.mean() * YEAR / te if te > 1e-14 else None,
        alpha=alpha,
        beta=beta,
        active_annual_ci95=_interval(active, block),
        fee_contribution=fee,
        residual=weights @ (active + a.fees - b.fees),
    )


def evaluate(
    plan: Plan,
    pinned_digest: str,
    portfolios: PortfolioDataProvider,
    benchmarks: BenchmarkDataProvider,
    *,
    receipts: ReceiptVerifier | None = None,
) -> Report:
    if plan.digest() != pinned_digest:
        raise ValueError("frozen plan mismatch")
    calendar = xc.get_calendar(
        "XNYS", start=plan.start - timedelta(days=7), end=plan.end + timedelta(days=7)
    )
    times = tuple(t.to_pydatetime() for t in calendar.closes.loc[str(plan.start) : str(plan.end)])
    if len(times) < 3 or times[0].date() != plan.start or times[-1].date() != plan.end:
        raise ValueError("require session endpoints and two returns")
    book = portfolios.portfolio(plan.version)
    if book.role != "candidate" or book.version != plan.version or book.scope != plan.scope:
        raise ValueError("candidate provenance mismatch")
    digest = hashlib.sha256(pinned_digest.encode())
    digest.update(book.digest().encode())
    a = Path(book, times)
    refs = {}
    actual = {}
    for binding in plan.cohorts:
        role = binding.role
        data = benchmarks.benchmark(binding)
        digest.update(data.digest().encode())
        if role in {"cash", "sp500_tr", "nasdaq100_tr"}:
            if not isinstance(data, Index) or data.binding != binding:
                raise ValueError("total return series required")
        else:
            expected = "actual" if role in INCUMBENTS else plan.scope
            if role == "passive" and plan.scope == "actual":
                expected = "historical"
            if (
                not isinstance(data, Book)
                or data.role != role
                or data.version != binding.version
                or data.scope != expected
            ):
                raise ValueError("benchmark provenance mismatch")
            if role in INCUMBENTS:
                actual[role] = data
            if role == "passive" and data.risk_match_method != plan.profile.risk_match_method:
                raise ValueError("passive risk mandate mismatch")
            if role == "without_ai" and (
                not book.core or book.core != data.core or data.core != plan.core_version
            ):
                raise ValueError("core policy mismatch")
        ref = Path(data, times, a)
        if (
            role == "without_ai"
            or (plan.level == "B" and role == plan.primary)
            or (plan.level == "C" and role == "combined")
        ):
            a.match(ref)
        if role in {"passive", "previous", "non_ai"} and not np.allclose(
            a.flows, ref.flows, rtol=1e-10, atol=1e-9
        ):
            raise ValueError("unmatched benchmark flows")
        refs[role] = ref
    if actual.keys() == INCUMBENTS and actual["combined"] != combined(
        actual["combined"].version, actual["ibkr"], actual["robinhood"]
    ):
        raise ValueError("combined portfolio differs from components")
    evidence = digest.hexdigest()
    if plan.scope == "forward":
        if receipts is None:
            raise ValueError("missing verified forward receipts")
        proof = receipts.verify(plan, evidence)
        opens = calendar.opens.loc[str(plan.start) : str(plan.end)]
        if (
            proof.plan_digest != pinned_digest
            or proof.evidence_digest != evidence
            or proof.registered >= opens.iloc[0]
        ):
            raise ValueError("invalid forward registration or coverage")
        targets = [t.date() for t in times[1:]]
        if plan.version.startswith("life-v1-"):
            if (
                not isinstance(proof, BatchProof)
                or len(set(proof.batch_ids)) != len(proof.decisions)
                or len(proof.batch_ids) != len(proof.decisions)
            ):
                raise ValueError("missing batch receipts")
            targets = proof.targets
        if len(targets) != len(proof.decisions):
            raise ValueError("invalid forward registration or coverage")
        windows = {
            t.date(): (close, opening)
            for t, close, opening in zip(times[1:], times, opens.iloc[1:])
        }
        for target, decision in zip(targets, proof.decisions, strict=True):
            if target not in windows:
                raise ValueError("outside registered window")
            close, opening = windows[target]
            if not close <= decision.frozen <= decision.accepted < opening:
                raise ValueError("late or backdated forward decision")
    cash = refs["cash"].r
    result = a.metrics(cash)
    limits = plan.criteria
    comparisons = tuple(_compare(role, a, b, cash, limits.block) for role, b in refs.items())
    primary = next(c for c in comparisons if c.role == plan.primary)

    def check(ok) -> Status:
        return "PASS" if ok else "FAIL"

    # Show observed risk breaches even while the sample is incomplete.
    mature = len(a.r) >= limits.min_periods
    checks = Checks(
        scope="EXCLUDED" if plan.scope == "actual" else "PASS",
        sample="PASS" if mature else "PENDING",
        excess=check(primary.excess > limits.min_excess),
        information_ratio="UNDEFINED"
        if primary.information_ratio is None
        else check(primary.information_ratio >= limits.min_ir),
        confidence="PENDING"
        if not mature or primary.active_annual_ci95 is None
        else check(primary.active_annual_ci95[0] > 0),
        tracking_error=check(primary.tracking_error <= limits.max_tracking_error),
        drawdown=check(-result.max_drawdown <= limits.max_drawdown_loss),
        tail_loss=check(-result.es05 <= limits.max_tail_loss),
    )
    return Report(
        plan_digest=pinned_digest,
        evidence_digest=evidence,
        scope=plan.scope,
        periods=len(a.r),
        candidate=result,
        comparisons=comparisons,
        primary=plan.primary,
        criteria_met=all(v == "PASS" for v in checks.model_dump().values()),
        checks=checks,
    )
