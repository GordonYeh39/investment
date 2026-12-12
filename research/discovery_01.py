"""Dated public research notebook in script form. Inputs and timing in DISCOVERY-01.md."""

import json
from pathlib import Path
from hashlib import sha256

import empyrical as ep
import numpy as np
import pandas as pd

from inv import core
from inv.kernel import COST
from inv.performance.evaluation import _interval
from inv.prospective import CAL

ROOT = Path(".research/disc")
SECTORS = "XLB XLC XLE XLF XLI XLK XLP XLRE XLU XLV XLY".split()
CONTEXT = "SPY EFA IEF IWD IWF QUAL MTUM RSP IWM".split()
END = "2026-12-11"
SLOT = 1 / len(SECTORS)


def growth(symbol, root=ROOT):
    raw = json.loads((root / symbol).read_bytes())["chart"]["result"][0]
    days = CAL.sessions_in_range("2018-06-19" if symbol == "XLC" else "2018-01-02", END)
    if (
        not days.equals(core.dates(raw["timestamp"]))
        or raw["meta"]["symbol"] != symbol
        or raw["meta"]["currency"] != "USD"
    ):
        raise ValueError(symbol)
    # Unlike EXP-003 these ETFs include 2025/26 forward splits. Yahoo prices
    # and payments are split normalized. Verify every distribution factor.
    q = raw["indicators"]
    px = core.valid(pd.Series(q["quote"][0]["close"], index=days), days)
    adj = core.valid(pd.Series(q["adjclose"][0]["adjclose"], index=days), days)
    events = raw["events"]
    splits = [
        (str(core.dates([s["date"]])[0].date()), s["splitRatio"])
        for s in events.get("splits", {}).values()
    ]
    expected = {"MGK": [("2026-04-21", "5:1")], "XLG": [("2023-07-17", "10:1")]}.get(symbol, [])
    if symbol in {"XLB", "XLE", "XLK", "XLU", "XLY"}:
        expected = [("2025-12-05", "2:1")]
    if symbol in {"IWF", "QUAL", "MTUM"}:
        expected = [("2026-04-29" if symbol == "IWF" else "2026-11-05", "4:1")]
    if splits != expected:
        raise ValueError("unreviewed split")
    div = list(events["dividends"].values())
    income = pd.Series([d["amount"] for d in div], index=core.dates([d["date"] for d in div]))
    if not income.index.is_unique or not income.index.isin(days).all() or not (income > 0).all():
        raise ValueError("income")
    income = income.reindex(days, fill_value=0)
    np.testing.assert_allclose(
        (px / (px.shift() - income)).iloc[1:], (adj / adj.shift()).iloc[1:], rtol=0, atol=1e-5
    )
    return (px + income) / px.shift(), px.iloc[-1]


# DIA issuer snapshot 10 Dec 2026. Never use these constituents in historical tests.
DIA = "GS CAT AMGN MSFT V TRV UNH HD SHW AAPL JPM AXP MCD IBM GOOGL JNJ AMZN HON CVX MMM PG CRM BA MRK DIS NVDA WMT CSCO KO NKE".split()


def filing_screen():
    results = []
    for symbol in DIA:
        recent = json.loads((ROOT / (symbol + "-filings")).read_bytes())["filings"]["recent"]
        dates = [
            d
            for d, items, form in zip(
                recent["filingDate"], recent["items"], recent["form"], strict=True
            )
            if form == "8-K" and "2.02" in items.split(",") and "2026-11-11" <= d <= END
        ]
        if not dates:
            continue
        chart = json.loads((ROOT / symbol).read_bytes())["chart"]["result"][0]
        close = pd.Series(
            chart["indicators"]["quote"][0]["close"], index=core.dates(chart["timestamp"])
        )
        last = max(dates)
        if chart["meta"]["symbol"] != symbol or str(close.index[-1].date()) != END:
            raise ValueError("stale event quote")
        start = CAL.previous_session(last)
        change = close.iloc[-1] / close.loc[start] - 1
        if not np.isfinite(change):
            raise ValueError("missing event price")
        results.append((round(100 * change, 2), symbol, last, round(close.iloc[-1], 2)))
    print("All recent Item 2.02", sorted(results))


