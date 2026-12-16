"""Synthetic producer/consumer handoff regression; no private files or identifiers."""

import json
import unittest
from hashlib import sha256

from inv.daily.market_handoff import build, verify


def raw(value):
    return json.dumps(value, sort_keys=True).encode()


def pin(value):
    return sha256(value).hexdigest()


def fixture():
    day = "2024-01-03"
    cutoff = day + "T13:42:00+00:00"
    packet = raw(dict(
        session=day, cutoff=cutoff, started=day + "T13:40:00+00:00",
        kind="premarket", market_close_session="2024-01-02",
    ))
    meta = dict(
        session=day, cutoff=cutoff, generated=day + "T13:43:00+00:00",
        packet_digest=pin(packet), status="eligible window",
        expected_close="2024-01-02", observed_close="2024-01-02",
    )
    brief = raw(dict(
        kind="market-brief", day=day, cutoff=cutoff,
        packet_digest=pin(packet), metadata=meta,
    ))
    md = (
        f"# Market brief · {day} · eligible window\n"
        f"Cutoff {cutoff} · [Evidence and source links](market-brief.json)"
        f" · SHA-256 {pin(brief)}\n"
    ).encode()
    return day, brief, md, packet


class TestHandoff(unittest.TestCase):
    def test_roundtrip_and_determinism(self):
        day, b, m, p = fixture()
        args = (b, m, p, pin(b), pin(m), pin(p), "synthetic-run")
        manifest = build(*args)
        self.assertEqual(build(*args), manifest)
        checked = verify(manifest, pin(manifest), b, m, day, "synthetic-run")
        self.assertEqual(checked["status"], "eligible window")

    def test_producer_rejects_wrong_inputs(self):
        for field in ("json", "md", "packet", "run"):
            with self.subTest(field=field):
                _, b, m, p = fixture()
                args = [b, m, p, pin(b), pin(m), pin(p), "synthetic-run"]
                if field == "run":
                    args[6] = ""
                else:
                    args[["json", "md", "packet"].index(field)] += b" "
                with self.assertRaises(ValueError):
                    build(*args)

    def test_consumer_rejects_bad_inputs(self):
        for field in ("missing", "manifest", "json", "md", "date", "run"):
            with self.subTest(field=field):
                day, b, m, p = fixture()
                manifest = build(b, m, p, pin(b), pin(m), pin(p), "synthetic-run")
                args = [manifest, pin(manifest), b, m, day, "synthetic-run"]
                if field == "missing":
                    args[0] = None
                elif field in ("manifest", "json", "md"):
                    args[dict(manifest=0, json=2, md=3)[field]] += b" "
                elif field == "date":
                    args[4] = "2024-01-04"
                elif field == "run":
                    args[5] = "other-run"
                with self.assertRaises(ValueError):
                    verify(*args)

    def test_rejects_wrong_json_binding_even_with_matching_md_hash(self):
        _, b, m, p = fixture()
        m = m.replace(pin(b).encode(), b"0" * 64)
        with self.assertRaisesRegex(ValueError, "Markdown"):
            build(b, m, p, pin(b), pin(m), pin(p), "synthetic-run")

    def test_rejects_packet_with_valid_hash_but_wrong_date(self):
        _, b, m, p = fixture()
        new = p.replace(b'"session": "2024-01-03"', b'"session": "2024-01-04"')
        b2 = b.replace(pin(p).encode(), pin(new).encode())
        m2 = m.replace(pin(b).encode(), pin(b2).encode())
        with self.assertRaisesRegex(ValueError, "packet session"):
            build(b2, m2, new, pin(b2), pin(m2), pin(new), "synthetic-run")

    def test_rejects_tampered_manifest_when_rehashed(self):
        day, b, m, p = fixture()
        manifest = json.loads(build(b, m, p, pin(b), pin(m), pin(p), "synthetic-run"))
        manifest["files"]["market-brief.md"]["size"] += 1
        amended = raw(manifest)
        with self.assertRaisesRegex(ValueError, "metadata"):
            verify(amended, pin(amended), b, m, day, "synthetic-run")
