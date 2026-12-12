"""Protocol fixtures only. No inference, account access or paper evidence."""

import asyncio
import json

import pytest

from inv.daily import packet
from inv.daily.codex_provider import CodexDiagnostic
from inv.daily.intelligence import Research, validate


def test_output_requires_known_evidence_and_observation_time():
    stamp = "2026-12-12T12:00:00+00:00"
    context = {"evidence": [["ref", "sample", "close", stamp]]}
    item = dict(
        kind="interpretation",
        statement="No conclusion",
        citations=[dict(ref="ref", first_observed=stamp)],
    )
    response = {k: [] for k in Research.model_fields}
    response.update(regime=item, action="none", justification=item)
    assert validate(response, context).action == "none"
    for key in ("ref", "first_observed"):
        bad = json.loads(json.dumps(response))
        bad["regime"]["citations"][0][key] = "invalid"
        with pytest.raises(ValueError):
            validate(bad, context)
    with pytest.raises(ValueError):
        validate({}, context)


def test_legacy_replay_rejects_malformed_decision(monkeypatch):
    class Fixture:
        def verified_settings(self):
            return packet.FROZEN_RUNTIME

        def generate(self, raw):
            return dict(decision={}, reviewed=[], rejected=[], abstentions=[], rationale="fixture")

    monkeypatch.setattr(packet, "prepare", lambda *args: dict(packet=dict(session="2026-12-11")))
    result, pending = packet.research(None, "pin", "test", "AI-v1", provider=Fixture())
    assert result["status"] == "BLOCKED" and pending is None


def test_stdio_turn_binding_and_reroute():
    # No subprocess. Exercise the exact message parser, including out-of-order notifications.
    async def fixture(reroute):
        client = CodexDiagnostic()
        client.meta.update(thread="a", model="fixture", effort="test")
        client.early = []

        class Pipe:
            def write(self, data):
                assert json.loads(data)["params"]["outputSchema"] == Research.model_json_schema()

            async def drain(self):
                pass

        client.proc = type("Process", (), {"stdout": asyncio.StreamReader(), "stdin": Pipe()})()
        base = dict(threadId="a", turnId="b")
        messages = [
            dict(method="thread/tokenUsage/updated", params=dict(base, tokenUsage={"fixture": 1})),
            dict(id=5, result=dict(turn=dict(id="b"))),
            dict(
                method="model/rerouted" if reroute else "item/completed",
                params=dict(base, item=dict(type="agentMessage", text="{}")),
            ),
            dict(
                method="turn/completed",
                params=dict(threadId="a", turn=dict(id="b", status="completed")),
            ),
        ]
        for msg in messages:
            client.proc.stdout.feed_data(json.dumps(msg).encode() + b"\n")
        client.proc.stdout.feed_eof()
        assert await client.turn(b"{}") == {}
        assert client.meta["usage"] == {"fixture": 1}

    asyncio.run(fixture(False))
    with pytest.raises(ValueError, match="unexpected runtime"):
        asyncio.run(fixture(True))
