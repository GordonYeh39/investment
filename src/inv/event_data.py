"""Strict public-data adapter for exploratory event study."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import httpx
import pandas as pd
import exchange_calendars as xcals

VIX_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
SPY_URL = "https://stooq.com/q/d/l/?s=spy.us&i=d"

def align(spy: pd.DataFrame, vix: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    calendar = xcals.get_calendar("XNYS", start=start, end=end)
    expected = pd.DatetimeIndex(calendar.sessions_in_range(start, end)).tz_localize(None).normalize()
    def normalize(frame, columns):
        f = frame.rename(columns=str.lower).copy()
        f["date"] = pd.to_datetime(f["date"], errors="raise").dt.normalize()
        f = f.loc[f.date.between(start, end), ["date", *columns]]
        if f.date.duplicated().any():
            raise ValueError("duplicate session")
        return f.set_index("date").sort_index()
    s = normalize(spy, ["open", "close"])
    v = normalize(vix, ["close"]).rename(columns={"close": "vix"})
    for name, f in [("SPY", s), ("VIX", v)]:
        missing = expected.difference(f.index)
        extra = f.index.difference(expected)
        if len(missing) or len(extra):
            raise ValueError(f"{name}: missing={len(missing)} {list(missing[:5])}; extra={len(extra)} {list(extra[:5])}")
    result = s.join(v, validate="one_to_one").reset_index()
    for c in ["open", "close", "vix"]:
        result[c] = pd.to_numeric(result[c], errors="raise")
        if not result[c].map(lambda x: 0 < x < float("inf")).all():
            raise ValueError(f"invalid {c} observations")
    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--start", default="2010-01-01")
    p.add_argument("--end", default="2025-12-31")
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=False)
    sources = {}
    frames = {}
    for name, url in [("spy", SPY_URL), ("vix", VIX_URL)]:
        response = httpx.get(url, timeout=30, follow_redirects=True)
        response.raise_for_status()
        raw = response.content
        (a.output / (name + ".csv")).write_bytes(raw)
        sources[name] = {"url": url, "sha256": hashlib.sha256(raw).hexdigest()}
        (a.output / "sources.json").write_text(json.dumps(sources, sort_keys=True, indent=2))
        frames[name] = pd.read_csv(io.BytesIO(raw))
    (a.output / "sources.json").write_text(json.dumps(sources, sort_keys=True, indent=2))
    aligned = align(frames["spy"], frames["vix"], a.start, a.end)
    aligned.to_csv(a.output / "aligned.csv", index=False)
    print(f"calendar validated: {len(aligned)} sessions {aligned.date.min()} through {aligned.date.max()}")
    print("Price adjustment semantics remain unverified; exploratory only.")

if __name__ == "__main__":
    main()
