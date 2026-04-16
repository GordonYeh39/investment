from __future__ import annotations

import json
import logging
import os
import sqlite3
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlencode

from pydantic import BaseModel, Field

from inv.util.http import HttpError, fetch_text, log_http_error
from inv.yamlutil import read_yaml_mapping

logger = logging.getLogger(__name__)


class FredSeries(BaseModel):
    key: str
    fred_id: str
    name: str
    frequency: str
    units: Optional[str] = None


class MacroFredConfig(BaseModel):
    source: str = Field(default="fred")
    series: list[FredSeries]


def load_macro_fred_config(path: Path) -> MacroFredConfig:
    return MacroFredConfig.model_validate(read_yaml_mapping(path))


def ingest_macro_fred(con: sqlite3.Connection, *, cfg: MacroFredConfig) -> dict[str, Any]:
    api_key = os.environ.get("FRED_API_KEY", "").strip()
    if not api_key:
        logger.warning(
            "Skipping FRED macro ingest: FRED_API_KEY is not set",
            extra={"structured": {"job": "macro_fred"}},
        )
        return {"macro.skipped": True, "macro.reason": "missing_fred_api_key"}

    touched = 0
    errors = 0

    for s in cfg.series:
        con.execute(
            """
            INSERT INTO macro_series(key, name, frequency, units, source)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
              name=excluded.name,
              frequency=excluded.frequency,
              units=excluded.units,
              source=excluded.source;
            """,
            (s.key, s.name, s.frequency, s.units, cfg.source),
        )
        row = con.execute("SELECT series_id FROM macro_series WHERE key = ?;", (s.key,)).fetchone()
        assert row is not None
        series_id = int(row[0])

        params = {
            "series_id": s.fred_id,
            "api_key": api_key,
            "file_type": "json",
            "observation_start": "2000-01-01",
        }
        url = f"https://api.stlouisfed.org/fred/series/observations?{urlencode(params)}"

        try:
            payload = fetch_text(url)
        except (HttpError, OSError) as exc:
            errors += 1
            log_http_error(url, exc)
            continue

        try:
            data = json.loads(payload)
        except json.JSONDecodeError as exc:
            errors += 1
            logger.warning("FRED JSON decode failed", extra={"structured": {"url": url, "error": str(exc)}})
            continue

        observations = data.get("observations", [])
        if not isinstance(observations, list):
            errors += 1
            continue

        for obs in observations:
            if not isinstance(obs, dict):
                continue
            d = str(obs.get("date", "")).strip()
            vraw = obs.get("value")
            if not d or vraw in (None, ".", ""):
                continue
            try:
                v = float(vraw)
            except ValueError:
                continue

            con.execute(
                """
                INSERT INTO macro_observation(series_id, date, value)
                VALUES (?, ?, ?)
                ON CONFLICT(series_id, date) DO UPDATE SET
                  value=excluded.value,
                  source_fetched_at=datetime('now');
                """,
                (series_id, d, v),
            )
            touched += 1

    return {
        "macro.observations_upserted": touched,
        "macro.errors": errors,
        "macro.source": cfg.source,
    }
