"""Guard the observed pilot separately from entirely synthetic accounting checks."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from inv import core, core_forward, pilot_review, prospective

PILOT = Path("prospective/benchmark-v1")
FIRST = "c65b2271ead4d5bd953a85288b86472d7db32ac009ad9510ddf79b7e7c03cac5"


def test_observation_history_starts_at_freeze_and_matches_attempts():
    paths = sorted((PILOT / "records").glob("*.json"))
    assert paths and hashlib.sha256(paths[0].read_bytes()).hexdigest() == FIRST
    prior = None
    for path in paths:
        row = json.loads(path.read_bytes())
        attempt = json.loads((PILOT / "attempts" / (row["run"] + ".json")).read_bytes())
        assert attempt["status"] == "recorded"
        for k in ("run", "commit", "sources", "received"):
            assert row[k] == attempt[k]
        assert row.get("prior") == prior
        assert row["asof"] == path.stem
        assert set(row["books"]) == {"cash", "core", "spy"}
        assert row["start"] == "2026-12-14"
        asof, target, deadline = core_forward.cutoff(pd.Timestamp(row["frozen"]))
        assert (row["asof"], row["target"]) == (asof, target)
        assert (
            pd.Timestamp(row["received"])
            <= pd.Timestamp(row["frozen"])
            <= pd.Timestamp(attempt["finished"])
            < deadline
        )
        for book in row["books"].values():
            values = np.array(book["values"])
            assert len(values) == 5 and (values >= -1e-9).all()
            assert book["nav"] == pytest.approx(values.sum() - 0.001 * values[:-1].sum(), abs=1e-8)
        prior = hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize(
    "defect",
    [
        "failed",
        "other_commit",
        "other_branch",
        "late",
        "before_run",
        "altered_parent",
        "changed_engine",
    ],
)
def test_refuse_unverified_publication(monkeypatch, defect):
    path = PILOT / "records/2026-12-10.json"
    row = json.loads(path.read_bytes())
    receipt = {
        "head_sha": row["commit"],
        "conclusion": "success",
        "head_branch": "research/experiment-runner",
        "run_started_at": "2026-12-11T22:20:26Z",
        "updated_at": "2026-12-11T22:21:30Z",
    }
    changes = {
        "failed": ("conclusion", "failure"),
        "other_commit": ("head_sha", "other"),
        "other_branch": ("head_branch", "main"),
        "late": ("updated_at", row["deadline"]),
        "before_run": ("run_started_at", "2026-12-11T22:21:27Z"),
    }
    if defect in changes:
        key, val = changes[defect]
        receipt[key] = val

    def git(*args):
        return {
            "--format=%P": "other" if defect == "altered_parent" else row["commit"],
            "--format=%cI": "2026-12-11T22:21:26Z",
            "--format=%ce": "41898282+github-actions[bot]@users.noreply.github.com",
        }[args[2]]

    monkeypatch.setattr(prospective, "git", git)
    monkeypatch.setenv("GITHUB_REPOSITORY", "test/test")
    monkeypatch.setenv("GH_TOKEN", "dummy")

    def fake_get(url, **kwargs):
        return prospective.httpx.Response(
            200, json=receipt, request=prospective.httpx.Request("GET", url)
        )

    monkeypatch.setattr(prospective.httpx, "get", fake_get)
    if defect == "late":
        assert prospective.receipt_for(path, row["engine"])[1] is None
    else:
        with pytest.raises(ValueError):
            prospective.receipt_for(
                path, "changed" if defect == "changed_engine" else row["engine"]
            )


def test_delayed_benchmark_two_marks_and_cash_opportunity_cost():
    # Wholly synthetic dates and growth factors. Never write to a prospective ledger.
    days = prospective.CAL.sessions_in_range("2024-06-25", "2024-07-10")
    data = pd.DataFrame(1.0, index=days, columns=[*core.FUNDS, "cash"])
    data.loc["2024-07-05"] = [1.1, 1.0, 0.95, 1.0, 1.001]
    rows = []
    prior = receipt = None
    for stamp in (
        "2024-07-02T22:00Z",
        "2024-07-03T18:00Z",
        "2024-07-05T22:00Z",
        "2024-07-08T22:00Z",
    ):
        now = pd.Timestamp(stamp)
        end, _, _ = core_forward.cutoff(now)
        prior = core_forward.observe(data.loc[:end], now, prior, receipt, benchmarks_only=True)
        rows.append(prior)
        receipt = now + pd.Timedelta(minutes=1)
    assert prior["marked"] == "2024-07-05"
    books = prior["books"]
    assert books["cash"]["nav"] == pytest.approx(1001.0)
    assert books["spy"]["nav"] == pytest.approx(1000 / 1.001 * 1.1 * 0.999)
    assert books["core"]["nav"] == pytest.approx(1000 / 1.001 * (0.6 * 1.1 + 0.4 * 0.95) * 0.999)
    assert books["core"]["fees"] == pytest.approx(1000 - 1000 / 1.001)

    assert "zero marks" in pilot_review.summary(rows[:1], pd.Timestamp("2024-07-02T23:00Z"))
    first = pilot_review.summary(rows[:3], pd.Timestamp("2024-07-05T23:00Z"))
    assert "First holding return pending" in first
    assert "paid 1.00 · exit reserve 1.00" in first
    result = pilot_review.summary(rows, pd.Timestamp("2024-07-08T23:00Z"))
    assert "last session +10.000%" in result
    assert "last session +4.000%" in result
    assert "vs 60/40 +5.988%" in result
    with pytest.raises(ValueError, match="missing"):
        pilot_review.summary(rows[:2] + rows[-1:], now)
    with pytest.raises(ValueError, match="missed"):
        pilot_review.summary(rows, pd.Timestamp("2024-07-10T22:00Z"))


def test_frozen_pilot_review_has_no_phantom_performance(monkeypatch):
    row = json.loads((PILOT / "records/2026-12-10.json").read_bytes())

    def receipt(path, engine):
        assert engine == row["engine"]
        return row, None

    monkeypatch.setattr(prospective, "receipt_for", receipt)
    with pytest.raises(ValueError, match="unverified"):
        pilot_review.verified_history()
    assert "PENDING" in pilot_review.summary([row], pd.Timestamp("2026-12-12T12:00Z"))
    due = pilot_review.summary([row], pd.Timestamp("2026-12-15T22:00Z"))
    assert "Observation due through 2026-12-14" in due