def replay():
    paths = {}
    for symbol in SECTORS + CONTEXT:
        g, close = growth(symbol)
        paths[symbol] = g
        print(
            symbol,
            round(close, 2),
            round(100 * (g.loc["2026-01":"2026-11"].prod() - 1), 3),
            round(100 * (g.tail(5).prod() - 1), 3),
        )
    df = pd.DataFrame(paths).loc["2018-07":]
    if df.isna().any().any():
        raise ValueError("missing return")
    rates = pd.read_csv(ROOT.parent / "dec12" / "DTB3", index_col=0, parse_dates=True)["DTB3"]
    df["bill"] = core.cash(df.index, rates)
    names = ("leader", "same", "scaled", "bills")
    equity = dict.fromkeys(names, 1000.0)
    nav = {k: [1000.0] for k in names}
    cycles = []
    paid = dict.fromkeys(names, 0.0)
    for month, block in df.loc["2020":].groupby(df.loc["2020":].index.to_period("M")):
        window = df.loc[str(month - 12) : str(month - 2)]
        rank = window[SECTORS].prod().sort_values(ascending=False, kind="stable")
        top = rank.index[0]
        take = rank.iloc[0] > window.SPY.prod()
        scale = min(1.0, SLOT * window[top].std() / window.SPY.std())
        row = {"month": str(month), "asset": top if take else "WAIT"}
        for name, weight in zip(names, [SLOT if take else 0, SLOT, scale, 0], strict=True):
            # Previous exit to this entry accrues the bill return, except at inception.
            initial = equity[name]
            cash = initial * (block.bill.iloc[0] if cycles else 1.0)
            pos, volume = core.trade(
                np.array([0.0, 0.0, 0.0, 0.0, cash]), np.array([weight, 0.0, 0.0, 0.0])
            )
            sub = block[[top if name == "leader" else "SPY", "bill"]].copy()
            sub.iloc[0] = 1.0
            holdings = sub.cumprod().values * pos[[0, 4]]
            end = holdings.sum(axis=1)
            end[-1] -= COST * holdings[-1, 0]
            paid[name] += COST * (volume + (0 if str(month) == "2026-12" else holdings[-1, 0]))
            equity[name] = end[-1]
            nav[name].extend(end)
            row[name] = end[-1] / cash - 1
        cycles.append(row)
    market = df.loc["2020":, "SPY"].copy()
    market.iloc[0] = 1 / (1 + COST)
    market.iloc[-1] *= 1 - COST
    nav["market"] = [1000.0, *(1000 * market.cumprod())]
    returns = pd.DataFrame(nav).pct_change().iloc[1:]
    for name, r in returns.items():
        print(
            name,
            np.round(
                [
                    nav[name][-1],
                    ep.max_drawdown(r),
                    ep.annual_volatility(r),
                    ep.sharpe_ratio(r - returns.bills) if name != "bills" else np.nan,
                    paid.get(name, np.nan),
                ],
                5,
            ),
        )
    for name in ("same", "scaled"):
        print(name, np.round(_interval((returns.leader - returns[name]).to_numpy(), 21), 5))
    results = pd.DataFrame(cycles)
    print(results.asset.value_counts(), results.tail(3).to_string(index=False))
    closed = results.iloc[:-1]
    print(
        "closed",
        len(closed),
        "losses",
        (closed.leader < 0).sum(),
        "wins",
        (closed.leader > closed.same).sum(),
        "sessions",
        len(returns),
    )
    print(closed.sort_values("leader").iloc[[0, -1]])
    return results


if __name__ == "__main__":
    filing_screen()
    rows = replay()
    files = [ROOT / s for s in SECTORS + CONTEXT + ["dia"] + [s + "-filings" for s in DIA] + DIA]
    files.append(ROOT.parent / "dec12" / "DTB3")
    print(
        "Input fingerprint",
        sha256(b"".join(sha256(f.read_bytes()).digest() for f in files)).hexdigest(),
    )
    rows["state"] = "closed"
    rows.loc[rows.index[-1], "state"] = "open"
    rows.to_csv(ROOT / "cycles.csv", index=False, float_format="%.9f")
