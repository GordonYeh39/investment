from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from inv.db.repo import ensure_portfolio, upsert_asset
from inv.yamlutil import read_yaml_mapping


class AssetBucketRow(BaseModel):
    symbol: str
    asset_type: str = Field(default="ETF")
    bucket: str


class AssetBucketMapFile(BaseModel):
    portfolio_name: str = Field(default="main")
    rows: list[AssetBucketRow]


def load_asset_bucket_map(path: Path) -> AssetBucketMapFile:
    return AssetBucketMapFile.model_validate(read_yaml_mapping(path))


def seed_assets_and_buckets(con: sqlite3.Connection, *, cfg: AssetBucketMapFile) -> dict[str, Any]:
    portfolio_id = ensure_portfolio(con, name=cfg.portfolio_name)
    touched = 0

    for row in cfg.rows:
        asset_id = upsert_asset(con, symbol=row.symbol, asset_type=row.asset_type, name=None)
        con.execute(
            """
            INSERT INTO asset_bucket_map(portfolio_id, asset_id, bucket)
            VALUES (?, ?, ?)
            ON CONFLICT(portfolio_id, asset_id) DO UPDATE SET
              bucket=excluded.bucket;
            """,
            (portfolio_id, asset_id, row.bucket),
        )
        touched += 1

    return {"seed.asset_bucket_rows": touched}
