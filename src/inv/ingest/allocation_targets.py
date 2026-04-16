from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from inv.db.repo import ensure_portfolio
from inv.yamlutil import read_yaml_mapping


class TargetRow(BaseModel):
    bucket: str
    min_pct: float
    target_pct: float
    max_pct: float


class AllocationTargetsFile(BaseModel):
    portfolio_name: str = Field(default="main")
    targets: list[TargetRow]


def load_allocation_targets(path: Path) -> AllocationTargetsFile:
    return AllocationTargetsFile.model_validate(read_yaml_mapping(path))


def upsert_allocation_targets(con: sqlite3.Connection, *, cfg: AllocationTargetsFile) -> dict[str, Any]:
    portfolio_id = ensure_portfolio(con, name=cfg.portfolio_name)
    n = 0
    for t in cfg.targets:
        con.execute(
            """
            INSERT INTO allocation_target(portfolio_id, bucket, min_pct, target_pct, max_pct)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(portfolio_id, bucket) DO UPDATE SET
              min_pct=excluded.min_pct,
              target_pct=excluded.target_pct,
              max_pct=excluded.max_pct;
            """,
            (portfolio_id, t.bucket, t.min_pct, t.target_pct, t.max_pct),
        )
        n += 1
    return {"portfolio.allocation_targets_upserted": n}
