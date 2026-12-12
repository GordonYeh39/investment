import json
from pathlib import Path

import pandas as pd
import pytest

from inv import experiment as exp


@pytest.fixture
def frame():
    dates = exp.sessions("2020-06-30")
    f = pd.DataFrame({"close": 100.0, "vix": 20.0}, index=dates)
    f.iloc[74] = [80.0, 35.0]
    f.iloc[75:] = [85.0, 20.0]
    f.iloc[80, 0] = 90.0
    return f


def test_lag_cost_and_independence(frame):
    anchor = str(frame.index[74].date())
    one = exp.simulate(frame, "combined-v1", anchor)
    two = exp.simulate(frame, "combined-v2", anchor)
    assert one["nav"] == round(1000 * 90 / 85 * 0.999 / 1.001, 2)
    assert two["nav"] == one["benchmark"] == round(1000 * 0.999 / 1.001, 2)
    assert one["fills"] == two["fills"] == 2
    assert exp.simulate(frame, "combined-v1", str(frame.index[75].date()))["nav"] == 1000
    assert exp.simulate(frame, "combined-v1", "2030-01-01")["sessions"] == 0


def test_resume_open_position_and_reject_revisions(frame):
    args = ("combined-v1", "2020-01-02")
    first = exp.evaluate(frame.iloc[:77], *args)
    assert first["paper"]["position"] == "long"
    assert exp.evaluate(frame, *args, first) == exp.evaluate(frame, *args)
    frame.iloc[0, 0] += 1
    with pytest.raises(ValueError, match="mismatch"):
        exp.evaluate(frame, *args, first)


def feed(frame):
    return {
        series: frame[[col]]
        .rename(columns={col: series})
        .to_csv(index_label="observation_date")
        .encode()
        for series, col in [("SP500", "close"), ("VIXCLS", "vix")]
    }


@pytest.mark.parametrize("bad", [0, -1, float("inf"), float("nan")])
def test_invalid(frame, bad):
    frame.iloc[2, 1] = bad
    with pytest.raises(ValueError, match="VIXCLS"):
        exp.prices(feed(frame), "2020-06-30")


def test_registry_recovery(tmp_path, monkeypatch, frame):
    root = tmp_path / "registry"
    monkeypatch.setattr(
        exp,
        "Path",
        lambda p: tmp_path / p if p == ".research/raw" else Path(p),
    )
    monkeypatch.setattr(exp, "sessions", lambda end: frame.index)
    raw = feed(frame.iloc[1:])
    monkeypatch.setattr(exp, "download", raw.__getitem__)
    with pytest.raises(ValueError, match="missing"):
        exp.run(root, "combined-v1")
    assert json.loads(next(root.glob("*.json")).read_text())["failure"][0] == "validation"
    raw.update(feed(frame))
    first = exp.run(root, "combined-v1")
    second = exp.run(root, "combined-v1")
    raw.clear()
    replay = exp.run(root, "combined-v1", first)
    original = json.loads(first.read_text())
    for path in [second, replay]:
        assert json.loads(path.read_text())["result"] == original["result"]
    (tmp_path / ".research/raw" / original["sources"]["SP500"]).write_bytes(b"bad")
    with pytest.raises(ValueError, match="corrupt"):
        exp.run(root, "combined-v1", first)


def test_initial_public_replays(capsys):
    from inv.research_summary import summary

    root = Path("registry")
    rows = {p.name: json.loads(p.read_text()) for p in root.glob("*.json")}
    verified = set()
    for row in rows.values():
        if "replay" in row and "result" in row:
            original = rows[row["replay"]]
            for key in ["version", "anchor", "engine", "result"]:
                assert original[key] == row[key]
            verified.add(row["version"])
    assert {"combined-v1", "combined-v2"} <= verified
    summary(root)
    assert "combined-v2" in capsys.readouterr().out
