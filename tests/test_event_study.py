import numpy as np
import pandas as pd
import pytest
from inv.event_study import study, COST

def fixture():
    close = np.r_[np.full(74, 100.), np.full(66, 80.)]
    return pd.DataFrame({"date": pd.bdate_range("2020-01-01", periods=140),
                         "open": close + 2, "close": close, "vix": 35.})

def test_lagged_entry_and_non_overlap():
    f = fixture()
    result = study(f)
    event = result["horizons"]["5"]["combined"]["events"][0]
    assert event["signal_date"] == f.date.iloc[74].date().isoformat()
    assert event["entry_date"] == f.date.iloc[75].date().isoformat()
    assert event["exit_date"] == f.date.iloc[79].date().isoformat()
    assert event["net_return"] == pytest.approx(80/82*(1-COST)-1)
    events = result["horizons"]["5"]["combined"]["events"]
    assert all(a["exit_date"] < b["entry_date"] for a,b in zip(events,events[1:]))

@pytest.mark.parametrize("kind", ["missing", "duplicate", "nan", "short"])
def test_invalid_input(kind):
    f = fixture()
    if kind == "missing":
        f = f.drop(columns="vix")
    elif kind == "duplicate":
        f.loc[2,"date"] = f.loc[1,"date"]
    elif kind == "nan":
        f.loc[2,"close"] = np.nan
    else:
        f = f.iloc[:100]
    with pytest.raises(ValueError):
        study(f)

def test_repeatability():
    assert study(fixture()) == study(fixture())
