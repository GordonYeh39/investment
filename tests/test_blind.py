import json
from datetime import timedelta

import pandas as pd
import pytest

from inv import blind
from inv.daily.models import OrderIntent
from inv.experiment import digest

PAIR = ("FIRST", "SECOND")
T = blind.CAL.session_close("2024-12-31") + timedelta(hours=1)


def inputs():
    days = blind.lookback(T)
    assert days[0].date().isoformat() == "2024-01-02"
    assert days[-1].date().isoformat() == "2024-11-29"
    return pd.DataFrame(
        [
            {
                "asset": s,
                "session": d,
                "released": blind.CAL.session_close(d),
                "received": blind.CAL.session_close(d) + timedelta(minutes=1),
                "growth": g if d == days[0] else 1.0,
            }
            for s, g in zip(PAIR, [1.1, 0.95])
            for d in days
        ]
    )


def test_revisions_future_and_identifiers():
    x = inputs()
    before = blind.features(x, PAIR, T)
    assert before == (10, -5)
    newer = x.iloc[[0]].assign(received=T + timedelta(seconds=1), growth=999.0)
    later = x.iloc[[1]].assign(session=pd.Timestamp("2025-01-02"), growth=0.001)
    changed = pd.concat([x, newer, later]).assign(label="secret future return")
    assert blind.prompt(*before) == blind.prompt(*blind.features(changed, PAIR, T))
    assert blind.features(x, PAIR[::-1], T) == before[::-1]
    assert not any(s in blind.prompt(*before) for s in (*PAIR, "2024", "secret"))
    with pytest.raises(ValueError, match="incomplete"):
        blind.features(pd.concat([x.iloc[1:], newer]), PAIR, T)
    with pytest.raises(ValueError):
        blind.prompt("ticker", 10)


def test_prior_receipt_binds_model_decision_and_size():
    rows = inputs()
    frozen = T + timedelta(minutes=1)
    target = blind.CAL.session_close("2025-01-02")
    messages = (blind.prompt(10, -5), blind.prompt(-5, 10))
    choice = blind.FrozenChoice(
        scope="shadow",
        version="mock",
        cutoff=T,
        frozen=frozen,
        pair=PAIR,
        source_digest=blind.snapshot(rows, PAIR, T)[1],
        prompt_digest=digest(json.dumps(messages).encode()),
        model_digest="mock",
        answers=("A", "B"),
    )
    intent = OrderIntent(
        version="mock",
        frozen=frozen,
        target=target,
        asset="FIRST",
        action="BUY",
        size_usd=100,
        entry="test",
        exit="next month",
        risk="test",
        alternative="cash",
        evidence="fixture",
    )

    class Store:
        at = frozen + timedelta(minutes=1)

        def accepted(self, key):
            if key != digest((choice.digest() + intent.digest()).encode()):
                raise ValueError("unregistered")
            return self.at

    store = Store()

    def check(c=choice, i=intent, now=target):
        return blind.verify_shadow(c, rows, i, store, now)

    assert check() == "FIRST"
    changed = rows.copy()
    changed.loc[0, "growth"] += 0.00001
    assert blind.features(changed, PAIR, T) == blind.features(rows, PAIR, T)
    with pytest.raises(ValueError, match="mismatch"):
        blind.verify_shadow(choice, changed, intent, store, target)
    for bad in [
        {"scope": "historical"},
        {"answers": ("B", "B")},
        {"answers": ("B", "A")},
        {"answers": ("A", "comment")},
        {"model_digest": "changed"},
    ]:
        with pytest.raises(ValueError):
            check(choice.model_copy(update=bad))
    for bad in [{"asset": "SECOND"}, {"size_usd": 101}]:
        with pytest.raises(ValueError):
            check(i=intent.model_copy(update=bad))
    for early_or_late in [T, target - timedelta(seconds=1), target + timedelta(days=1)]:
        with pytest.raises(ValueError):
            check(now=early_or_late)
    store.at = blind.CAL.session_open("2025-01-02")
    with pytest.raises(ValueError):
        check()
