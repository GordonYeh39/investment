"""Synthetic clocks, quotes and answers only."""

from datetime import datetime, timezone
import pytest
from inv.daily import observed, relative as rel
from inv.ingest.point import digest


def test_relative_maturity(monkeypatch):
    days = rel.CAL.sessions_in_range("2026-12-14", "2026-12-21")
    case = dict(
        policy=rel.POLICY,
        mode="preopen-local",
        day="2026-12-14",
        asset="XLK",
        benchmark="^SP500TR",
        baseline=dict(
            target="direction",
            start="2026-12-14",
            end="2026-12-21",
            direction=-1,
            claim=rel.QUESTION,
        ),
    )
    monkeypatch.setattr(rel, "now", lambda: rel.CAL.session_close(days[0]))
    assert rel.assess(case, {})["state"] == "pending"
    for module in [rel, observed]:
        monkeypatch.setattr(module, "now", lambda: datetime(2026, 12, 22, tzinfo=timezone.utc))
    assert rel.assess(case, {})["state"] == "missing"
    paths = {}
    for i, day in enumerate(days):
        d = str(day.date())
        stamp = rel.CAL.session_close(day).isoformat()

        def row(k, c, at=stamp):
            return dict(identity=k, content=c, retrieved=at, status="captured")

        items = [row("fred/DTB3", dict(observations=[["2026-12-04", 4], ["2026-12-10", 4]]))]
        for asset in ["XLK", "SPY", "IEF", "^SP500TR"]:
            r = 0.02 if asset == "^SP500TR" else 0.01
            items.append(
                row(
                    "price/" + asset,
                    dict(
                        session=d,
                        close=100 * (1 + r) ** (i + 1),
                        previous_close=100 * (1 + r) ** i,
                        actions={},
                        adjusted_returns={"1": r},
                    ),
                )
            )
        p = dict(kind="outcome", session=d, cutoff=stamp, manifest=items)
        paths[d] = (p, digest(p))

    def load(p, pin):
        assert digest(p) == pin
        return p

    for mod in [rel, observed]:
        monkeypatch.setattr(mod, "load", load)
    result = rel.assess(case, paths)
    assert result["baseline_hit"] and result["answer"] is None
    assert result["spread"] == pytest.approx(1.01**5 - 1.02**5)
    assert result["xlk"] > 0
    del paths["2026-12-16"]
    assert rel.assess(case, paths)["gap"] == "2026-12-16"


def test_review_is_separate_and_time_bound(monkeypatch):
    at = "2026-12-14T14:01:00+00:00"
    ctx = dict(packet_digest="packet", evidence=[["id", "XLK", "close", at]])
    case = dict(
        day="2026-12-14",
        mode="preopen-local",
        frozen=at,
        cutoff=at,
        packet_digest="packet",
        context_digest=digest(ctx),
        experiment="test",
        opportunities=[],
    )
    item = dict(
        kind="interpretation", statement="fixture", citations=[dict(ref="id", first_observed=at)]
    )
    answer = dict(
        judgment="abstain",
        interpretation=item,
        contrary=item,
        uncertainty="fixture",
        invalidation="fixture",
    )
    runtime = dict(
        requested_at=at,
        responded_at=at,
        model=rel.TASKS[rel.DEEP].model,
        effort="max",
        request_digest="a" * 64,
        response_digest="b" * 64,
    )
    monkeypatch.setattr(rel, "publish", lambda root, x: x)
    monkeypatch.setattr(rel, "now", lambda: datetime.fromisoformat(at))
    saved = rel.attach(None, case, ctx, answer, runtime)
    assert saved["question"] == digest(case) and saved["verification"] == "unverified local record"
    with pytest.raises(ValueError):
        rel.attach(None, case, ctx, answer, runtime | dict(model="other"))
    with pytest.raises(ValueError):
        rel.attach(
            None,
            case,
            ctx,
            answer | dict(contrary=item | dict(citations=[dict(ref="unknown", first_observed=at)])),
            runtime,
        )
    monkeypatch.setattr(rel, "now", lambda: rel.CAL.session_open(case["day"]))
    with pytest.raises(ValueError):
        rel.attach(None, case, ctx, answer, runtime)
