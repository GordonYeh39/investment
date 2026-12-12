"""Offline, already-viewed market data. Never an AI decision or forward evidence."""

import json
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
from discovery_01 import CAL, END, ROOT, growth
from inv import core
from inv.daily.agent import funded, mandate, pending_paper, settle
from inv.daily.models import OrderIntent
from inv.performance.cycles import Tape, Close, evaluate_cycles

CACHE = Path(".research/agent1")
DAYS = CAL.sessions_in_range("2026-11-30", END)
SCRIPT = [
    ("WAIT", None, 0),
    ("BUY", "XLE", 100),
    ("BUY", "XLE", 50),
    ("BUY", "IWD", 100),
    ("HOLD", None, 0),
    ("SELL", "XLE", 50),
    ("SELL", "XLE", 1000),
    ("HOLD", None, 0),
    ("HOLD", None, 0),
]


def prices(path, symbol):
    raw = json.loads(path.read_bytes())["chart"]["result"][0]
    if raw["meta"]["symbol"] != symbol or raw["meta"]["currency"] != "USD":
        raise ValueError(symbol)
    dates = core.dates(raw["timestamp"])
    return pd.Series(raw["indicators"]["quote"][0]["close"], index=dates)


def market():
    dates = CAL.sessions_in_range(CAL.session_offset(DAYS[0], -251), END)
    g = pd.DataFrame({k: growth(k)[0].loc[dates] for k in ("SPY", "IEF", "XLE", "IWD")})
    tr = prices(CACHE / "%5ESP500TR", "^SP500TR")
    g["sp500_tr"] = (
        1 + tr.loc[CAL.previous_session(dates[0]) :].pct_change(fill_method=None).loc[dates]
    )
    g["cash"] = core.cash(dates, pd.read_csv(CACHE / "DTB3", index_col=0, parse_dates=True).DTB3)
    return g


def replay(g):
    paper = None
    for day, (action, key, size) in zip(DAYS[1:], SCRIPT, strict=True):
        plan = mandate(DAYS[0].date(), day.date())
        if paper is None:
            paper = funded(plan)
        d = OrderIntent(
            version=plan.version,
            frozen=paper.book.nav.closes[-1] + pd.Timedelta(hours=1),
            target=CAL.session_close(day),
            action=action,
            asset=key,
            size_usd=size,
            evidence="Retrospective operations check only",
            entry="close",
            exit="scripted",
            alternative="bills",
            risk="known outcomes",
        )
        pending = pending_paper(paper, d)
        args = plan, plan.digest(), pending, g.loc[:day]
        paper, sources, result, betas = settle(*args)
    return paper, sources, result, betas, args


def diagnostic(g, paper):
    # Independent unit ledger on the dividend-free XLE interval.
    px = prices(ROOT / "XLE", "XLE").loc[DAYS]
    np.testing.assert_allclose(px.pct_change().iloc[1:] + 1, g.XLE.loc[DAYS[1:]])
    fills = {f.at: f for f in paper.fills if f.asset == "XLE"}
    rows = []
    units = Decimal(0)
    for day, d, m in zip(DAYS[1:], paper.decisions, paper.book.holdings.snapshots[1:], strict=True):
        f = fills.get(d.target)
        price = Decimal(str(px[day]))
        action = f.side if f else ("HOLD" if units else "WAIT")
        qty = Decimal(str(f.notional)) / price if f else Decimal(0)
        if action == "SELL" and not any(p.asset == "XLE" for p in m.holdings):
            np.testing.assert_allclose(float(units * price), f.notional)
            qty = units
        units += qty if action == "BUY" else -qty
        rows.append(
            Close(
                at=d.target,
                frozen=d.frozen,
                action=action,
                units=qty,
                price=price,
                dividend_per_unit=0,
                cost=f.cost if f else 0,
                actions_reconciled=True,
            )
        )
    review = evaluate_cycles(
        Tape(asset="XLE", version=paper.book.version, ibkr_version="missing", closes=rows)
    )
    (cycle,) = review.cycles
    start, end = (pd.Timestamp(t.date()) for t in (cycle.start, cycle.end))
    print(cycle)
    print("market over cycle", g.sp500_tr.loc[start:end].iloc[1:].prod() - 1)
    print("XLE net / total purchases inc fees", float(cycle.net_pnl) / 150.15)
    marks = paper.book.holdings.snapshots
    income = sum(
        m.cash * (factor - 1) for m, factor in zip(marks[:-1], g.cash.loc[DAYS[1:]], strict=True)
    )
    iwd = 100 * g.IWD.loc[DAYS[5:]].prod() - 100.10
    np.testing.assert_allclose(
        paper.book.nav.values[-1], 1000 + float(cycle.net_pnl) + iwd + income, rtol=0, atol=1e-9
    )
    print("IWD open P&L", iwd, "bill income", income)
    for i, d in enumerate(paper.decisions, start=1):
        nav = paper.book.nav.values
        gap = nav[i + 1] / nav[i] - g.sp500_tr[DAYS[i + 1]] if i + 1 < len(nav) else None
        print(d.target.date(), d.action, "next portfolio gap", gap)


def audit():
    g = market()
    paper, sources, result, betas, args = replay(g)
    assert replay(g)[:4] == (paper, sources, result, betas)
    report = result.report
    plan, pin, pending, _ = args
    tr = prices(CACHE / "%5ESP500TR", "^SP500TR")
    np.testing.assert_allclose(sources["sp500_tr"].nav.values, 1000 * tr.loc[DAYS] / tr[DAYS[0]])
    np.testing.assert_allclose(
        paper.book.nav.values[2], paper.book.nav.values[1] * g.cash[DAYS[2]] - 0.10
    )
    late = pending.decisions[-1].model_copy(update={"frozen": CAL.session_open(DAYS[-1])})
    delayed = pending.model_copy(update={"decisions": pending.decisions[:-1] + (late,)})
    revised = pending.decisions[1].model_copy(update={"size_usd": 99})
    changed = pending.model_copy(
        update={"decisions": pending.decisions[:1] + (revised,) + pending.decisions[2:]}
    )
    forward = mandate(plan.start, plan.end, "forward")
    for inputs in [
        (plan, pin, delayed, g),
        (plan, pin, changed, g),
        (plan, pin, pending, g.iloc[:-1]),
        (forward, forward.digest(), pending, g),
    ]:
        try:
            settle(*inputs)
        except ValueError as e:
            print("rejected", e)
        else:
            raise AssertionError("invalid evidence accepted")
    print(
        report.candidate,
        "vol",
        np.std(pd.Series(paper.book.nav.values).pct_change().dropna(), ddof=1) * np.sqrt(252),
    )
    for c in report.comparisons:
        print(c.role, c.benchmark.wealth, c.excess)
    print("daily NAV", paper.book.nav.values, "beta", betas)
    diagnostic(g, paper)
    for k in ["SPY", "IWD", "XLE", "IEF", "sp500_tr"]:
        print(k, g[k].tail(5).prod() - 1, g[k].tail(21).prod() - 1)
    print("decision feedback", result.latest)
    return paper, sources, result


if __name__ == "__main__":
    audit()
