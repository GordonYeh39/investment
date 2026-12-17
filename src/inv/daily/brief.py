"""Public-market facts from a pinned packet. No network, broker or model."""

import argparse
import json
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from inv.daily.agent import SECTORS
from inv.daily.archive import index, partition, put
from inv.daily.intelligence import project
from inv.ingest.point import digest, encode, load, now, private
from inv.performance.providers import _read
from inv.prospective import CAL

VERSION = "market-brief-v1"


def indicator(source, content):
    """Shared public observation projection, without storage or eligibility decisions."""
    if source == "treasury":
        return content["date"], dict(
            value=content["rate"], unit="percent", maturity=content["maturity"]
        )
    return content["session"], dict(value=content["close"], unit="index points")


def build(packet, idx, context, generated):
    day = packet["session"]
    cutoff = packet["cutoff"]
    opening = CAL.session_open(day)
    expected = str(CAL.previous_session(day).date())
    eligible = (
        packet["kind"] == "premarket"
        and opening - timedelta(minutes=50)
        <= datetime.fromisoformat(packet["started"])
        <= datetime.fromisoformat(cutoff)
        < opening - timedelta(minutes=30)
        and expected == packet["market_close_session"]
    )
    quotes = {}
    macro = {}
    changes = []
    refs = {}
    late = []
    filings = []
    coverage = 0
    for item in idx["records"]:
        r = packet["manifest"][item["offset"]]
        s, t, ref = r["source"], r["topic"], item["ref"]
        if s == "portfolio" or r["status"] != "captured" or "alias_of" in item:
            continue
        c = r["content"]
        if s == "rss" and "title" in c:
            coverage += int(r["change"] == "new")
        filing = s == "sec" and "accession" in c
        if (
            not filing
            and not (s == "rss" and "title" in c and r["change"] == "new")
            and s not in ("price", "volatility", "fred", "treasury", "release")
        ):
            continue
        refs[ref] = dict(
            source=s,
            entity=t,
            url=r["url"],
            offset=item["offset"],
            sha256=r["sha256"],
            published=r["published"],
            first_observed=r["first_observed"],
            retrieved=r["retrieved"],
        )
        if s == "rss":
            continue
        prior = None
        if s == "release":
            when = (r["published"] or "")[:10] or None
            value = dict(disclosure="issuer excerpt", content_digest=r["sha256"])
            filings.append(dict(entity=t, ref=ref, **value))
        elif filing:
            stamp = c["accepted"]
            when = stamp[:10]
            value = dict(form=c["form"], accepted=stamp, items=c["items"])
            filings.append(dict(entity=t, ref=ref, **value))
        else:
            if s == "price":
                when = c["session"]
                prior = c.get("previous_close")
                value = dict(
                    close=c["close"],
                    adjusted_returns=c["adjusted_returns"],
                    volume=c["volume"],
                    actions=c["actions"],
                )
            elif s == "fred":
                when, number = c["latest"]
                value = dict(value=number, unit="percent")
                prior = next((x for x in reversed(c["observations"]) if x[0] < when), None)
            else:
                when, value = indicator(s, c)
            if when > expected:
                raise ValueError("observation after reference session")
            stale = when < expected
            if stale:
                late.append(t)
            (quotes if s == "price" else macro)[t] = dict(date=when, ref=ref, lagged=stale, **value)
        if r["change"] in ("changed", "new") and not r.get("carried"):
            changes.append(
                dict(
                    entity=t,
                    ref=ref,
                    date=when,
                    status="fact",
                    change="first coverage" if r["change"] == "new" else "source revision",
                    observation=value,
                    prior_series_point=prior,
                    prior_version=r.get("previous_sha256"),
                    published=r["published"],
                    first_observed=r["first_observed"],
                )
            )
    benchmark = quotes.get("^SP500TR")
    spreads = {}
    if benchmark and not benchmark["lagged"]:
        for t in sorted(SECTORS & quotes.keys()):
            q = quotes[t]
            spreads[t] = {
                k: q["adjusted_returns"][k] - v
                for k, v in benchmark["adjusted_returns"].items()
                if k in q["adjusted_returns"]
            }
    questions = []
    relevance = {"strategic_beta": None, "finite_alpha": None}
    if "XLK" in spreads and "XLK" not in late and "^SP500TR" not in late:
        ids = [quotes[t]["ref"] for t in ("XLK", "^SP500TR")]
        relevance = dict(
            strategic_beta=dict(
                refs=ids,
                text="Check dated ETF overlap before directing a contribution to technology.",
            ),
            finite_alpha=dict(
                refs=ids,
                text="Compare a tilt with holding the displaced asset after friction and tax.",
            ),
        )
        gap = spreads["XLK"]
        if gap.get("5", 0) * gap.get("21", 0) < 0:
            questions.append(
                dict(
                    entity="XLK",
                    refs=ids,
                    question="Does technology leadership extend beyond a few issuers?",
                    uncertainty="Five and 21 session relative returns disagree.",
                    needed="Dated constituent contributions and earnings revisions.",
                )
            )
    missing = idx["metrics"]["missing"]
    return dict(
        kind="market-brief",
        day=day,
        policy=VERSION,
        opportunities=[],
        cutoff=cutoff,
        packet_digest=idx["packet_digest"],
        metadata=dict(
            schema=VERSION,
            session=day,
            cutoff=cutoff,
            generated=generated,
            packet_digest=idx["packet_digest"],
            status="eligible window" if eligible else "interim",
            expected_close=expected,
            observed_close=packet["market_close_session"],
            source_freshness=dict(
                lagged=late,
                coverage=idx["metrics"]["captured_feeds"],
                expected=idx["metrics"]["expected_feeds"],
                new_rss_coverage=coverage,
            ),
        ),
        market=dict(
            prices=quotes,
            sector_minus_sp500tr=spreads,
            units="decimal adjusted returns by sessions, USD closes except index points, share volume",
            semiconductor_index=next((t for t in ("^SOX", "SOXX", "SMH") if t in quotes), None),
            rates_credit_volatility=macro,
            breadth=context["breadth"] if expected == packet["market_close_session"] else {},
            filings=filings,
        ),
        material_changes=changes,
        mandate_relevance=relevance,
        information_gaps=dict(
            missing=missing,
            lagged=late,
            unresolved=[
                "Historical consensus and positioning unavailable",
                "Filing index cannot establish guidance changes",
                "Headline priority may miss regulatory changes",
            ],
            history_gaps=packet.get("history_gaps"),
        ),
        review_candidates=questions,
        next_observations=[
            dict(
                session=day,
                condition="Verify independent close, corporate actions and breadth before comparing.",
            )
        ],
        sources=refs,
    )


