"""On-demand, local-only collection. No model, broker, database or account required."""

import argparse
import json
import os
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from inv.daily.current import Current
from inv.ingest.point_sources import UNIVERSE, capture, now
from inv.performance.providers import _read
from inv.prospective import CAL, window


def encode(value):
    return json.dumps(
        value, sort_keys=True, allow_nan=False, ensure_ascii=False, separators=(",", ":")
    ).encode()


def digest(value):
    return sha256(encode(value)).hexdigest()


def private(root):
    if (
        os.getenv("CI")
        or os.getenv("GITHUB_ACTIONS")
        or not root.is_absolute()
        or root.resolve() != root
        or any((x / ".git").exists() for x in (root, *root.parents))
    ):
        raise ValueError("private directory outside Git required")
    root.mkdir(mode=0o700, exist_ok=True)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o777 != 0o700:
        raise ValueError("require owner-only storage")


def save(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    path.chmod(0o400)


def load(path, pin):
    data = _read(path)
    if sha256(data).hexdigest() != pin:
        raise ValueError("packet digest mismatch")
    return json.loads(data)


def history(folder, filename):
    versions = {}
    previous = None
    first = {}
    prior_cutoffs = {}
    gaps = 0
    for path in sorted(folder.glob("*/" + filename)):
        try:
            pin = _read(path.with_suffix(".sha256")).decode().strip()
            packet = load(path, pin)
        except (ValueError, OSError):
            gaps += 1
            continue
        for row in packet["manifest"]:
            if row["status"] == "captured":
                versions[row["identity"]] = row
                first.setdefault((row["identity"], row["sha256"]), row["first_observed"])
        if packet["kind"] == "premarket":
            prior_cutoffs[packet["session"]] = packet["cutoff"]
        previous = packet["cutoff"]
    return versions, previous, first, prior_cutoffs, gaps


def freeze(folder, filename, rows, start, day, target, opening, outcome):
    versions, previous, first, prior_cutoffs, gaps = history(folder, filename)
    boundary = (CAL.session_open(day) - timedelta(minutes=30)).isoformat()
    boundary = prior_cutoffs.get(day, boundary)
    deadline = opening - timedelta(minutes=30)
    manifest = []
    identities = set()
    for source in rows:
        row = source.copy()
        data = row.pop("data", {}).copy()
        items = data.pop("items", []) if row["source"] in ("rss", "sec") else []
        identity = row["source"] + "/" + row["topic"]
        if row["source"] == "release":
            identity += "/" + row["url"]
        entries = [(identity, row["url"], row["published"], data)]
        for item in items:
            entries.append((identity + "/" + item["url"], item["url"], item.get("published"), item))
        for key, url, pub, content in entries:
            original_key = key
            if key in identities:
                key += "/duplicate/" + digest(content)
                if key in identities:
                    continue
            identities.add(key)
            record = dict(row, identity=key, url=url, published=pub, first_observed=None)
            if row["status"] == "captured":
                seen = row["retrieved"]
                if not seen or (pub and pub > seen):
                    raise ValueError("invalid observation time")
                old = versions.get(key) if versions.get(key, {}).get("url") == url else None
                h = digest(content)
                prior = old and old["sha256"]
                same = prior == h
                record.update(
                    content=content,
                    sha256=h,
                    first_observed=first.get((key, h), first.get((original_key, h), seen)),
                    previous_sha256=prior,
                    change="unchanged" if same else "changed" if prior else "new",
                )
                if pub and pub < boundary:
                    record["context_before_window"] = True
            manifest.append(record)
    # Retain items that have rotated out of bounded feeds since the prior session.
    present = {r["identity"] for r in manifest}
    for key, old in versions.items():
        if (
            key not in present
            and old["source"] in {"rss", "sec"}
            and old["first_observed"] >= boundary
            and ("title" in old["content"] or "accession" in old["content"])
            and (not old["published"] or old["published"] >= boundary)
        ):
            manifest.append(dict(old, carried=True))
    cutoff = now()
    if any(r["retrieved"] and datetime.fromisoformat(r["retrieved"]) > cutoff for r in manifest):
        raise ValueError("clock regression")
    eligible = deadline - timedelta(minutes=20) <= start <= cutoff < deadline
    kind = "outcome" if outcome else "premarket" if eligible else "interim"
    packet = dict(
        history_gaps=gaps,
        previous_session_packet=day in prior_cutoffs,
        coverage="bounded observations only",
        schema="point-v1",
        kind=kind,
        session=day if outcome else target,
        market_close_session=day,
        started=start.isoformat(),
        cutoff=cutoff.isoformat(),
        previous_capture=previous,
        window_start=boundary,
        deadline=deadline.isoformat(),
        universe=UNIVERSE,
        manifest=manifest,
    )
    dest = folder / cutoff.strftime("%Y%m%dT%H%M%S%fZ")
    private(dest)
    pin = digest(packet)
    save((dest / filename).with_suffix(".sha256"), pin.encode())
    save(dest / filename, encode(packet))
    from inv.daily.archive import link_packet

    link_packet(folder.parent, dest / filename, pin)
    print(kind, packet["session"], dest / filename, pin)
    print(
        "observations",
        sum(r["status"] == "captured" for r in manifest),
        "missing",
        sum(r["status"] == "missing" for r in manifest),
    )


def collect(root, outcome=False, portfolio=None, controls=False):
    private(root)
    folder = root / ("outcomes" if outcome else "information")
    private(folder)
    start = now()
    day, target, opening = window(start)
    deadline = opening - timedelta(minutes=30)
    pre = deadline - timedelta(minutes=20) <= start < deadline
    stop = (
        min(deadline - timedelta(seconds=5), start + timedelta(minutes=12))
        if pre and not outcome
        else start + timedelta(minutes=12)
    )
    since = CAL.session_open(day) - timedelta(minutes=30)
    filename = "market_outcome.json" if outcome else "information_packet.json"
    rows = []
    # A partial run is evidence of acquisition only. Never feed it to a model.
    journal = folder / start.strftime("%Y%m%dT%H%M%S%fZ.partial")
    with journal.open("xb") as f:
        for r in capture(day, target, outcome, pre, since, stop, controls):
            f.write(encode(r) + b"\n")
            f.flush()
            rows.append(r)
    if not outcome:
        state = dict(
            source="portfolio",
            topic="current",
            url="private:current",
            status="missing",
            published=None,
            retrieved=None,
            error="not supplied",
        )
        if portfolio:
            try:
                raw = _read(portfolio)
                snap = Current.model_validate_json(raw)
                seen = now()
                if not CAL.session_close(day) <= snap.observed <= seen or seen > stop:
                    raise ValueError("stale")
                state.pop("error")
                state.update(
                    retrieved=seen.isoformat(),
                    status="captured",
                    response_sha256=sha256(raw).hexdigest(),
                    data=snap.model_dump(mode="json"),
                )
            except (OSError, ValueError):
                state["error"] = "invalid or stale"
        rows.append(state)
        if not pre:
            rows.append(
                dict(
                    source="premarket",
                    topic="indicative",
                    url=None,
                    status="missing",
                    published=None,
                    retrieved=None,
                    error="outside window",
                )
            )
    freeze(folder, filename, rows, start, day, target, opening, outcome)
    journal.unlink()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["collect", "outcome"])
    p.add_argument("root", type=Path)
    p.add_argument("--portfolio", type=Path)
    p.add_argument("--controls", action="store_true", help="Also observe VTI and QQQ reference prices")
    args = p.parse_args()
    os.umask(0o077)
    collect(args.root, args.action == "outcome", args.portfolio, args.controls)


if __name__ == "__main__":
    main()
