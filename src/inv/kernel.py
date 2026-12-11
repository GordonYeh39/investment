"""Close decisions, next-close fills, fractional shares and liquidation marks."""

from dataclasses import dataclass

import numpy as np

from inv.history import stats

COST = 0.001
VERSIONS = {"spy-5-v1": 5, "spy-20-v1": 20}


def signals(frame):
    return ((frame.SPX <= frame.SPX.rolling(75).max() * 0.90) & (frame.VIX > 30)).to_numpy()


@dataclass(frozen=True)
class Book:
    equity: float = 1000.0
    remaining: int = 0

    def decision(self, flag):
        if self.remaining:
            return "sell" if self.remaining == 1 else "hold"
        return "buy" if flag else "flat"

    def settle(self, action, growth, hold, cost=COST):
        if action != self.decision(action == "buy") or not np.isfinite(growth) or growth <= 0:
            raise ValueError("invalid transition")
        if action == "buy":
            return Book(self.equity / (1 + cost), hold)
        if action == "sell":
            return Book(self.equity * growth * (1 - cost))
        if action == "hold":
            return Book(self.equity * growth, self.remaining - 1)
        return self

    def nav(self, cost=COST):
        return self.equity * (1 - cost if self.remaining else 1)


def simulate(adj, flags, hold, start=75, cost=COST):
    book = Book()
    curve, fills = [], []
    invested = 0
    for i in range(start, len(adj)):
        action = book.decision(flags[i - 1])
        book = book.settle(action, adj[i] / adj[i - 1], hold, cost)
        if action in ("buy", "sell"):
            fills.append((i, action))
        invested += int(book.remaining > 0)
        curve.append(book.nav(cost))
    return np.array(curve), fills, invested / len(curve)


def constant_mix(adj, weight):
    """Target pre-fee equity weight each close, charge turnover and final liquidation."""
    cash, risky = 1000.0, 0.0
    curve = []
    for i, price in enumerate(adj):
        if i:
            risky *= price / adj[i - 1]
        change = weight * (cash + risky) - risky
        # Solve for target after fee, without borrowing cash for costs.
        trade = change / (1 + COST * weight if change >= 0 else 1 - COST * weight)
        cash -= trade + abs(trade) * COST
        risky += trade
        curve.append(cash + risky * (1 - COST))
    return stats(curve)


def evaluate(frame):
    """Pre-2020 training exposure, then fixed policy and fixed initial passive weight."""
    split = int(frame.index.searchsorted("2020-01-01"))
    if split <= 75 or len(frame) - split < 2:
        raise ValueError("incomplete chronological split")
    adj = frame.adj.to_numpy()
    flags = signals(frame)
    passive = simulate(adj, np.ones(len(adj), bool), len(adj), split)[0]
    results = {"cash_zero": stats(np.full(len(passive), 1000.0)), "buy_hold": stats(passive)}
    months = frame.index[split:].to_period("M").nunique()
    for version, hold in VERSIONS.items():
        train, _, weight = simulate(adj[:split], flags[:split], hold)
        nav, fills, exposure = simulate(adj, flags, hold, split)
        entries = sum(side == "buy" for _, side in fills)
        results[version] = {
            "training": stats(train),
            "training_weight": weight,
            "test": stats(nav),
            "test_exposure": exposure,
            "training_mix": constant_mix(adj[split:], weight),
            "diagnostic_realized_mix": constant_mix(adj[split:], exposure),
            "entries": entries,
            "months": months,
            "entries_per_month": round(entries / months, 4),
            "cost_stress": {
                str(bps): stats(simulate(adj, flags, hold, split, bps / 10000)[0])["nav"]
                for bps in (0, 5, 10, 25)
            },
        }
    return results
