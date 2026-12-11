import json

import pandas as pd
import pytest

from inv.index_review import compare, nasdaq


@pytest.mark.parametrize("error", ["wrong", "short", "duplicate", "nan", "zero", "null"])
def test_bad_reference(error):
    rows = [
        {"date": "05/03/2004", "close": "1,234.56"},
        {"date": "05/04/2004", "close": "1,235.00"},
    ]
    data = {"symbol": "COMP", "totalRecords": 2, "tradesTable": {"rows": rows}}

    def parse():
        return nasdaq(json.dumps({"data": data}).encode())

    assert parse().iloc[0] == 1234.56
    if error == "wrong":
        data["symbol"] = "NDX"
    elif error == "short":
        data["totalRecords"] = 3
    elif error == "duplicate":
        rows[1]["date"] = rows[0]["date"]
    elif error == "null":
        data = None
    else:
        rows[1]["close"] = "0" if error == "zero" else "inf"
    with pytest.raises(ValueError):
        parse()


def test_quarantine_and_uncovered_dates():
    days = pd.date_range("2020-01-27", periods=5)
    primary = pd.Series([100, 100, 100, 100, 100], index=days)
    yahoo = pd.Series([102, 102, 102, 102, 100], index=days)
    ref = pd.Series([99, 100, 102, 97], index=days[:4] - pd.Timedelta(days=1))
    result = compare(primary, yahoo, ref)
    assert result["status"] == "quarantined"
    assert result["disputed"] == 4
    assert all(
        result[k] == 1
        for k in ["reference_extra", "uncovered", "neither", "primary_only", "yahoo_only"]
    )
    assert result["month_end_disputed"] == 0
    assert result["near_adjacent_yahoo"] == 1
