"""Fixed synthetic replay only. Never creates forward receipts."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from inv.core import trade
from inv.kernel import COST
from inv.performance.contracts import (
    Binding,
    Book,
    CashFlowHistory,
    Criteria,
    HoldingsHistory,
    Index,
    InvestmentProfile,
    NAVHistory,
    Plan,
    PortfolioSnapshot,
    Position,
)

from .models import Export, Fill, OrderIntent, Paper, Source, Study

ROOT = Path(__file__).parent
NOW = datetime(2024, 12, 2, 22, tzinfo=timezone.utc)
TIMES = tuple(
    datetime(2024, 11, d, h, tzinfo=timezone.utc)
    for d, h in [(25, 21), (26, 21), (27, 21), (29, 18)]
) + (NOW - timedelta(hours=1),)
PROFILE = InvestmentProfile(
    currency="USD",
    mandate="synthetic comparison only",
    nasdaq_applicable=True,
    risk_match_method="same initial proxy weight",
)
ROLES = [
    "sp500_tr",
    "nasdaq100_tr",
    "cash",
    "ibkr",
    "robinhood",
    "combined",
    "passive",
    "previous",
    "without_ai",
]


def example_inputs():
    """Build public sample files explicitly. Normal runs read pinned files only."""
    market = tuple(
        Index(
            binding=Binding(role=r, version=r + "-v1"),
            currency="USD",
            basis="total_return",
            nav=NAVHistory(closes=TIMES, values=v),
        )
        for r, v in zip(
            ROLES,
            [
                [100, 100.5, 100.4, 101, 101.5],
                [100, 101, 100, 102, 103],
                [100, 100.01, 100.02, 100.04, 100.07],
            ],
        )
    )

    def incumbent(role, values):
        return Book(
            role=role,
            scope="actual",
            version=role + "-v1",
            currency="USD",
            basis="net_total_return",
            nav=NAVHistory(closes=TIMES, values=values),
            external=CashFlowHistory(flows=()),
            holdings=HoldingsHistory(
                snapshots=tuple(
                    PortfolioSnapshot(
                        at=t,
                        cash=0 if i else v,
                        holdings=(Position(asset="sample", value=v),) if i else (),
                        actions_reconciled=True,
                        cost=0,
                        traded=v if i == 1 else 0,
                    )
                    for i, (t, v) in enumerate(zip(TIMES, values))
                )
            ),
        )

    ib = incumbent("ibkr", [1000, 1000, 999, 1006, 1010])
    rh = incumbent("robinhood", [500, 500, 500, 501, 502])
    sources = tuple(
        Source(
            role=r, available=NOW - timedelta(minutes=10), revision="synthetic-1", sha256=b.digest()
        )
        for r, b in zip(ROLES, (*market, ib, rh))
    )
    export = Export(
        schema_version="incumbents-v1",
        origin="synthetic",
        profile=PROFILE,
        close=TIMES[-1],
        generated=NOW - timedelta(minutes=5),
        market=market,
        ibkr=ib,
        robinhood=rh,
        sources=sources,
    )
    plans = tuple(
        Plan(
            version="demo-v2",
            profile=PROFILE,
            scope="historical",
            level=l,
            primary=r,
            start=TIMES[0].date(),
            end=TIMES[-1].date(),
            previous_version="previous-v1",
            core_version="demo-core",
            cohorts=tuple(
                Binding(role=k, version=k + "-v1") for k in (ROLES if l == "C" else ROLES[:-1])
            ),
            criteria=Criteria(
                min_periods=20,
                block=2,
                min_excess=0,
                min_ir=0,
                max_tracking_error=0.2,
                max_drawdown_loss=0.1,
                max_tail_loss=0.03,
            ),
        )
        for l, r in zip("ABC", ["sp500_tr", "ibkr", "without_ai"])
    )
    return export, plans


def replay(export, plans):
    market, cash = (
        {m.binding.role: m.nav.values for m in export.market}[k] for k in ("sp500_tr", "cash")
    )
    papers = []
    for role, weight in (
        ("candidate", 0.6),
        ("previous", 0.4),
        ("passive", 0.6),
        ("without_ai", 0.6),
    ):
        version = "demo-v2" if role == "candidate" else role + "-v1"
        values = np.array([0.0, 0.0, 0.0, 0.0, 1000.0])
        marks, decisions, fills, nav = [], [], [], []
        for i, t in enumerate(TIMES):
            volume = 0.0
            if i:
                # Fixed test instructions only. No decision reads the target close.
                action = "BUY" if i == 1 else "HOLD"
                intent = OrderIntent(
                    version=version,
                    frozen=TIMES[i - 1] + timedelta(minutes=30),
                    target=t,
                    action=action,
                    asset="proxy" if i == 1 else None,
                    size_usd=1000 * weight if i == 1 else 0,
                    entry=f"Initial proxy weight {weight}",
                    exit="Hold to end",
                    evidence="Synthetic fixture",
                    alternative="Cash",
                    risk="Proxy risk",
                )
                decisions.append(intent)
                values[0] *= market[i] / market[i - 1]
                values[-1] *= cash[i] / cash[i - 1]
                if action == "BUY":
                    values, volume = trade(values, np.array([weight, 0, 0, 0]))
                    fills.append(
                        Fill(
                            decision_digest=intent.digest(),
                            at=t,
                            asset="proxy",
                            side=action,
                            notional=volume,
                            cost=volume * COST,
                        )
                    )
            nav.append(values.sum())
            marks.append(
                PortfolioSnapshot(
                    at=t,
                    cash=values[-1],
                    actions_reconciled=True,
                    holdings=(Position(asset="proxy", value=values[0]),) if i else (),
                    cost=volume * COST,
                    traded=volume,
                )
            )
        b = Book(
            role=role,
            version=version,
            scope="historical",
            currency="USD",
            basis="net_total_return",
            risk_match_method=PROFILE.risk_match_method if role == "passive" else None,
            core="demo-core",
            nav=NAVHistory(closes=TIMES, values=nav),
            external=CashFlowHistory(flows=()),
            holdings=HoldingsHistory(snapshots=marks),
        )
        papers.append(Paper(book=b, decisions=decisions, fills=fills))
    return Study(plans=plans, papers=papers)


def load():
    from .pipeline import validate_export

    pins = json.loads((ROOT / "pins.json").read_bytes())
    plans = tuple(Plan.model_validate(p) for p in json.loads((ROOT / "plans.json").read_bytes()))
    sample = ROOT / "synthetic.json"
    try:
        raw = sample.read_bytes()
        export = validate_export(raw, pins["sample"])
        if export.origin != "synthetic" or export.close != TIMES[-1]:
            raise ValueError
        study = replay(export, plans)
    except (OSError, ValueError, KeyError, IndexError, ArithmeticError):
        raw = b""
        study = Study(plans=plans, papers=())
    return raw, pins["sample"], study, tuple(pins["plans"]), NOW
