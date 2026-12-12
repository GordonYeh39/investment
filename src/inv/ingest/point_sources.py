"""Bounded public observations. Persist selected metadata, never third-party articles."""

import csv
import io
import json
import math
import re
import time
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from html import unescape
from urllib.parse import urlparse
from xml.etree import ElementTree

import feedparser
import httpx

from inv.daily.agent import FUNDS, SECTORS, STOCKS
from inv.daily.current import bill
from inv.history import urls
from inv.ingest.news_rss import _parse_published, _extract_symbols
from inv.prospective import CAL

UNIVERSE = sorted(FUNDS | STOCKS | SECTORS)
UTC = timezone.utc
# SEC company_tickers.json, fixed membership of the AI-v1 universe.
CIK = {
    "AAPL": 320193,
    "GOOGL": 1652044,
    "MSFT": 789019,
    "NVDA": 1045810,
    "AMZN": 1018724,
    "WMT": 104169,
    "JPM": 19617,
    "V": 1403161,
    "JNJ": 200406,
    "CSCO": 858877,
    "KO": 21344,
    "CVX": 93410,
    "PG": 80424,
    "HD": 354950,
    "MRK": 310158,
    "UNH": 731766,
    "AMGN": 318154,
    "CAT": 18230,
    "IBM": 51143,
    "GS": 886982,
    "DIS": 1744489,
    "AXP": 4962,
    "MCD": 63908,
    "CRM": 1108524,
    "BA": 12927,
    "MMM": 66740,
    "SHW": 89800,
    "TRV": 86312,
    "HON": 773840,
    "NKE": 320187,
}


def now():
    return datetime.now(UTC)


def sources(day, target, outcome, premarket, controls=False):
    start = int((CAL.session_open(day) - timedelta(days=48)).normalize().timestamp())
    base = urls(day)["SPY"].replace("946684800", str(start))
    yield "volatility", "VIX", urls(day)["VIX"]
    extra = ["QQQ", "VTI"] if controls else []
    for s in [*UNIVERSE, "^SP500TR", *extra]:
        yield "price", s, base.replace("SPY", s.replace("^", "%5E"))
    for s in ["DTB3", "DGS10", "BAMLH0A0HYM2"]:
        yield "fred", s, "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + s
    if outcome:
        return
    if premarket:
        for s in ["SPY", "IWM", "NVDA"]:
            yield (
                "premarket",
                s,
                f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=1d&interval=5m&includePrePost=true",
            )
    yield (
        "treasury",
        "bills",
        "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_bill_rates&field_tdr_date_value="
        + day[:4],
    )
    for topic, url in {
        "Fed": "https://www.federalreserve.gov/feeds/press_all.xml",
        "markets": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
        "business": "https://www.nasdaq.com/feed/rssoutbound?category=Markets",
        "energy": "https://www.eia.gov/rss/todayinenergy.xml",
        "research": "https://libertystreeteconomics.newyorkfed.org/feed/",
        "discussion": "https://news.ycombinator.com/rss",
        "monetary": "https://www.federalreserve.gov/feeds/press_monetary.xml",
        "SEC": "https://www.sec.gov/news/pressreleases.rss",
        "earnings": "https://www.nasdaq.com/feed/rssoutbound?category=Earnings",
        "economy": "https://www.bls.gov/feed/bls_latest.rss",
    }.items():
        yield "rss", topic, url
    yield (
        "events",
        "BLS",
        "https://www.bls.gov/schedule/" + target[:4] + "/" + target[5:7] + "_sched.htm",
    )
    yield "events", "FOMC", "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
    yield "calendar", "earnings", "https://api.nasdaq.com/api/calendar/earnings?date=" + target
    for s in sorted(STOCKS):
        yield "sec", s, f"https://data.sec.gov/submissions/CIK{CIK[s]:010d}.json"


