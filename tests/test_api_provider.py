"""Offline SDK transport only. No model result or spending authorization."""

import json
from unittest.mock import Mock

import httpx2
import pytest

from inv.daily import api_provider as api
from inv.ingest.canonical import digest


@pytest.mark.parametrize(
    "failure", ["approval", "race", "oversize", "timeout", "reroute", "invalid", None]
)
def test_one_shot(monkeypatch, failure):
    task = api.MINI
    raw = api.SAMPLE.encode()
    spec = api.TASKS[task]
    args = api.payload(task, raw)
    request = dict(**args, max_output_tokens=512, store=False, service_tier="default")
    approval = dict(
        task=task,
        expires=str(api.now().date()),
        input_digest=digest(request),
        micro_usd=100 if failure == "approval" else 100000,
    )
    claims = Mock(return_value=failure != "race")
    calls = []
    records = []

    def handle(req):
        calls.append(req.url.path)
        if req.url.path.endswith("/input_tokens"):
            return httpx2.Response(
                200,
                json={
                    "input_tokens": 2001 if failure == "oversize" else 80,
                    "object": "response.input_tokens",
                },
            )
        assert json.loads(req.content) == request
        if failure == "timeout":
            raise httpx2.ReadTimeout("fixture")
        answer = "{}" if failure == "invalid" else '{"ref":"sample-1","event":"filing"}'
        return httpx2.Response(
            200,
            json=dict(
                id="fixture",
                object="response",
                model="wrong" if failure == "reroute" else spec.model,
                status="completed",
                service_tier="default",
                reasoning=args["reasoning"],
                output=[
                    dict(
                        type="message",
                        role="assistant",
                        content=[dict(type="output_text", text=answer)],
                    )
                ],
                usage=dict(
                    input_tokens=80,
                    input_tokens_details={"cached_tokens": 0, "cache_write_tokens": 0},
                    output_tokens=20,
                    total_tokens=100,
                ),
            ),
        )

    monkeypatch.setenv("OPENAI_API_KEY", "offline-fixture")

    class Offline(httpx2.Client):
        def __init__(self, **kwargs):
            super().__init__(transport=httpx2.MockTransport(handle), **kwargs)

    monkeypatch.setattr(httpx2, "Client", Offline)
    provider = api.ApiDiagnostic(task, approval, lambda r: records.append(r.copy()), claims)
    if failure:
        with pytest.raises(RuntimeError):
            provider.generate(raw)
        assert records[-1]["status"] != "DIAGNOSTIC"
    else:
        assert provider.generate(raw)["event"] == "filing"
        assert records[-1]["uncached_estimate_micro_usd"] == 150
    assert len(calls) == (
        0 if failure in ("approval", "race") else 1 if failure == "oversize" else 2
    )
    assert claims.call_count == (0 if failure == "approval" else 1)
    assert "offline-fixture" not in json.dumps(records)
    with pytest.raises(RuntimeError):
        provider.generate(raw)


def test_inert_template():
    from pathlib import Path
    import re
    import yaml

    folder = Path(__file__).parents[1] / "research/runtime"
    workflow = yaml.load((folder / "manual.yml.example").read_text(), Loader=yaml.BaseLoader)
    assert list(workflow["on"]) == ["workflow_dispatch"]
    steps = workflow["jobs"]["diagnostic"]["steps"]
    for step in steps[:-1]:
        assert "secrets." not in str(step)
        if "uses" in step:
            assert re.fullmatch(r"actions/[a-z-]+@[a-f0-9]{40}", step["uses"])
    assert not json.loads((folder / "approval.json.example").read_bytes())["enabled"]
