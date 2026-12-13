"""Private date partitions. Index immutable records by reference, never copy packets."""

import argparse
from datetime import date, datetime
from pathlib import Path

from inv.ingest.point import digest, encode, load, private, save
from inv.performance.providers import _read


def partition(root, day):
    date.fromisoformat(day)
    private(root)
    for part in ("01_DAILY", day[:4], day[5:7], day):
        root = root / part
        private(root)
    return root


def put(path, raw):
    if path.exists():
        if _read(path) != raw:
            raise ValueError("conflicting immutable record")
    else:
        save(path, raw)


def index(root, day, kind, path, pin, policy=None, opportunities=(), cutoff=None, experiment=None):
    folder = partition(root, day)
    record = {
        "day": day,
        "kind": kind,
        "path": str(path.relative_to(root)),
        "sha256": pin,
        "policy": policy,
        "opportunities": sorted(set(opportunities)),
        "cutoff": cutoff,
    }
    if experiment and experiment != policy:
        record["experiment"] = experiment
    put(folder / (digest(record) + ".index.json"), encode(record))


def link_packet(root, path, pin):
    packet = load(path, pin)
    index(root, packet["session"], packet["kind"], path, pin, cutoff=packet["cutoff"])


def publish(root, record):
    day = record["day"]
    pin = digest(record)
    path = partition(root, day) / (pin + ".json")
    put(path, encode(record))
    index(
        root,
        day,
        record["kind"],
        path,
        pin,
        record["policy"],
        record["opportunities"],
        record.get("cutoff"),
        record.get("experiment"),
    )
    return pin


def freeze_batch(root, batch):
    """Persist before open. A local digest is not an independent receipt."""
    from inv.ingest.point import now
    from inv.prospective import CAL

    day = str(batch.target)
    if not batch.frozen <= now() < CAL.session_open(day):
        raise ValueError("not a timely prospective freeze")
    if not any(
        p["kind"] == "premarket" and datetime.fromisoformat(p["cutoff"]) <= batch.frozen
        for p in retrieve(root, start=day, end=day, packet=batch.packet)
    ):
        raise ValueError("missing session packet")
    return publish(
        root,
        {
            "day": day,
            "kind": "pending-batch",
            "policy": batch.policy,
            "opportunities": sorted({x.opportunity for x in (*batch.theses, *batch.orders)}),
            "decision": batch.digest(),
            "batch": batch.model_dump(mode="json"),
        },
    )


def retrieve(
    root,
    *,
    start="",
    end="9999",
    opportunity=None,
    policy=None,
    experiment=None,
    packet=None,
    cutoff=None,
    state=None,
    entity=None,
    source=None,
    category=None,
    event=None,
    model=None,
):
    """Latest prediction status as of end, or complete records for matching days."""
    latest = {}
    for path in sorted((root / "01_DAILY").glob("*/*/*/*.index.json")):
        idx = load(path, path.name.split(".")[0])
        if (
            not start <= idx["day"] <= end
            or (opportunity and opportunity not in idx["opportunities"])
            or (policy and policy != idx["policy"])
            or (experiment and experiment != (idx.get("experiment") or idx["policy"]))
            or (packet and idx["sha256"] != packet and idx["kind"] != "reconstructed-input")
            or (cutoff and cutoff != idx["cutoff"])
        ):
            continue
        rec = load(root / idx["path"], idx["sha256"])
        # Raw diagnostic stages have a type in the index only. Keep original bytes intact.
        if idx["kind"] == "reconstructed-input" and packet and digest(rec["packet"]) != packet:
            continue
        if model and rec.get("runtime", {}).get("model") != model:
            continue
        if any((entity, source, category, event)):
            for row in rec.get("records", []):
                if (
                    entity
                    and entity not in row["entities"]
                    or source
                    and source != row["source"]
                    or category
                    and category != row["category"]
                    or event
                    and event != row["event"]
                ):
                    continue
                yield dict(
                    day=idx["day"], cutoff=idx["cutoff"], packet_digest=rec["packet_digest"], **row
                )
            continue
        if not state:
            yield rec
        else:
            for item in rec.get("predictions", []):
                if not opportunity or item["opportunity"] == opportunity:
                    latest[(idx.get("experiment"), idx["policy"], item["id"])] = item
    yield from (p for p in latest.values() if p["state"] == state)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    for field in (
        "start",
        "end",
        "opportunity",
        "policy",
        "experiment",
        "packet",
        "cutoff",
        "state",
        "entity",
        "source",
        "category",
        "event",
        "model",
    ):
        p.add_argument("--" + field, default=argparse.SUPPRESS)
    for rec in retrieve(**vars(p.parse_args())):
        print(encode(rec).decode())