def quote(raw, s, day, target, pre, seen):
    r = json.loads(raw)["chart"]["result"][0]
    if r["meta"]["symbol"] != s or r["meta"]["currency"] != "USD":
        raise ValueError("identity")
    q = r["indicators"]["quote"][0]
    stamps = [datetime.fromtimestamp(t, UTC) for t in r["timestamp"]]
    if pre:
        valid = [
            i
            for i, t in enumerate(stamps)
            if CAL.session_open(target) - timedelta(hours=5, minutes=30) <= t < seen
            and q["close"][i]
        ]
        i = valid[-1]
        return dict(bar_start=stamps[i].isoformat(), indicative=q["close"][i])
    days = [t.date().isoformat() for t in stamps]
    if days[-22:] != [
        str(d.date()) for d in CAL.sessions_in_range(CAL.session_offset(day, -21), day)
    ]:
        raise ValueError("incomplete closes")
    close = q["close"][-1]
    adj = r["indicators"]["adjclose"][0]["adjclose"][-22:]
    if not all(x and x > 0 and math.isfinite(x) for x in [close, *adj]):
        raise ValueError("invalid price")
    if not q["close"][-2] or q["close"][-2] <= 0:
        raise ValueError("invalid prior close")
    if not s.startswith("^") and not (q["volume"][-1] or 0) > 0:
        raise ValueError("volume")
    return dict(
        session=day,
        close=close,
        previous_close=q["close"][-2],
        volume=q["volume"][-1],
        adjusted_returns={str(n): adj[-1] / adj[-1 - n] - 1 for n in (1, 5, 21)},
        actions=r.get("events", {}),
    )


def parse(kind, key, raw, day, target, since, seen):
    if kind in {"price", "premarket"}:
        return quote(raw, key, day, target, kind == "premarket", seen)
    if kind == "volatility":
        rows = list(csv.reader(io.StringIO(raw.decode())))
        d = datetime.strptime(rows[-1][0], "%m/%d/%Y").date().isoformat()
        if d != day or not float(rows[-1][-1]) > 0:
            raise ValueError("stale VIX")
        return dict(session=d, close=float(rows[-1][-1]))
    if kind == "fred":
        rows = [
            (d, float(v))
            for d, v in list(csv.reader(io.StringIO(raw.decode())))[1:]
            if d <= day and v not in ("", ".")
        ]
        return dict(latest=rows[-1], observations=rows[-15:])
    if kind == "treasury":
        dates = [
            r.text[:10]
            for r in ElementTree.fromstring(raw).findall(".//{*}QUOTE_DATE")
            if r.text[:10] <= day
        ]
        d = max(dates)
        rate, maturity = bill(raw, datetime.fromisoformat(d).date())
        return dict(date=d, rate=rate, maturity=str(maturity))
    if kind == "rss":
        entries = feedparser.parse(raw).entries
        if not entries:
            raise ValueError("empty feed")
        items = []
        for e in entries[:60]:
            pub = _parse_published(e) if e.get("published_parsed") else None
            updated = e.get("updated_parsed")
            if updated and datetime(*updated[:6], tzinfo=UTC) > seen:
                continue
            if pub and datetime.fromisoformat(pub) > seen:
                continue
            title = e.get("title", "")[:300]
            if key == "discussion" and not re.search(
                r"market|stock|invest|earnings|inflation|fed\b|treasur|nvidia|oil|chip|semiconductor|AI\b",
                title,
                re.I,
            ):
                continue
            if title and e.get("link", "").startswith(("https://", "http://")):
                items.append(
                    dict(
                        title=title,
                        url=e.link,
                        published=pub,
                        updated=e.get("updated"),
                        symbols=sorted(_extract_symbols(title, set(UNIVERSE))),
                    )
                )
        if not items:
            raise ValueError("no usable item")
        return dict(items=items, total=len(entries))
    if kind == "sec":
        data = json.loads(raw)
        if int(data["cik"]) != CIK[key] or key not in data["tickers"]:
            raise ValueError("issuer")
        f = data["filings"]["recent"]
        items = []
        for i, form in enumerate(f["form"]):
            if form.split("/")[0] not in {"8-K", "10-Q", "10-K", "6-K"}:
                continue
            accepted = datetime.fromisoformat(f["acceptanceDateTime"][i])
            if accepted > seen or accepted < since - timedelta(days=10):
                continue
            accession = f["accessionNumber"][i]
            url = f"https://www.sec.gov/Archives/edgar/data/{CIK[key]}/{accession.replace('-', '')}/{accession}.txt"
            items.append(
                dict(
                    form=form,
                    accepted=accepted.isoformat(),
                    accession=accession,
                    items=f["items"][i],
                    url=url,
                )
            )
        return dict(items=items[:12], total=len(items))
    if kind == "calendar":
        rows = json.loads(raw)["data"]["rows"]
        return dict(
            date=target,
            total=len(rows),
            symbols=[x["symbol"] for x in rows],
            universe=[
                {k: x.get(k) for k in ["symbol", "time", "fiscalQuarterEnding", "epsForecast"]}
                for x in rows
                if x["symbol"] in UNIVERSE
            ],
        )
    text = " ".join(
        unescape(
            re.sub(
                "<[^>]*>",
                " ",
                re.sub(
                    r"<(script|style).*?</\1>", "", raw.decode(errors="replace"), flags=re.S | re.I
                ),
            )
        ).split()
    )
    marker = "FOMC Meetings" if key == "FOMC" else "Release"
    if kind == "release":
        hits = list(re.finditer(r"guidance|outlook|expects|forecast", text, re.I))
        return dict(excerpts=[text[max(0, h.start() - 60) : h.end() + 350] for h in hits[:5]])
    if marker not in text:
        raise ValueError("unexpected calendar")
    start = max(0, text.find("Tuesday") - 600) if key == "BLS" else max(0, text.find(marker) - 100)
    return dict(calendar=text[start : start + 6500])


