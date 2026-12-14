"""Public synthetic facts only. Private file operations run separately outside CI."""

import json
import os
import subprocess
import sys
from hashlib import sha256
from tempfile import TemporaryDirectory
from pathlib import Path
import pytest
from inv.daily import brief
from inv.ingest.point import digest, encode, save


def fixture():
    cutoff = "2025-12-15T13:48:00+00:00"

    def row(source, topic, c):
        return dict(
            source=source,
            topic=topic,
            identity=source + "/" + topic,
            sha256=digest(c),
            url="https://example.org/" + topic,
            first_observed=cutoff,
            published=None,
            retrieved=cutoff,
            status="captured",
            content=c,
            change="new",
        )

    quotes = [
        row(
            "price",
            t,
            dict(
                close=101,
                previous_close=100,
                adjusted_returns={"1": 0.01, "5": v, "21": -v},
                actions={},
                volume=5,
                session="2025-12-12",
            ),
        )
        for t, v in [("XLK", 0.03), ("^SP500TR", 0.01)]
    ]
    news = row("rss", "test", dict(title="Old", symbols=[]))
    news["published"] = "2025-11-01T12:00:00+00:00"
    return dict(
        schema="point-v1",
        kind="premarket",
        session="2025-12-15",
        market_close_session="2025-12-12",
        cutoff=cutoff,
        started="2025-12-15T13:40:00+00:00",
        previous_capture=None,
        history_gaps=0,
        manifest=quotes
        + [
            news,
            row("portfolio", "current", {"private": "NEVER_COPY"}),
            dict(
                source="premarket",
                topic="indicative",
                identity="pm",
                retrieved=None,
                status="missing",
            ),
        ],
    )


def test_brief(monkeypatch):
    p = fixture()
    monkeypatch.setattr("inv.daily.packet.load", lambda *args: p)

    def build():
        idx, ctx = brief.project(None, digest(p))
        return brief.build(p, idx, ctx, p["cutoff"])

    b = build()
    assert b["metadata"]["status"] == "eligible window"
    assert b["metadata"]["source_freshness"]["new_rss_coverage"] == 1
    assert b["market"]["sector_minus_sp500tr"]["XLK"]["5"] == pytest.approx(0.02)
    assert b["market"]["semiconductor_index"] is None
    assert b["information_gaps"]["missing"] == ["premarket/indicative"]
    assert all(
        r["ref"] in b["sources"] and r["change"] == "first coverage" for r in b["material_changes"]
    )
    assert b["review_candidates"] and "5d +2.00 pp" in brief.render(b)
    assert "NEVER_COPY" not in json.dumps(b) + brief.render(b)
    p["session"] = "2025-12-16"
    b = build()
    assert not b["review_candidates"] and "stale" in brief.render(b)
    assert b["metadata"]["status"] == "interim"
    p["manifest"] = p["manifest"][2:]
    assert not build()["market"]["prices"] and "unavailable" in brief.render(build())
    p["manifest"][0]["published"] = "2025-12-16T00:00:00+00:00"
    with pytest.raises(ValueError, match="invalid source"):
        build()


@pytest.mark.skipif(
    bool(os.getenv("CI") or os.getenv("GITHUB_ACTIONS") or Path("/tmp/.git").exists()),
    reason="private host only",
)
def test_cli():
    with TemporaryDirectory(dir=Path("/tmp").resolve()) as d:
        p = Path(d) / "packet.json"
        a = fixture()
        save(p, encode(a))
        args = [
            sys.executable,
            "-m",
            "inv.daily.brief",
            "--root",
            d,
            "--packet",
            str(p),
            "--pin",
            digest(a),
        ]
        one = subprocess.check_output(args, text=True)
        assert one == subprocess.check_output(args, text=True)
        folder, j, m = one.split()
        for ext, h in [("json", j), ("md", m)]:
            data = (Path(folder) / ("market-brief." + ext)).read_bytes()
            assert sha256(data).hexdigest() == h and b"NEVER_COPY" not in data
        assert j in data.decode()
        with pytest.raises(ValueError):
            brief.write(Path(d), p, "a" * 64)


@pytest.mark.skipif(
    bool(os.getenv("CI") or os.getenv("GITHUB_ACTIONS") or Path("/tmp/.git").exists()),
    reason="private host only",
)
def test_append_journal():
    from inv.daily.archive import publish, retrieve, put, partition

    with TemporaryDirectory(dir="/tmp") as d:
        root = Path(d)
        for case, mode, intent, model in [
            ("P1", "proactive", None, "unavailable"),
            ("R1", "requested", "replace A", "abstain"),
        ]:
            rec = dict(
                day="2026-01-05",
                kind="review",
                policy="synthetic",
                opportunities=[case],
                cutoff="2026-01-05T13:50:00Z",
                at="2026-01-05T14:05:00Z",
                mode=mode,
                intent=intent,
                model=model,
                review="no action",
                actual=None,
            )
            pin = publish(root, rec)
            outcome = rec | dict(
                day="2026-01-07",
                at="2026-01-07T15:00:00Z",
                kind="outcome",
                parent=pin,
                observation="missing tax evidence",
            )
            later = publish(root, outcome)
            assert later != pin and publish(root, rec) == pin
            with pytest.raises(ValueError, match="conflicting"):
                put(partition(root, rec["day"]) / (pin + ".json"), encode(outcome))
            assert list(retrieve(root, opportunity=case)) == [rec, outcome]
            assert list(retrieve(root, packet=pin)) == [rec]
