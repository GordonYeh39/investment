"""Manual public connectivity probe. No private paths, model, or account inputs."""

import math
import os
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from xml.etree.ElementTree import ParseError

import httpx

from inv.daily.brief import indicator
from inv.daily.market_handoff import _instant
from inv.ingest.canonical import encode
from inv.ingest.point_sources import now, parse, sources
from inv.prospective import window

REQUIRED = {"volatility": "VIX", "treasury": "bills", "rss": "Fed"}


def project(kind, key, raw, seen):
    day, target, _ = window(seen)
    since = seen - timedelta(days=7)
    if kind == "volatility":
        lines = raw.splitlines()
        if (
            not lines
            or lines[0].strip() != b"DATE,OPEN,HIGH,LOW,CLOSE"
            or len(lines[-1].split(b",")) != 5
        ):
            raise ValueError("VIX schema")
    data = parse(kind, key, raw, day, target, since, seen)
    if kind == "rss":
        news = []
        for item in data["items"]:
            link = urlsplit(item["url"])
            if (
                link.scheme == "https"
                and link.netloc == "www.federalreserve.gov"
                and item["title"].strip()
                and item["published"]
                and since <= _instant(item["published"]) <= seen
            ):
                news.append(dict(title=item["title"], url=item["url"], published=item["published"]))
        if not news:
            raise ValueError("no fresh dated news")
        return sorted(news, key=lambda x: x["published"], reverse=True)[:3]
    stamp, value = indicator(kind, data)
    if (
        not math.isfinite(value["value"])
        or not 0 <= (date.fromisoformat(day) - date.fromisoformat(stamp)).days <= 4
    ):
        raise ValueError("invalid or stale indicator")
    return dict(date=stamp, **value)


def run(folder, client, clock=now):
    folder.mkdir(exist_ok=False)
    start = clock()
    day, target, _ = window(start)
    urls = {(k, t): u for k, t, u in sources(day, target, False, False) if REQUIRED.get(k) == t}
    facts, rows = {}, []
    for kind, key in REQUIRED.items():
        # Use the fixed Cboe CDN destination, without following arbitrary redirects.
        url = urls[kind, key].replace("https://cdn.cboe.com/", "https://cdn-api.cboe.com/")
        row = dict(source=key, url=url, status="failed")
        rows.append(row)
        try:
            response = client.get(url)
            row["http"] = response.status_code
            response.raise_for_status()
            seen = clock()
            row.update(retrieved=seen.isoformat(), sha256=sha256(response.content).hexdigest())
            if response.status_code != 200 or seen < start or window(seen)[0] != day:
                raise ValueError("response or session")
            facts[key] = project(kind, key, response.content, seen)
            row.update(
                status="ok",
                latest=facts[key][0]["published"] if kind == "rss" else facts[key]["date"],
            )
        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            ParseError,
            ArithmeticError,
        ) as exc:
            row["error"] = type(exc).__name__
        print(key, row["status"], row.get("http"), row.get("latest", row.get("error")))
    manifest = dict(
        schema="public-sources-v1",
        run_id=os.getenv("GITHUB_RUN_ID"),
        revision=os.getenv("GITHUB_SHA"),
        reference_close=day,
        sources=rows,
    )
    files = {"sources.json": encode(manifest)}
    if len(facts) == len(REQUIRED):
        files["context.json"] = encode(
            dict(
                schema="public-connectivity-v1",
                generated=clock().isoformat(),
                sources_sha256=sha256(files["sources.json"]).hexdigest(),
                indicators={k: facts[k] for k in ("VIX", "bills")},
                news=facts["Fed"],
            )
        )
    sums = ""
    for name, raw in files.items():
        (folder / name).write_bytes(raw)
        sums += f"{sha256(raw).hexdigest()}  {name}\n"
    (folder / "SHA256SUMS").write_text(sums)
    print(sums)
    return "context.json" in files


if __name__ == "__main__":
    with httpx.Client(timeout=20, trust_env=False) as client:
        if not run(Path("public-probe"), client):
            raise SystemExit(1)