def capture(day, target, outcome, premarket, since, deadline, controls=False):
    specs = list(sources(day, target, outcome, premarket, controls))
    headers = {"User-Agent": "InvestmentResearch/1.0 (https://github.com/GordonYeh39/investment)"}
    paused = set()
    with httpx.Client(headers=headers, timeout=8, follow_redirects=True) as client:
        for kind, key, url in specs:
            row = dict(
                source=kind, topic=key, url=url, published=None, retrieved=None, status="missing"
            )
            host = urlparse(url).hostname
            if host in paused:
                yield dict(row, error="rate limited")
                continue
            if now() >= deadline:
                yield dict(row, error="deadline")
                continue
            time.sleep(0.3 if kind in {"sec", "release"} else 0.12)
            try:
                resp = client.get(url)
                seen = now()
                row.update(retrieved=seen.isoformat(), http=resp.status_code)
                if resp.status_code == 429:
                    paused.add(host)
                resp.raise_for_status()
                if seen > deadline:
                    yield dict(row, error="late")
                    continue
                raw = resp.content
                data = parse(kind, key, raw, day, target, since, seen)
                json.dumps(data, allow_nan=False)
                if kind == "sec":
                    for item in data["items"]:
                        if "2.02" in item["items"] and datetime.fromisoformat(
                            item["accepted"]
                        ) >= since - timedelta(days=10):
                            specs.append(("release", key, item["url"]))
                row.update(
                    data=data,
                    response_sha256=sha256(raw).hexdigest(),
                    status="captured",
                    modified=resp.headers.get("last-modified"),
                    etag=resp.headers.get("etag"),
                )
            except (
                httpx.HTTPError,
                ValueError,
                TypeError,
                KeyError,
                IndexError,
                ElementTree.ParseError,
            ) as exc:
                row["error"] = type(exc).__name__
            yield row
