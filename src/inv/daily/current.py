"""Private indicative research. No history, account identifiers or order operations."""

from __future__ import annotations

import hashlib
import math
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal
from xml.etree import ElementTree

import httpx
from pydantic import AwareDatetime, Field, PositiveFloat, model_validator

from inv.performance.contracts import Position, Record
from inv.performance.providers import _read
from inv.prospective import CAL, window


class Current(Record):
    observed: AwareDatetime
    currency: Literal["USD"]
    nav: PositiveFloat
    cash: float
    holdings: tuple[Position, ...]
    reserve: float | None = Field(default=None, ge=0)
    marginal_cash_pct: float | None = None

    @model_validator(mode="after")
    def unique(self):
        if len({p.asset for p in self.holdings}) != len(self.holdings):
            raise ValueError("combine duplicate instruments")
        return self


def bill(raw: bytes, day: date):
    root = ElementTree.fromstring(raw)
    rows = [
        row
        for row in root.findall(".//{*}properties")
        if row.findtext("{*}QUOTE_DATE", "")[:10] == day.isoformat()
    ]
    if len(rows) != 1:
        raise ValueError("missing or duplicate quote")
    row = rows[0]
    rate = float(row.findtext("{*}CS_13WK_YIELD_AVG"))
    maturity = date.fromisoformat(row.findtext("{*}MATURITY_DATE_13WK")[:10])
    if not math.isfinite(rate) or maturity <= day:
        raise ValueError("invalid bill quote")
    return rate, maturity


def review(s: Current, now: datetime, xml: bytes | None):
    session, target, deadline = window(now)
    if not CAL.session_close(session) <= s.observed <= now < deadline:
        raise ValueError("need a fresh after-close snapshot")
    ranked = sorted(s.holdings, key=lambda p: -p.value)
    residual = s.nav - s.cash - math.fsum(p.value for p in ranked)
    lines = [
        f"# Private review · {session} · WAIT",
        f"Observed {s.observed.isoformat()} · assessed {now.isoformat()} · next session {target}",
        "Proposed change USD 0. No approved tactical entry. No sale or exit inferred.",
        "## Direct exposure",
        f"Reported cash {s.cash / s.nav:.2%} of NAV. Unreconciled {residual / s.nav:+.3%}.",
        "Indicative snapshot only. Reconcile residuals before sizing or measuring performance.",
    ]
    for p in ranked[:3]:
        w = p.value / s.nav
        lines.append(
            f"- {p.asset} · {w:.2%} of NAV · a 1% fall alone costs {100 * w:.2f} bp of NAV."
        )
    if ranked:
        lines.append(
            "Check fund overlap with the largest lines before adding similar exposure (FINRA). "
            "Use new cash for confirmed target shortfalls before considering sales (Vanguard). "
            "Direct weights do not measure underlying issuer exposure."
        )
    lines.append("## Cash alternative")
    try:
        rate, maturity = bill(xml, date.fromisoformat(session))
    except (ValueError, TypeError, ElementTree.ParseError):
        lines.append("WAIT · no validated same-session Treasury rate. Keep the exposure review.")
    else:
        lines.extend(
            [
                f"US Treasury · {session} · 13-week coupon-equivalent {rate:.2f}% annualized · maturity {maturity}.",
                "Reference only. A 1 percentage point annual yield gap is about USD 10 per USD 1,000 per year before costs.",
                f"Source SHA-256 {hashlib.sha256(xml).hexdigest()}",
            ]
        )
        if s.cash <= 0:
            lines.append("No positive cash balance. Check financing costs before deployment.")
        elif s.reserve is None or s.marginal_cash_pct is None:
            lines.append(
                "Keep cash liquid. Verify the reserve through maturity and marginal cash yield first."
            )
        else:
            spread = rate - s.marginal_cash_pct
            available = max(0, s.cash - s.reserve)
            lines.append(
                f"Cash above stated reserve USD {available:,.2f}. Gross annual spread {spread:+.2f} pp."
            )
            if available and spread > 0:
                lines.append(
                    "Review only if funds are settled, unused through maturity and the yield edge survives taxes and costs."
                )
            else:
                lines.append("No positive gross advantage on available cash.")
    lines.extend(
        [
            "## Next review",
            "Recheck next close or on changed liquidity needs. Leave price timing and relative performance pending verified histories.",
            "https://home.treasury.gov/resource-center/data-chart-center/interest-rates",
            "https://www.finra.org/investors/insights/concentration-risk",
            "https://investor.vanguard.com/investor-resources-education/portfolio-management/rebalancing-your-portfolio",
        ]
    )
    return "\n\n".join(lines) + "\n"


def main():
    try:
        path = Path(sys.argv[1])
        snapshot = Current.model_validate_json(_read(path))
        session = window(datetime.now(timezone.utc))[0]
        try:
            resp = httpx.get(
                "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml",
                params={"data": "daily_treasury_bill_rates", "field_tdr_date_value": session[:4]},
                timeout=15,
            )
            xml = resp.raise_for_status().content
        except httpx.HTTPError:
            xml = None
        plan = review(snapshot, datetime.now(timezone.utc), xml)
        dest = path.with_suffix(".review.md")
        with os.fdopen(os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(plan)
    except (ValueError, OSError, IndexError, TypeError):
        print("BLOCKED · check private snapshot, session or existing review")
        return 2
    print("Private review saved next to snapshot. No ledger changes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