def render(b):
    m = b["metadata"]
    market = b["market"]
    f = m["source_freshness"]
    q = market["prices"]

    def line(t):
        if t not in q:
            return t + " unavailable"
        return f"{t} {q[t]['adjusted_returns']['1']:+.2%}" + (" (stale)" if q[t]["lagged"] else "")

    sector = market["sector_minus_sp500tr"].get("XLK", {})
    gap = ", ".join(f"{k}d {sector[k] * 100:+.2f} pp" for k in ("1", "5", "21") if k in sector)
    rates = " · ".join(
        f"{t} {x['value']:g}{'%' if x['unit'] == 'percent' else ''} ({x['date']})"
        for t, x in market["rates_credit_volatility"].items()
    )
    breadth = market["breadth"].get("sector ETFs", dict(up="?", observed=0, expected=len(SECTORS)))
    changes = b["material_changes"]
    filed = {x["ref"] for x in market["filings"]}
    issuers = [
        x["entity"] + " " + x["observation"].get("form", "disclosure") + " (" + x["change"] + ")"
        for x in changes
        if x["ref"] in filed
    ]

    def note(k):
        return (b["mandate_relevance"][k] or {}).get("text", "Insufficient comparative evidence.")

    missing = ", ".join(b["information_gaps"]["missing"]) or "none reported"
    return f"""# Market brief · {b["day"]} · {m["status"]}
Cutoff {b["cutoff"]} · [Evidence and source links](market-brief.json) · SHA-256 {digest(b)}

## What changed
{len(changes)} tracked source revisions or first coverages. {f["new_rss_coverage"]} newly covered headlines, publication novelty unverified.

## Market and sector conditions
Expected close {m["expected_close"]} · adjusted day returns
{line("^SP500TR")} · {line("XLK")} · {line("NVDA")} (single issuer)
Semiconductor proxy {market["semiconductor_index"] or "unavailable"}. XLK versus broad market {gap or "unavailable"}.
Sector ETFs up {breadth["up"]}/{breadth["observed"]} observed of {breadth["expected"]}.
{rates or "Rates, credit and volatility unavailable."}

## Important company or industry developments
{", ".join(issuers[:3]) or "No changed filing identified in scope."} Verify original disclosures before interpreting.

## Potential strategic beta relevance
{note("strategic_beta")}

## Potential finite-capital alpha relevance
{note("finite_alpha")}

## Information missing
{f["coverage"]}/{f["expected"]} feeds. Missing {missing}. Lagged {", ".join(f["lagged"]) or "none identified"}. No consensus or positioning history.

## What to review next
{" ".join(x["question"] + " " + x["needed"] for x in b["review_candidates"])}
{b["next_observations"][0]["condition"]}
Packet {b["packet_digest"]}
"""


def write(root, path, pin):
    private(root)
    idx, context = project(path, pin)
    packet = load(path, pin)
    folder = partition(root, idx["day"]) / (VERSION + "-" + pin)
    private(folder)
    target = folder / "market-brief.json"
    generated = (
        json.loads(_read(target))["metadata"]["generated"] if target.exists() else now().isoformat()
    )
    b = build(packet, idx, context, generated)
    put(target, encode(b))
    md = render(b).encode()
    put(folder / "market-brief.md", md)
    index(root, b["day"], b["kind"], target, digest(b), VERSION, cutoff=b["cutoff"])
    return folder, digest(b), sha256(md).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("root", "packet", "pin"):
        parser.add_argument("--" + key, required=True, type=str if key == "pin" else Path)
    args = parser.parse_args()
    print(*write(args.root, args.packet, args.pin))
