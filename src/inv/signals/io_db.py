from __future__ import annotations

import sqlite3
from datetime import date
from typing import List, Optional

import pandas as pd


def _asset_id(con: sqlite3.Connection, symbol: str) -> Optional[int]:
    row = con.execute("SELECT asset_id FROM asset WHERE symbol = ?;", (symbol.upper(),)).fetchone()
    if row is None:
        return None
    return int(row[0])


def load_daily_closes(
    con: sqlite3.Connection,
    *,
    symbol: str,
    end: date,
    lookback_trading_days: int,
) -> pd.DataFrame:
    """
    Load daily closes up to `end` (inclusive), ordered ascending by date.

    `lookback_trading_days` is a soft cap; we pull a generous calendar window to ensure enough rows.
    """
    asset_id = _asset_id(con, symbol)
    if asset_id is None:
        raise ValueError(f"Unknown asset symbol in DB: {symbol}")

    # Pull enough calendar history to populate ~250 trading rows even around holidays.
    start = date.fromordinal(max(date(1970, 1, 1).toordinal(), end.toordinal() - (lookback_trading_days + 200)))

    rows = con.execute(
        """
        SELECT date, close
        FROM price_daily
        WHERE asset_id = ?
          AND date <= ?
          AND date >= ?
          AND close IS NOT NULL
        ORDER BY date ASC;
        """,
        (asset_id, end.isoformat(), start.isoformat()),
    ).fetchall()

    if not rows:
        return pd.DataFrame(columns=["date", "close"])

    df = pd.DataFrame([{"date": str(r[0]), "close": float(r[1])} for r in rows])
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    return df


def load_macro_latest_n_points(
    con: sqlite3.Connection,
    *,
    key: str,
    end: date,
    points: int,
) -> pd.DataFrame:
    rows = con.execute(
        """
        SELECT o.date, o.value
        FROM macro_observation o
        JOIN macro_series s ON s.series_id = o.series_id
        WHERE s.key = ?
          AND o.date <= ?
        ORDER BY o.date DESC
        LIMIT ?;
        """,
        (key, end.isoformat(), int(points)),
    ).fetchall()

    if not rows:
        return pd.DataFrame(columns=["date", "value"])

    df = pd.DataFrame([{"date": str(r[0]), "value": float(r[1])} for r in rows])
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    return df
