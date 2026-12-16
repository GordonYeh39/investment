import json
from datetime import timedelta

import pytest

from inv.v4.audit import Window, digest, validate

from .fixtures import raw
from .test_integration import daily


def run(offset, limit, witness=None):
    w, blobs, sources = daily(semantic=False)
    data = w.model_dump(mode="json")
    anchor = w.scheduled["runA6"]
    obj = json.loads(blobs[-1][1])
    obj["started_at_utc"] = (anchor + timedelta(seconds=offset)).isoformat()
    payload = raw(obj)
    blobs[-1] = ("fileA6", payload)
    data["expected"][-1]["sha256"] = digest(payload)
    data["max_early_seconds"] = limit
    if witness is not None:
        data["dispatch_starts"]["runA6"] = (anchor + timedelta(seconds=witness)).isoformat()
    return validate(Window.model_validate(data), blobs, sources)["receipts"]["A6"]


def test_dispatch_edges():
    assert run(-1, 0, -1)["status"] == "FAIL"
    assert run(-1, 180)["status"] == "FAIL"
    assert run(-144, 180, -144)["status"] == "PASS"
    assert run(-180, 180, -180)["status"] == "PASS"
    assert run(-181, 180, -181)["status"] == "FAIL"
    assert run(-144, 180, -143)["status"] == "FAIL"
    assert run(0, 180, -1)["status"] == "FAIL"
    with pytest.raises(ValueError):
        run(-1, 301, -1)


def test_legacy_binding_and_unknown_run():
    w, blobs, sources = daily(semantic=False)
    legacy = w.model_dump_json(exclude={"dispatch_starts", "max_early_seconds"})
    assert Window.model_validate_json(legacy).digest() == digest(legacy.encode())
    w.dispatch_starts["wrong"] = w.scheduled["runA6"]
    assert w.digest() != digest(legacy.encode())
    with pytest.raises(ValueError):
        validate(w, blobs, sources)
