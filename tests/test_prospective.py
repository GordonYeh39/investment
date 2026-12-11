import numpy as np
import pandas as pd
import pytest

from inv import kernel
from inv import prospective as p


@pytest.fixture
def frame():
    days = p.CAL.sessions_in_range("2024-01-02", "2024-07-12")
    f = pd.DataFrame({"SPX": 100.0, "VIX": 20.0, "adj": np.linspace(1, 2, len(days))}, index=days)
    f.loc[days[74], ["SPX", "VIX"]] = [89.0, 35.0]
    return f


def after(f, i):
    return p.CAL.session_close(f.index[i]) + pd.Timedelta(minutes=15)


def test_forward_equals_observed_replay(frame):
    prior = None
    for i in range(74, 98):
        row = p.advance(frame.iloc[: i + 1], after(frame, i), prior, after(frame, i - 1))
        for version, hold in kernel.VERSIONS.items():
            actual = row["books"][version]
            if i == 74:
                assert actual["decision"] == "buy" and actual["fills"] == 0
            else:
                nav, fills, _ = kernel.simulate(
                    frame.adj.to_numpy()[: i + 1], kernel.signals(frame), hold
                )
                assert actual["fills"] == len(fills)
                assert actual["nav"] == round(nav[-1], 2)
        prior = row


def test_missed_entry_no_backfill_and_gap_quarantine(frame):
    initial = p.advance(frame.iloc[:75], after(frame, 74))
    for i, stamp in [(75, None), (75, p.CAL.session_open(frame.index[75])), (76, after(frame, 74))]:
        row = p.advance(frame.iloc[: i + 1], after(frame, i), initial, stamp)
        assert all(b["settled"] == "missed" and b["fills"] == 0 for b in row["books"].values())
    held = p.advance(frame.iloc[:76], after(frame, 75), initial, after(frame, 74))
    with pytest.raises(ValueError, match="quarantine"):
        p.advance(frame.iloc[:78], after(frame, 77), held, after(frame, 75))


def test_late_duplicate_stale_revised_and_tampered(frame):
    initial = p.advance(frame.iloc[:75], after(frame, 74))
    with pytest.raises(ValueError, match="already"):
        p.advance(frame.iloc[:75], after(frame, 74), initial)
    for t in [p.CAL.session_open(frame.index[75]), after(frame, 75)]:
        with pytest.raises(ValueError, match="outside"):
            p.advance(frame.iloc[:75], t)
    initial["books"]["spy-5-v1"]["decision"] = "flat"
    with pytest.raises(ValueError, match="inconsistent"):
        p.advance(frame.iloc[:76], after(frame, 75), initial, after(frame, 74))
    frame.iloc[0, 0] += 1
    with pytest.raises(ValueError, match="revised"):
        p.advance(frame.iloc[:76], after(frame, 75), initial, after(frame, 74))


def test_early_close_and_holiday():
    day, target, t = p.window(pd.Timestamp("2024-07-03T17:01Z"))
    assert (day, target) == ("2024-07-03", "2024-07-05")
    assert t == pd.Timestamp("2024-07-05T13:30Z")


def test_control_limits(frame):
    adj = frame.adj.to_numpy()
    assert kernel.constant_mix(adj, 0)["nav"] == 1000
    assert kernel.constant_mix(adj, 1)["nav"] == round(2000 * 0.999 / 1.001, 2)


def test_training_control_does_not_see_future(frame):
    frame.index = pd.bdate_range("2019-08-01", periods=len(frame))
    base = kernel.evaluate(frame)
    frame.loc["2020":, "VIX"] = 80.0
    frame.loc["2020":, "SPX"] = 60.0
    changed = kernel.evaluate(frame)
    for v in kernel.VERSIONS:
        assert base[v]["training_weight"] == changed[v]["training_weight"]
        assert base[v]["training"] == changed[v]["training"]
        assert base[v]["training_mix"] == changed[v]["training_mix"]
        assert base[v]["entries"] != changed[v]["entries"]


def test_separate_workflow_attempts(frame, monkeypatch, tmp_path):
    import json
    from datetime import datetime

    class Clock(datetime):
        instant = after(frame, 74)

        @classmethod
        def now(cls, tz=None):
            return cls.instant

    class Receipt:
        def raise_for_status(self):
            return self

        def json(self):
            return {
                "head_sha": "parent",
                "head_branch": "research/experiment-runner",
                "conclusion": "success",
                "updated_at": str(after(frame, 74) + pd.Timedelta(minutes=1)),
                "run_started_at": str(after(frame, 74) - pd.Timedelta(minutes=1)),
            }

    def metadata(*args):
        if "--format=%cI" in args:
            return str(after(frame, 74))
        if "--format=%ce" in args:
            return "41898282+github-actions[bot]@users.noreply.github.com"
        return "parent"

    for key, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_REF": "refs/heads/research/experiment-runner",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_REPOSITORY": "test/test",
        "GH_TOKEN": "dummy",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(p, "datetime", Clock)
    monkeypatch.setattr(p, "ROOT", tmp_path / "ledger")
    monkeypatch.setattr(p.history, "ROOT", tmp_path / "local")
    monkeypatch.setattr(p, "git", metadata)
    monkeypatch.setattr(p.httpx, "get", lambda *args, **kwargs: Receipt())
    monkeypatch.setattr(p, "download", lambda k: b"observation_date,value\n2024-07-12,1\n")
    monkeypatch.setattr(p.history, "fetch", lambda url: b"fixture")
    monkeypatch.setattr(p.history, "market", lambda raw, day: (frame.loc[:day], {}))
    for i in [74, 75]:
        Clock.instant = after(frame, i)
        monkeypatch.setenv("GITHUB_RUN_ID", str(i))
        p.main()
    paths = sorted((p.ROOT / "decisions").glob("*.json"))
    assert len(paths) == 2
    first, last = [json.loads(path.read_bytes()) for path in paths]
    for v in kernel.VERSIONS:
        assert first["books"][v]["fills"] == 0
        assert last["books"][v]["settled"] == "buy"
        assert last["books"][v]["fills"] == 1
