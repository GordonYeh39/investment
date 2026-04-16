from __future__ import annotations

import csv
import io
import logging
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from inv.db.repo import upsert_asset
from inv.util.http import HttpError, fetch_text, log_http_error
from inv.yamlutil import read_yaml_mapping

logger = logging.getLogger(__name__)


class MarketSymbol(BaseModel):
    symbol: str
    stooq_symbol: Optional[str] = None


class MarketStooqConfig(BaseModel):
    source: str = Field(default="stooq")
    symbols: list[MarketSymbol]


def load_market_stooq_config(path: Path) -> MarketStooqConfig:
    return MarketStooqConfig.model_validate(read_yaml_mapping(path))


def _stooq_url(stooq_symbol: str) -> str:
    s = stooq_symbol.lower()
    return f"https://stooq.com/q/d/l/?s={s}&i=d"


def ingest_market_stooq(
    con: sqlite3.Connection,
    *,
    cfg: MarketStooqConfig,
    asof: Optional[date] = None,
) -> dict[str, Any]:
    inserted = 0
    errors = 0

    for sym in cfg.symbols:
        stooq = sym.stooq_symbol
        if not stooq:
            # Common convention for US tickers on Stooq: SPY -> spy.us
            stooq = f"{sym.symbol.lower()}.us"

        asset_id = upsert_asset(con, symbol=sym.symbol, asset_type="ETF", name=None)

        url = _stooq_url(stooq)
        try:
            csv_text = fetch_text(url)
        except (HttpError, OSError) as exc:
            errors += 1
            log_http_error(url, exc)
            continue

        reader = csv.DictReader(io.StringIO(csv_text))
        if not reader.fieldnames or "Date" not in reader.fieldnames or "Close" not in reader.fieldnames:
            logger.warning(
                "Unexpected Stooq CSV shape",
                extra={"structured": {"url": url, "fields": reader.fieldnames}},
            )
            errors += 1
            continue

        rows = list(reader)
        if asof is not None:
            rows = [r for r in rows if str(r.get("Date", "")).strip() == asof.isoformat()]

        for r in rows:
            d = str(r.get("Date", "")).strip()
            if not d:
                continue

            def f(x: Optional[str]) -> Optional[float]:
                if x is None or str(x).strip() == "":
                    return None
                return float(x)

            close = f(r.get("Close"))
            if close is None:
                continue

            open_ = f(r.get("Open"))
            high = f(r.get("High"))
            low = f(r.get("Low"))
            vol = f(r.get("Volume"))

            con.execute(
                """
                INSERT INTO price_daily(
                  asset_id, date, open, high, low, close, adj_close, volume, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(asset_id, date, source) DO UPDATE SET
                  open=excluded.open,
                  high=excluded.high,
                  low=excluded.low,
                  close=excluded.close,
                  adj_close=excluded.adj_close,
                  volume=excluded.volume,
                  fetched_at=datetime('now');
                """,
                (asset_id, d, open_, high, low, close, close, vol, cfg.source),
            )
            inserted += 1

    return {
        "market.rows_touched": inserted,
        "market.errors": errors,
        "market.source": cfg.source,
    }
