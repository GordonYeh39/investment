import json

import numpy as np
import pandas as pd
import pytest

from inv import experiment, history


def test_adjustment_verification():
    days = pd.date_range("2024-01-02", periods=3)
    ts = [int(d.timestamp()) + 54000 for d in days]
    entry = {
        "meta": {"symbol": "SPY", "currency": "USD", "dataGranularity": "1d"},
        "timestamp": ts,
        "events": {"dividends": {"1": {"amount": 1, "date": ts[1]}}},
        "indicators": {
            "quote": [{"close": [100, 99, 100]}],
            "adjclose": [{"adjclose": [99, 99, 100]}],
        },
    }

    def read():
        return history.spy(json.dumps({"chart": {"result": [entry]}}), days)

    assert read()[1] == 1
    entry["events"]["dividends"]["1"]["amount"] = 2
    with pytest.raises(ValueError, match="adjustment"):
        read()
    entry["meta"]["dataGranularity"] = "1mo"
    with pytest.raises(ValueError, match="instrument"):
        read()


def test_cost_and_risk():
    prices = np.ones(80) * 100
    prices[76:] = 80
    flags = np.ones(80, bool)
    gross = history.portfolio(prices, flags, 80, 0)
    net = history.portfolio(prices, flags, 80, 10)
    assert gross["max_drawdown"] == -0.2
    assert net["nav"] == round(800 * 0.999 / 1.001, 2)
    assert net["fills"] == 1


def test_snapshot_integrity(tmp_path, monkeypatch):
    monkeypatch.setattr(history, "fetch", lambda url: b"public")
    monkeypatch.setattr(history, "download", lambda key: b"reference")
    monkeypatch.setattr(history, "study", lambda raw, end: {"date": end})
    path = history.run("2025-01-02", root=tmp_path)
    monkeypatch.setattr(history, "fetch", lambda url: pytest.fail("unexpected network"))
    monkeypatch.setattr(history, "download", lambda key: pytest.fail("unexpected network"))
    history.run(None, path, tmp_path)
    (tmp_path / "raw" / history.digest(b"reference")).write_bytes(b"bad")
    with pytest.raises(ValueError, match="corrupt"):
        history.run(None, path, tmp_path)
    assert any("failure" in json.loads(p.read_text()) for p in path.parent.glob("*.json"))


def test_progressive_forward_recovery():
    days = experiment.sessions("2020-07-01")
    f = pd.DataFrame({"close": 100.0, "vix": 15.0}, index=days)
    f.iloc[76] = [80.0, 34.0]
    anchor = str(days[75].date())
    for version, hold in experiment.HOLDS.items():
        checkpoint = None
        for end in [76, 77, 78, 78, 77 + hold, 78 + hold]:
            checkpoint = experiment.evaluate(f.iloc[:end], version, anchor, checkpoint)
            paper = checkpoint["paper"]
            assert paper["fills"] == int(end > 77) + int(end > 77 + hold)
            assert paper["position"] == ("long" if 77 < end <= 77 + hold else "cash")
        assert checkpoint == experiment.evaluate(f.iloc[:end], version, anchor)


def test_reference_mismatch(monkeypatch):
    days = history.xc.get_calendar("XNYS", start="2000-01-01", end="2020-06-30").sessions
    monkeypatch.setattr(history, "spy", lambda raw, index: (pd.Series(100.0, index=index), 1))
    raw = {"SPY": b""}
    for k, col, price in [("SPX", "SPX", 100), ("VIX", "CLOSE", 20)]:
        raw[k] = (
            pd.DataFrame({"DATE": days.strftime("%m/%d/%Y"), col: price})
            .to_csv(index=False)
            .encode()
        )
    for k, price in [("SP500", 101), ("VIXCLS", 20)]:
        raw[k] = pd.DataFrame({"observation_date": days, k: price}).to_csv(index=False).encode()
    with pytest.raises(ValueError, match="disagreement"):
        history.market(raw, "2020-06-30")


def test_round_trip_stats_and_no_trades():
    adj = np.ones(90) * 100.0
    flags = np.zeros(90, dtype=bool)
    idle = history.portfolio(adj, flags, 5, 10)
    assert idle["exposure"] == 0 and idle["win_rate"] is None and idle["calmar"] is None
    flags[[74, 80]] = True
    adj[80] = 110
    adj[86] = 95
    r = history.portfolio(adj, flags, 5, 0)
    assert r["win_rate"] == 0.5 and r["closed"] == 2
    assert r["profit_factor"] == round(100 / 55, 4)
    assert r["exposure"] == round(10 / 15, 6)


def test_public_evidence_and_fresh_mismatch(monkeypatch, tmp_path):
    from pathlib import Path

    from inv import history_verify

    ref = Path("evidence/spy-2026-12-10.json")
    data = json.loads(ref.read_text())
    costs = data["result"]["per_side_bps"]
    for version in [*experiment.HOLDS, "benchmark"]:
        assert (
            costs["0"][version]["nav"] > costs["10"][version]["nav"] > costs["25"][version]["nav"]
        )
    altered = tmp_path / "altered.json"
    altered.write_text('{"result":{}}')
    monkeypatch.setattr(history_verify, "run", lambda end: altered)
    with pytest.raises(ValueError, match="differs"):
        history_verify.verify(ref, fresh=True)
