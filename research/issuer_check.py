"""Offline input reconciliation. Run from repository root with openpyxl."""

import hashlib
import html
import json
import math
import re
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(".research/diagnostics/issuer")


def checksum(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def rows(file):
    with (ROOT / file).open("rb") as stream:
        workbook = load_workbook(stream, read_only=True, data_only=True)
        try:
            yield from workbook.active.values
        finally:
            workbook.close()


def day(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).date().isoformat()


def iso(value, fmt="%m/%d/%Y"):
    return datetime.strptime(value, fmt).date().isoformat()


def page(name):
    raw = (ROOT / name).read_text()
    body = re.sub(r"<(script|style)\b.*?</\1>", "", raw, flags=re.DOTALL | re.IGNORECASE)
    text = html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]*>", " ", body)))
    return text


def references(name):
    text = page(name)
    if name in ("efa.raw", "ief.raw"):
        label = "2021 2022 2023 2024 2025 "
        if text.count(label) != 1 or "Market Price (%) Benchmark (%) " + label not in text:
            raise ValueError("unexpected iShares table")
        market = text.split(label)[1].split()[5:10]
        return [
            (f"{y - 1}-12-31", f"{y}-12-31", D(p))
            for y, p in zip(range(2021, 2026), market, strict=True)
        ]
    value = text.split("Market Value Nov 30 2026 ")[1].split()[3]
    return [("2025-11-30", "2026-11-30", D(value.removesuffix("%")))]


def gap(prices, events, start, end, reported):
    start = max(d for d in prices if d <= start)
    end = max(d for d in prices if d <= end)
    shares = math.prod(1 + amount / prices[d] for d, amount in events if start < d <= end)
    return float(round((shares * prices[end] / prices[start] - 1) * 10000 - 100 * reported, 5))


def audit():
    frozen = json.loads(Path("evidence/exp003.json").read_bytes())["sources"]
    files = ("efa.raw", "ief.raw", "spl.raw", "state.raw", "spydiv.xlsx", "spynav.raw")
    report = {"sha256": {name: checksum(ROOT / name) for name in files}}
    for fund, name in [
        ("IEF", "ief.raw"),
        ("EFA", "efa.raw"),
        ("GLD", "state.raw"),
        ("SPY", "spl.raw"),
    ]:
        path = Path(".research/core") / fund
        if checksum(path) != frozen[fund]:
            raise ValueError("unfrozen source")
        data = json.loads(path.read_bytes(), parse_float=D)["chart"]["result"][0]
        prices = {
            day(t): D(c)
            for t, c in zip(data["timestamp"], data["indicators"]["quote"][0]["close"], strict=True)
        }
        events = {
            day(e["date"]): D(e["amount"])
            for e in data.get("events", {}).get("dividends", {}).values()
        }
        periods = references(name)
        report[fund] = {b: gap(prices, events.items(), a, b, ref) for a, b, ref in periods}
        if fund != "SPY":
            continue
        a, b, ref = periods[0]
        nav = {
            iso(r[0], "%d-%b-%Y"): D(str(r[1]))
            for i, r in enumerate(rows("spynav.raw"))
            if i >= 4 and r[0] and r[1] is not None
        }
        payouts = {
            iso(r[3]): (iso(r[5]), D(r[6].strip()))
            for r in rows("spydiv.xlsx")
            if r[1] == "SPY" and min(prices) <= iso(r[3]) <= max(prices)
        }
        if payouts.keys() != events.keys() or not prices.keys() <= nav.keys():
            raise ValueError("issuer coverage changed")
        selected = [(d, t, v) for d, (t, v) in payouts.items() if a < d <= b]
        if len(selected) != 4 or any(not d <= t <= b for d, t, v in selected):
            raise ValueError("review open dividend receivables")
        ex = [(d, v) for d, t, v in selected]
        pay = [(t, v) for d, t, v in selected]
        nav_ref = D(
            page(name).split("Fund Before Tax NAV Nov 30 2026 ")[1].split()[3].removesuffix("%")
        )
        report["spy_reconciliation"] = {
            "paired_distributions": len(events),
            "beyond_half_mill": [
                d for d in sorted(events) if abs(payouts[d][1] - events[d]) > D(".0005")
            ],
            "close_ex_vs_market": gap(prices, ex, a, b, ref),
            "close_pay_vs_market": gap(prices, pay, a, b, ref),
            "nav_ex_vs_nav": gap(nav, ex, a, b, nav_ref),
            "nav_pay_vs_nav": gap(nav, pay, a, b, nav_ref),
        }
    return report


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
