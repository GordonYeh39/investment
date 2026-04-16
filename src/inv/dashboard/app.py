from __future__ import annotations

import json
import os
import sqlite3
from datetime import date
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from inv.config import load_configs
from inv.dashboard.schemas import OverviewResponse
from inv.db.connect import connect
from inv.paths import resolve_project_root
from inv.dashboard.services.snapshot_service import get_latest_snapshot, get_snapshot_for_asof, upsert_snapshot_and_refresh
from inv.dashboard.services.overview_service import get_overview
from inv.dashboard.services.retirement_overview_service import get_retirement_overview
from inv.util.timeutil import today_in_tz


class ManualBalanceIn(BaseModel):
    institution: str
    account_name: str
    account_type: str = Field(default="other")
    asof: str
    amount: float


class IbkrSnapshotIn(BaseModel):
    account_alias: str = Field(default="MAIN")
    asof: str
    total_equity: float
    cash: float = 0.0


class ManualSnapshotIn(BaseModel):
    asof_date: str
    ibkr_total: float = Field(
        default=0.0,
        deprecated="IBKR equity must come from ibkr_snapshot_daily via ingest or POST /api/ibkr/snapshot; this field is ignored.",
    )
    robinhood_total: float = 0.0
    managed_total: float = 0.0
    boa_cash: float = 0.0
    chase_cash: float = 0.0
    monthly_contribution_actual: float = 0.0
    notes: Optional[str] = None


def create_app() -> FastAPI:
    root = resolve_project_root()
    cfg = load_configs(root=root)
    db_path = (root / cfg.app.paths.db_path).resolve()

    app = FastAPI(title="Investment Dashboard", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.environ.get("DASHBOARD_CORS_ORIGINS", "http://localhost:5173").split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def db() -> sqlite3.Connection:
        return connect(db_path)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/snapshot/latest")
    def latest_snapshot() -> dict[str, Any]:
        return get_latest_snapshot(db_path=db_path)

    @app.get("/api/snapshot")
    def snapshot(asof: Optional[str] = None) -> dict[str, Any]:
        asof_d = date.fromisoformat(asof) if asof else today_in_tz(cfg.app.timezone)
        return get_snapshot_for_asof(db_path=db_path, asof_date=asof_d.isoformat())

    @app.post("/api/snapshot")
    def upsert_snapshot(body: ManualSnapshotIn) -> dict[str, Any]:
        return upsert_snapshot_and_refresh(
            root=root,
            db_path=db_path,
            asof_date=body.asof_date,
            robinhood_total=body.robinhood_total,
            managed_total=body.managed_total,
            boa_cash=body.boa_cash,
            chase_cash=body.chase_cash,
            monthly_contribution_actual=body.monthly_contribution_actual,
            notes=body.notes,
        )

    @app.get("/api/overview", response_model=OverviewResponse)
    def overview(asof: Optional[str] = None) -> OverviewResponse:
        asof_d = date.fromisoformat(asof) if asof else today_in_tz(cfg.app.timezone)
        return get_overview(root=root, db_path=db_path, asof=asof_d)  # type: ignore[return-value]

    @app.get("/api/retirement/overview")
    def retirement_overview(asof: Optional[str] = None, plan_name: str = "Primary") -> dict[str, Any]:
        asof_d = date.fromisoformat(asof) if asof else today_in_tz(cfg.app.timezone)
        return get_retirement_overview(db_path=db_path, asof=asof_d, plan_name=plan_name, root=root)

    @app.post("/api/manual-balances")
    def manual_balance(body: ManualBalanceIn) -> dict[str, Any]:
        con = db()
        try:
            row = con.execute(
                """
                SELECT account_id
                FROM manual_account
                WHERE institution = ? AND name = ?
                LIMIT 1;
                """,
                (body.institution, body.account_name),
            ).fetchone()
            if row is None:
                con.execute(
                    """
                    INSERT INTO manual_account(institution, name, type, currency)
                    VALUES (?, ?, ?, 'USD');
                    """,
                    (body.institution, body.account_name, body.account_type),
                )
                row = con.execute("SELECT last_insert_rowid() AS id;").fetchone()
                assert row is not None
                account_id = int(row[0])
            else:
                account_id = int(row["account_id"])

            con.execute(
                """
                INSERT INTO manual_balance(account_id, asof_date, amount, source, notes)
                VALUES (?, ?, ?, 'api', NULL)
                ON CONFLICT(account_id, asof_date) DO UPDATE SET
                  amount=excluded.amount,
                  source=excluded.source;
                """,
                (account_id, body.asof, float(body.amount)),
            )
            con.commit()
            return {"status": "ok", "account_id": account_id}
        finally:
            con.close()

    @app.post("/api/ibkr/snapshot")
    def ibkr_snapshot(body: IbkrSnapshotIn) -> dict[str, Any]:
        con = db()
        try:
            con.execute(
                """
                INSERT INTO ibkr_account(account_alias, base_currency)
                VALUES (?, 'USD')
                ON CONFLICT(account_alias) DO NOTHING;
                """,
                (body.account_alias,),
            )
            row = con.execute(
                "SELECT ibkr_account_id FROM ibkr_account WHERE account_alias = ?;",
                (body.account_alias,),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=500, detail="Failed to upsert ibkr account")
            ibkr_id = int(row["ibkr_account_id"])
            raw = {"seed": False, "total_equity": body.total_equity, "cash": body.cash}
            con.execute(
                """
                INSERT INTO ibkr_snapshot_daily(ibkr_account_id, asof_date, total_equity, cash, raw_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(ibkr_account_id, asof_date) DO UPDATE SET
                  total_equity=excluded.total_equity,
                  cash=excluded.cash,
                  raw_json=excluded.raw_json;
                """,
                (ibkr_id, body.asof, float(body.total_equity), float(body.cash), json.dumps(raw)),
            )
            con.commit()
            return {"status": "ok", "ibkr_account_id": ibkr_id}
        finally:
            con.close()

    return app
