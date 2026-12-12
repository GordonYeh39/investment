import pandas as pd
import pytest
from inv.event_data import align

def inputs():
    dates = ["2024-07-03", "2024-07-05", "2024-07-08"]
    return (pd.DataFrame({"Date": dates, "Open": [100,101,102], "Close": [101,102,103]}),
            pd.DataFrame({"DATE": dates, "CLOSE": [12,13,14]}))

def test_holiday_and_alignment():
    s,v = inputs()
    assert len(align(s,v,"2024-07-03","2024-07-08")) == 3

@pytest.mark.parametrize("defect", ["missing","duplicate","extra","nan"])
def test_reject_bad_sessions(defect):
    s,v = inputs()
    if defect == "missing":
        v = v.iloc[1:]
    elif defect == "duplicate":
        v = pd.concat([v,v.iloc[:1]])
    elif defect == "extra":
        v = pd.concat([v,pd.DataFrame({"DATE":["2024-07-04"],"CLOSE":[15]})])
    else:
        v.loc[0,"CLOSE"] = float("nan")
    with pytest.raises(ValueError):
        align(s,v,"2024-07-03","2024-07-08")


def test_non_session_boundaries():
    spy, vix = inputs()
    assert len(align(spy.iloc[:2], vix.iloc[:2], "2024-07-03", "2024-07-07")) == 2
