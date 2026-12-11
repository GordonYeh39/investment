"""Read-only T06 triangulation. No composite, repaired prices or investment returns."""

import argparse
import json
from pathlib import Path

import pandas as pd

from inv import core
from inv.experiment import digest, encode

URL = (
    "https://api.nasdaq.com/api/quote/COMP/historical?assetclass=index"
    "&fromdate=1976-01-01&todate=2025-12-31&limit=14000"
)
SNAPSHOT = Path(".research/diagnostics/comp-20261211.json")


def nasdaq(raw: bytes) -> pd.Series:
    response = json.loads(raw)
    data = response["data"]
    if not data or data["symbol"] != "COMP":
        raise ValueError("unexpected Nasdaq instrument")
    rows = data["tradesTable"]["rows"]
    if not rows or len(rows) != int(data["totalRecords"]):
        raise ValueError("incomplete Nasdaq history")
    frame = pd.DataFrame(rows)
    dates = pd.to_datetime(frame.date, format="%m/%d/%Y")
    values = pd.to_numeric(frame.close.str.replace(",", "", regex=False))
    if (
        dates.isna().any()
        or dates.duplicated().any()
        or not values.between(0, float("inf"), inclusive="neither").all()
    ):
        raise ValueError("invalid Nasdaq history")
    return values.set_axis(dates).sort_index()


def compare(primary: pd.Series, yahoo: pd.Series, reference: pd.Series) -> dict:
    """Only the original exchange sessions may enter. Keep non-overlap visible."""
    if any(x.index.has_duplicates for x in (primary, yahoo, reference)):
        raise ValueError("duplicate date")
    a = primary.reindex(yahoo.index)
    c = reference.reindex(yahoo.index)
    disputed = (a / yahoo - 1).abs() > 0.001
    covered = disputed & c.notna()
    # One basis point is a diagnostic distance, never an ingestion override.
    near_a = (a / c - 1).abs() <= 0.0001
    near_y = (yahoo / c - 1).abs() <= 0.0001
    adjacent = ((a / yahoo.shift() - 1).abs() <= 0.0001) | (
        (a / yahoo.shift(-1) - 1).abs() <= 0.0001
    )
    month_end = ~yahoo.index.to_period("M").duplicated(keep="last")
    counts = disputed[disputed].groupby(lambda day: day.year).size()
    return {
        "status": "quarantined",
        "reference_sessions": int(c.notna().sum()),
        "reference_extra": len(reference.index.difference(yahoo.index)),
        "disputed": int(disputed.sum()),
        "disputed_by_year": {str(y): int(n) for y, n in counts.items()},
        "month_end_disputed": int((disputed & month_end).sum()),
        "near_adjacent_yahoo": int((disputed & adjacent).sum()),
        "uncovered": int((disputed & ~covered).sum()),
        "primary_only": int((covered & near_a & ~near_y).sum()),
        "yahoo_only": int((covered & near_y & ~near_a).sum()),
        "neither": int((covered & ~near_a & ~near_y).sum()),
        "absolute_gap_at_most_0.0051_yahoo": int((covered & ((yahoo - c).abs() <= 0.0051)).sum()),
    }


def audit(path: Path) -> dict:
    manifest = json.loads(Path("evidence/exp003.json").read_bytes())
    for name in ("checkSPX", "checknasdaq", "%5EGSPC", "%5EIXIC"):
        if digest((core.ROOT / name).read_bytes()) != manifest["sources"][name]:
            raise ValueError("original source mismatch")
    if core.indices(core.ROOT) != manifest["long_history"]:
        raise ValueError("original diagnostic changed")
    sha = json.loads(Path("evidence/spy-2026-12-10.json").read_bytes())["sources"]["SP500"]
    fred = Path(".research/history/raw") / sha
    if digest(fred.read_bytes()) != sha:
        raise ValueError("SP500 reference mismatch")
    official = nasdaq(path.read_bytes())
    report = {
        "audit_date": "2026-12-11",
        "comp_url": URL,
        "comp_sha256": digest(path.read_bytes()),
        "comp_first": str(official.index.min().date()),
        "comp_last": str(official.index.max().date()),
        "sp500_sha256": sha,
    }
    for name, symbol, ref in [
        ("SPX", "%5EGSPC", pd.read_csv(fred, index_col=0, parse_dates=True).SP500.dropna()),
        ("nasdaq", "%5EIXIC", official),
    ]:
        primary = (
            pd.read_csv(core.ROOT / ("check" + name), index_col=0, parse_dates=True)
            .iloc[:, 0]
            .dropna()
        )
        r = json.loads((core.ROOT / symbol).read_bytes())["chart"]["result"][0]
        y = pd.Series(r["indicators"]["quote"][0]["close"], index=core.dates(r["timestamp"]))
        report[name] = compare(primary, y, ref.loc["1976":"2025"])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    args = parser.parse_args()
    print(encode(audit(args.snapshot)).decode())
