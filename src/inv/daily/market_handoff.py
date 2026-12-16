"""Producer manifest for the public brief pair; no brokerage, network or model."""

import argparse
import json
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

SCHEMA = "market-brief-handoff-v1"


def _hash(raw):
    return sha256(raw).hexdigest()


def _check(raw, pin, label):
    if not isinstance(raw, bytes) or _hash(raw) != pin:
        raise ValueError(f"{label} missing or SHA256 mismatch")


def _instant(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("timestamp without timezone")
    return parsed


def _metadata(brief_raw, markdown_raw, json_pin, md_pin, packet_pin):
    _check(brief_raw, json_pin, "brief JSON")
    _check(markdown_raw, md_pin, "brief Markdown")
    brief = json.loads(brief_raw)
    meta = brief["metadata"]
    session = brief["day"]
    if date.fromisoformat(session).isoformat() != session:
        raise ValueError("invalid session date")
    cutoff = _instant(brief["cutoff"])
    generated = _instant(meta["generated"])
    if (
        brief["kind"] != "market-brief"
        or meta["session"] != session
        or meta["cutoff"] != brief["cutoff"]
        or brief["packet_digest"] != packet_pin
        or meta["packet_digest"] != packet_pin
        or meta["status"] not in ("eligible window", "interim")
        or generated < cutoff
        or cutoff.astimezone(ZoneInfo("America/New_York")).date().isoformat() != session
    ):
        raise ValueError("brief metadata or packet binding mismatch")
    lines = markdown_raw.decode("utf-8").splitlines()
    if (
        len(lines) < 2
        or lines[0] != f"# Market brief · {session} · {meta['status']}"
        or lines[1]
        != (
            f"Cutoff {brief['cutoff']} · [Evidence and source links](market-brief.json)"
            f" · SHA-256 {json_pin}"
        )
    ):
        raise ValueError("Markdown metadata or JSON binding mismatch")
    return {
        "session": session,
        "cutoff": brief["cutoff"],
        "brief_generated_at": meta["generated"],
        "status": meta["status"],
        "expected_close": meta["expected_close"],
        "observed_close": meta["observed_close"],
        "packet_sha256": packet_pin,
        "files": {
            "market-brief.json": {"sha256": json_pin, "size": len(brief_raw)},
            "market-brief.md": {"sha256": md_pin, "size": len(markdown_raw)},
        },
    }


def build(brief_raw, markdown_raw, packet_raw, json_pin, md_pin, packet_pin, producer_run_id):
    """Bind original bytes; the caller must obtain the actual run ID from platform history."""
    if not isinstance(producer_run_id, str) or not producer_run_id.strip():
        raise ValueError("actual producer run ID required")
    _check(packet_raw, packet_pin, "information packet")
    payload = _metadata(brief_raw, markdown_raw, json_pin, md_pin, packet_pin)
    packet = json.loads(packet_raw)
    if (
        packet["session"] != payload["session"]
        or packet["cutoff"] != payload["cutoff"]
        or packet["market_close_session"] != payload["observed_close"]
    ):
        raise ValueError("packet session, cutoff or prior close mismatch")
    if payload["status"] == "eligible window":
        local = ZoneInfo("America/New_York")
        started = _instant(packet["started"]).astimezone(local)
        cutoff = _instant(packet["cutoff"]).astimezone(local)
        if (
            packet["kind"] != "premarket"
            or started.date() != cutoff.date()
            or not cutoff.replace(hour=8, minute=40, second=0, microsecond=0)
            <= started
            <= cutoff
            < cutoff.replace(hour=9, minute=0, second=0, microsecond=0)
            or payload["observed_close"] != payload["expected_close"]
        ):
            raise ValueError("ineligible premarket window or prior close")
    return json.dumps(
        dict(schema=SCHEMA, producer_run_id=producer_run_id, **payload),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def verify(manifest_raw, manifest_pin, brief_raw, markdown_raw, session, producer_run_id):
    """Consumer checks an independently supplied manifest pin and expected platform run."""
    _check(manifest_raw, manifest_pin, "handoff manifest")
    manifest = json.loads(manifest_raw)
    if (
        manifest["schema"] != SCHEMA
        or manifest["session"] != session
        or not producer_run_id
        or manifest["producer_run_id"] != producer_run_id
    ):
        raise ValueError("manifest schema, session or producer run mismatch")
    files = manifest["files"]
    expected = _metadata(
        brief_raw,
        markdown_raw,
        files["market-brief.json"]["sha256"],
        files["market-brief.md"]["sha256"],
        manifest["packet_sha256"],
    )
    if manifest != dict(schema=SCHEMA, producer_run_id=producer_run_id, **expected):
        raise ValueError("manifest metadata mismatch")
    return manifest


def write(folder, packet, json_pin, md_pin, packet_pin, producer_run_id):
    """Append a manifest to the existing immutable pair on the authorized private host."""
    from inv.daily.archive import put
    from inv.ingest.point import private
    from inv.performance.providers import _read

    private(folder)
    private(packet.parent)
    brief = _read(folder / "market-brief.json")
    markdown = _read(folder / "market-brief.md")
    raw = build(brief, markdown, _read(packet), json_pin, md_pin, packet_pin, producer_run_id)
    path = folder / "market-brief.manifest.json"
    put(path, raw)
    pin = _hash(raw)
    checked = verify(
        _read(path),
        pin,
        _read(folder / "market-brief.json"),
        _read(folder / "market-brief.md"),
        json.loads(brief)["day"],
        producer_run_id,
    )
    return path, pin, checked["status"]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--packet", type=Path, required=True)
    for key in ("json-pin", "md-pin", "packet-pin", "producer-run-id"):
        p.add_argument("--" + key, required=True)
    print(*write(**vars(p.parse_args())))
