from __future__ import annotations

import json
import os
import sqlite3
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from inv.config import load_configs
from inv.dashboard.schemas import (
    CashflowSummary,
    GoalCard,
    ImportantEvent,
    OverviewResponse,
    PortfolioSummary,
    SignalSummary,
)
from inv.dashboard.settings import load_dashboard_settings
from inv.dashboard.totals import consolidated_total_assets
from inv.db.connect import connect
from inv.paths import resolve_project_root
from inv.dashboard.refresh import refresh_dashboard
from inv.retirement.refresh import refresh_retirement
from inv.retirement.calc import (
    coast_fire_age_years,
    future_value,
    months_between,
    solve_required_annual_return,
    solve_required_months_to_target,
)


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
    ibkr_total: float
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
        con = db()
        try:
            row = con.execute(
                """
                SELECT asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash,
                       monthly_contribution_actual, updated_at
                FROM manual_snapshot_daily
                ORDER BY asof_date DESC
                LIMIT 1;
                """
            ).fetchone()
            if row is None:
                return {"exists": False}
            return {"exists": True, **dict(row)}
        finally:
            con.close()

    @app.post("/api/snapshot")
    def upsert_snapshot(body: ManualSnapshotIn) -> dict[str, Any]:
        con = db()
        try:
            con.execute(
                """
                INSERT INTO manual_snapshot_daily(
                  asof_date, ibkr_total, robinhood_total, managed_total, boa_cash, chase_cash,
                  monthly_contribution_actual, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(asof_date) DO UPDATE SET
                  ibkr_total=excluded.ibkr_total,
                  robinhood_total=excluded.robinhood_total,
                  managed_total=excluded.managed_total,
                  boa_cash=excluded.boa_cash,
                  chase_cash=excluded.chase_cash,
                  monthly_contribution_actual=excluded.monthly_contribution_actual,
                  notes=excluded.notes;
                """,
                (
                    body.asof_date,
                    float(body.ibkr_total),
                    float(body.robinhood_total),
                    float(body.managed_total),
                    float(body.boa_cash),
                    float(body.chase_cash),
                    float(body.monthly_contribution_actual),
                    body.notes,
                ),
            )
            con.commit()
        finally:
            con.close()

        # One-shot: materialize everything for this asof (fast + deterministic)
        asof_d = date.fromisoformat(body.asof_date)
        dash_stats = refresh_dashboard(root=root, db_path=db_path, asof=asof_d)
        ret_stats = refresh_retirement(root=root, db_path=db_path, asof=asof_d)
        return {"status": "ok", "asof_date": body.asof_date, "dashboard": dash_stats, "retirement": ret_stats}

    @app.get("/api/overview", response_model=OverviewResponse)
    def overview(asof: Optional[str] = None) -> OverviewResponse:
        asof_d = date.fromisoformat(asof) if asof else date.today()
        con = db()
        try:
            totals = consolidated_total_assets(con, asof=asof_d)
            snap = con.execute(
                """
                SELECT asof_date, updated_at
                FROM manual_snapshot_daily
                ORDER BY asof_date DESC
                LIMIT 1;
                """
            ).fetchone()

            goals_rows = con.execute(
                """
                SELECT g.goal_id, g.name, g.target_amount, e.expected_amount, e.actual_total_assets, e.progress_pct, e.status, e.gap_amount, e.required_monthly_contribution
                FROM goal_eval_daily e
                JOIN financial_goal g ON g.goal_id = e.goal_id
                WHERE e.asof_date = ?
                ORDER BY g.goal_id ASC;
                """,
                (asof_d.isoformat(),),
            ).fetchall()

            goal_cards: List[GoalCard] = []
            for r in goals_rows:
                goal_cards.append(
                    GoalCard(
                        goal_id=int(r["goal_id"]),
                        name=str(r["name"]),
                        horizon_label=str(r["name"]),
                        target_amount=float(r["target_amount"]),
                        expected_amount=float(r["expected_amount"]),
                        actual_total_assets=float(r["actual_total_assets"]),
                        progress_pct=float(r["progress_pct"]),
                        status=str(r["status"]),
                        gap_amount=float(r["gap_amount"]),
                        required_monthly_contribution=float(r["required_monthly_contribution"])
                        if r["required_monthly_contribution"] is not None
                        else None,
                    )
                )

            window = 30
            start = (asof_d - timedelta(days=window)).isoformat()
            cf_rows = con.execute(
                """
                SELECT
                  SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END) AS inflows,
                  SUM(CASE WHEN amount < 0 THEN amount ELSE 0 END) AS outflows
                FROM cashflow_entry
                WHERE entry_date > ? AND entry_date <= ?;
                """,
                (start, asof_d.isoformat()),
            ).fetchone()
            if cf_rows is None:
                inflows = 0.0
                outflows = 0.0
            else:
                inflows = float(cf_rows["inflows"] or 0.0)
                outflows = float(cf_rows["outflows"] or 0.0)

            ev_rows = con.execute(
                """
                SELECT asof_date, kind, severity, title, details_json
                FROM important_event
                WHERE asof_date = ?
                ORDER BY CASE severity WHEN 'major' THEN 0 WHEN 'notice' THEN 1 ELSE 2 END ASC, event_id ASC
                LIMIT 25;
                """,
                (asof_d.isoformat(),),
            ).fetchall()
            events: List[ImportantEvent] = []
            for er in ev_rows:
                try:
                    details = json.loads(str(er["details_json"]))
                except Exception:
                    details = {"raw": str(er["details_json"])}
                events.append(
                    ImportantEvent(
                        asof_date=str(er["asof_date"]),
                        kind=str(er["kind"]),
                        severity=str(er["severity"]),
                        title=str(er["title"]),
                        details=details,
                    )
                )

            portfolio = PortfolioSummary(
                asof_date=asof_d.isoformat(),
                total_assets=float(totals["total"]),
                ibkr_total=float(totals["ibkr_total"]),
                manual_total=float(totals["manual_total"]),
                ibkr_breakdown=dict(totals["ibkr_breakdown"]),
                manual_breakdown=dict(totals["manual_breakdown"]),
            )

            ui_defaults = load_dashboard_settings(root).get("ui_copy", {})
            default_title = str(ui_defaults.get("default_signal_title", "No strong signal"))
            default_sub = str(ui_defaults.get("default_signal_subtitle", "Continue periodic ETF investing"))

            sig_row = con.execute(
                """
                SELECT sd.asof_date, sd.state, sd.score, sd.triggered_json
                FROM signal_daily sd
                JOIN signal_run sr ON sr.signal_run_id = sd.signal_run_id
                WHERE sd.asof_date = ? AND sr.status = 'success'
                ORDER BY sr.finished_at DESC
                LIMIT 1;
                """,
                (asof_d.isoformat(),),
            ).fetchone()

            if sig_row is None:
                signal = SignalSummary(
                    asof_date=asof_d.isoformat(),
                    ui_title=default_title,
                    ui_subtitle=default_sub,
                    engine_state="Unknown",
                    score=0,
                    triggered={},
                )
            else:
                engine_state = str(sig_row["state"])
                score = int(sig_row["score"])
                try:
                    triggered = json.loads(str(sig_row["triggered_json"]))
                except Exception:
                    triggered = {}

                ui_title, ui_sub = _map_signal_ui(engine_state=engine_state, score=score, defaults=(default_title, default_sub))
                signal = SignalSummary(
                    asof_date=str(sig_row["asof_date"]),
                    ui_title=ui_title,
                    ui_subtitle=ui_sub,
                    engine_state=engine_state,
                    score=score,
                    triggered={k: bool(v) for k, v in triggered.items()},
                )

            return OverviewResponse(
                asof_date=asof_d.isoformat(),
                goals=goal_cards,
                cashflow=CashflowSummary(window_days=window, inflows=inflows, outflows=outflows, net=inflows + outflows),
                important=events,
                portfolio=portfolio,
                signal=signal,
            )
        finally:
            con.close()

    @app.get("/api/retirement/overview")
    def retirement_overview(asof: Optional[str] = None, plan_name: str = "Primary") -> dict[str, Any]:
        asof_d = date.fromisoformat(asof) if asof else date.today()
        con = db()
        try:
            row = con.execute(
                """
                SELECT p.name, e.asof_date, e.current_assets, e.target_net_worth, e.expected_assets_today,
                       e.track_ratio, e.progress_pct, e.delta_assets, e.status,
                       e.required_monthly_contribution, e.horizons_json, e.inputs_json
                FROM retirement_eval_daily e
                JOIN retirement_plan p ON p.plan_id = e.plan_id
                WHERE p.name = ? AND e.asof_date = ?;
                """,
                (plan_name, asof_d.isoformat()),
            ).fetchone()
            if row is None:
                raise HTTPException(
                    status_code=404,
                    detail="No retirement_eval_daily found. Run: inv retirement seed-example && inv retirement refresh",
                )

            horizons = json.loads(str(row["horizons_json"]))
            inputs = json.loads(str(row["inputs_json"]))

            age = float(inputs.get("plan", {}).get("age_years", 0.0))
            plan_start_date = date.fromisoformat(str(inputs.get("plan", {}).get("plan_start_date")))
            plan_start_assets = float(inputs.get("plan", {}).get("plan_start_assets", 0.0))
            assumed_annual_return = float(inputs.get("plan", {}).get("assumed_annual_return", 0.0))
            target_retirement_age = float(inputs.get("plan", {}).get("target_retirement_age", 0.0))
            status = str(row["status"])
            explanation = _retirement_status_explanation(status=status, age=age)

            current_assets = float(row["current_assets"])
            target_net_worth = float(row["target_net_worth"])
            required_monthly = float(row["required_monthly_contribution"])
            current_monthly = float(inputs.get("plan", {}).get("monthly_contribution_effective", 0.0))

            years_to_retirement = max(0.0, target_retirement_age - age)
            months_to_retirement = int(round(years_to_retirement * 12.0))

            # Action layer: (A) contribution delta, (B) retirement age adjustment.
            required_increase = max(0.0, required_monthly - current_monthly)
            months_needed = solve_required_months_to_target(
                current_assets=current_assets,
                monthly_contribution=current_monthly,
                annual_return=assumed_annual_return,
                target_value=target_net_worth,
                max_months=2000,
            )
            if months_needed is None:
                age_adjust = None
            else:
                new_age = age + (months_needed / 12.0)
                age_adjust = {
                    "months_needed": int(months_needed),
                    "years_needed": float(months_needed / 12.0),
                    "new_retirement_age": float(new_age),
                    "delta_years": float(max(0.0, (months_needed - months_to_retirement) / 12.0)),
                }
            if required_increase <= 0.0:
                primary = "keep"
            else:
                primary = "increase_contribution"

            action_layer = {
                "primary": primary,
                "increase_contribution": {
                    "current_monthly": current_monthly,
                    "required_monthly": required_monthly,
                    "required_increase": required_increase,
                },
                "adjust_retirement_age": age_adjust,
            }

            # Horizons: add pct gap vs expected-from-plan and a simple trend read.
            months_since_start = months_between(plan_start_date, asof_d)
            horizon_keys = ["1y", "5y", "10y", "20y", "retirement"]
            gaps: list[float] = []
            for hk in horizon_keys:
                h = horizons.get(hk)
                if not isinstance(h, dict):
                    continue
                m = int(float(h.get("months", 0)))
                expected_from_plan = future_value(
                    current_assets=plan_start_assets,
                    monthly_contribution=current_monthly,
                    annual_return=assumed_annual_return,
                    months=months_since_start + m,
                )
                projected = float(h.get("projected_value", 0.0))
                gap_pct = (projected / expected_from_plan - 1.0) if expected_from_plan > 0 else 0.0
                h["expected_value"] = float(expected_from_plan)
                h["gap_pct"] = float(gap_pct)
                gaps.append(float(gap_pct))

            # Trend: do gaps get worse (more negative) at longer horizons?
            direction = "mixed"
            if len(gaps) >= 3:
                deltas = [gaps[i + 1] - gaps[i] for i in range(len(gaps) - 1)]
                neg = sum(1 for d in deltas if d < -1e-6)
                pos = sum(1 for d in deltas if d > 1e-6)
                if neg >= len(deltas) - 1:
                    direction = "worsening"
                elif pos >= len(deltas) - 1:
                    direction = "improving"
            horizons_trend = {"direction": direction, "gaps": {k: float(horizons[k]["gap_pct"]) for k in horizon_keys if k in horizons}}

            # Growth velocity:
            # - Current: CAGR of assets since plan start (simple and transparent).
            # - Required: annual return required to hit target given current contribution and time.
            months_since_start = max(0, months_since_start)
            if plan_start_assets > 0 and months_since_start > 0:
                current_cagr = (current_assets / plan_start_assets) ** (12.0 / months_since_start) - 1.0
            else:
                current_cagr = None
            req_return = solve_required_annual_return(
                current_assets=current_assets,
                monthly_contribution=current_monthly,
                months_to_target=months_to_retirement,
                target_value=target_net_worth,
                lo=-0.25,
                hi=0.50,
                iters=80,
            )
            growth_velocity = {
                "current_cagr": float(current_cagr) if current_cagr is not None else None,
                "required_annual_return": float(req_return) if req_return is not None else None,
                "assumed_annual_return": assumed_annual_return,
            }

            # 1M behavior: YTD and consistency.
            year = asof_d.year
            expected_monthly_behavior = float(horizons.get("1m", {}).get("expected", current_monthly))
            months_total = asof_d.month
            ytd_total = 0.0
            on_target = 0
            for mo in range(1, months_total + 1):
                prefix = f"{year:04d}-{mo:02d}"
                s = con.execute(
                    """
                    SELECT monthly_contribution_actual
                    FROM manual_snapshot_daily
                    WHERE asof_date LIKE ? || '%'
                    ORDER BY asof_date DESC
                    LIMIT 1;
                    """,
                    (prefix,),
                ).fetchone()
                actual = float(s["monthly_contribution_actual"] or 0.0) if s is not None else 0.0
                ytd_total += actual
                if expected_monthly_behavior > 0 and actual >= expected_monthly_behavior * 0.9:
                    on_target += 1
            consistency = (on_target / months_total) if months_total > 0 else 1.0
            horizons["1m"]["ytd_contribution"] = float(ytd_total)
            horizons["1m"]["consistency"] = {"months_on_target": int(on_target), "months_total": int(months_total), "score": float(consistency)}

            # Scenario analysis (pure compounding math).
            scenario_rows: list[dict[str, Any]] = []
            for r in (0.05, 0.07, 0.09):
                pv = future_value(
                    current_assets=current_assets,
                    monthly_contribution=current_monthly,
                    annual_return=r,
                    months=months_to_retirement,
                )
                scenario_rows.append(
                    {
                        "annual_return": float(r),
                        "projected_value": float(pv),
                        "pct_of_target": float(pv / target_net_worth) if target_net_worth > 0 else 0.0,
                    }
                )

            # Optional coast FIRE age (assumed return, no contributions).
            coast_age = coast_fire_age_years(
                age_years_now=age,
                current_assets=current_assets,
                annual_return=assumed_annual_return,
                target_value=target_net_worth,
            )

            # Cashflow summary for behavior horizon
            window = 30
            start = (asof_d - timedelta(days=window)).isoformat()
            cf_row = con.execute(
                """
                SELECT
                  SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END) AS inflows,
                  SUM(CASE WHEN amount < 0 THEN amount ELSE 0 END) AS outflows
                FROM cashflow_entry
                WHERE entry_date > ? AND entry_date <= ?;
                """,
                (start, asof_d.isoformat()),
            ).fetchone()
            inflows = float(cf_row["inflows"] or 0.0) if cf_row is not None else 0.0
            outflows = float(cf_row["outflows"] or 0.0) if cf_row is not None else 0.0

            return {
                "asof_date": str(row["asof_date"]),
                "current_assets": current_assets,
                "target_net_worth": target_net_worth,
                "progress_pct": float(row["progress_pct"]),
                "status": status,
                "status_explanation": explanation,
                "required_monthly_contribution": required_monthly,
                "monthly_contribution": current_monthly,
                "horizons": horizons,
                "horizons_trend": horizons_trend,
                "action_layer": action_layer,
                "growth_velocity": growth_velocity,
                "scenario_analysis": {"months_to_retirement": months_to_retirement, "rows": scenario_rows},
                "coast_fire_age": float(coast_age) if coast_age is not None else None,
                "cashflow_summary": {"window_days": window, "inflows": inflows, "outflows": outflows, "net": inflows + outflows},
            }
        finally:
            con.close()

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


