from __future__ import annotations

import csv
import sqlite3
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from inv.db.repo import ensure_portfolio, upsert_asset
from inv.yamlutil import read_yaml_mapping


class PortfolioCsvIngestConfig(BaseModel):
    portfolio_name: str = Field(default="main")
    default_asset_type: str = Field(default="ETF")


def load_portfolio_csv_config(path: Path) -> PortfolioCsvIngestConfig:
    return PortfolioCsvIngestConfig.model_validate(read_yaml_mapping(path))


def import_positions_csv(
    con: sqlite3.Connection,
    *,
    cfg: PortfolioCsvIngestConfig,
    csv_path: Path,
    asof_date: str,
    source: str,
) -> dict[str, Any]:
    portfolio_id = ensure_portfolio(con, name=cfg.portfolio_name)

    text = csv_path.read_text(encoding="utf-8")
    reader = csv.DictReader(text.splitlines())
    if not reader.fieldnames:
        raise ValueError(f"CSV has no header row: {csv_path}")

    fields = {h.strip().lower(): h for h in reader.fieldnames if h is not None}

    def col(*names: str) -> Optional[str]:
        for n in names:
            if n in fields:
                return fields[n]
        return None

    c_symbol = col("symbol", "ticker")
    if not c_symbol:
        raise ValueError("CSV must include a symbol column (symbol|ticker)")

    c_qty = col("quantity", "shares", "qty")
    c_mv = col("market_value", "value", "mv")
    c_cost = col("cost_basis_total", "cost_basis", "cost")

    lines = 0
    con.execute(
        """
        INSERT INTO position_snapshot(portfolio_id, asof_date, source, notes)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(portfolio_id, asof_date) DO UPDATE SET
          source=excluded.source,
          notes=excluded.notes;
        """,
        (portfolio_id, asof_date, source, f"file:{csv_path.name}"),
    )
    row = con.execute(
        """
        SELECT snapshot_id
        FROM position_snapshot
        WHERE portfolio_id = ? AND asof_date = ?;
        """,
        (portfolio_id, asof_date),
    ).fetchone()
    assert row is not None
    snapshot_id = int(row[0])

    con.execute("DELETE FROM position_snapshot_line WHERE snapshot_id = ?;", (snapshot_id,))

    for r in reader:
        sym = str(r.get(c_symbol, "")).strip().upper()
        if not sym:
            continue

        def fnum(key: Optional[str]) -> Optional[float]:
            if not key:
                return None
            raw = str(r.get(key, "")).strip()
            if raw == "":
                return None
            return float(raw)

        qty = fnum(c_qty)
        mv = fnum(c_mv)
        cost = fnum(c_cost)

        asset_id = upsert_asset(con, symbol=sym, asset_type=cfg.default_asset_type, name=None)
        con.execute(
            """
            INSERT INTO position_snapshot_line(
              snapshot_id, asset_id, quantity, market_value, cost_basis_total, currency
            ) VALUES (?, ?, ?, ?, ?, 'USD');
            """,
            (snapshot_id, asset_id, qty, mv, cost),
        )
        lines += 1

    return {
        "portfolio.snapshot_id": snapshot_id,
        "portfolio.lines": lines,
    }
