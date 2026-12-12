"""Freeze two current discovery screens privately. Never infer historical membership."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html import unescape
from pathlib import Path
import re

import httpx
from inv.daily.archive import publish
from inv.prospective import window

PAGES = {
    "US": "https://companiesmarketcap.com/usa/largest-companies-in-the-usa-by-market-cap/",
    "global": "https://stockanalysis.com/list/biggest-companies/",
}


def extract(body, source):
    html = re.sub(r"<(script|style).*?</\1>", "", body.decode(), flags=re.S | re.I)
    text = " ".join(unescape(re.sub("<[^>]*>", " ", html)).split())
    pattern = r"\b([A-Z]{1,5})\s+\$?\s*([\d.]+)\s*T \$([\d,.]+)"
    if source == "global":
        pattern += r" [^ ]+ United States"
    rows = [
        dict(ticker=s, usd_trillions=float(c), price=float(p.replace(",", "")))
        for s, c, p in re.findall(pattern, text)[:11]
    ]
    if len({x["ticker"] for x in rows}) != 11 or rows != sorted(
        rows, key=lambda r: -r["usd_trillions"]
    ):
        raise ValueError("screen format changed")
    return rows


def capture(root):
    observations = []
    for source, url in PAGES.items():
        item = dict(url=url, published=None)
        try:
            body = httpx.get(url, follow_redirects=True, timeout=20).raise_for_status().content
            item.update(
                retrieved=datetime.now(timezone.utc).isoformat(), sha256=sha256(body).hexdigest()
            )
            item["screen"] = extract(body, source)
        except (httpx.HTTPError, ValueError) as e:
            item["gap"] = type(e).__name__
        observations.append(item)
    now = datetime.now(timezone.utc)
    day = window(now)[1]
    return publish(
        root,
        dict(
            kind="issuer-screen",
            day=day,
            policy="CAP-screen-v1",
            experiment="ECON-01",
            opportunities=[],
            cutoff=now.isoformat(),
            sources=observations,
            status="UNVERIFIED_DISCOVERY",
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    print(capture(p.parse_args().root))