def _map_signal_ui(*, engine_state: str, score: int, defaults: Tuple[str, str]) -> Tuple[str, str]:
    default_title, default_sub = defaults
    s = engine_state
    if score == 0 and s in {"Neutral (normal DCA)", "Unknown"}:
        return default_title, default_sub
    if s == "Aggressive accumulation":
        return "Strong accumulation opportunity", "Consider increasing periodic contributions modestly (rules-based)."
    if s == "Gradual accumulation":
        return "Gradual accumulation opportunity", "Favorable backdrop; keep investing steadily (avoid overreacting)."
    if s == "Slow down / risk control":
        return "Slow down / elevated risk", "Reduce aggressiveness; prioritize stability (rules-based)."
    return "Market context", s


def _retirement_status_explanation(*, status: str, age: float) -> str:
    a = float(age)
    if status == "Ahead":
        return "You are ahead. Keep your routine and avoid overreacting to markets."
    if status == "On Track":
        if a < 35:
            return "You are building your base. At your age, this is within normal range."
        return "You are on track. Consistency matters more than short-term returns."
    if status == "Slightly Behind":
        return "Slightly behind. Small monthly increases can make a big long-term difference."
    if status == "Behind":
        return "Behind. Consider increasing contributions or adjusting the retirement age."
    return "Critical. Focus on savings rate and steady contributions first."
