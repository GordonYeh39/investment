from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date
from typing import Any, Dict, Optional

from inv.db.repo import RuleFinding


def _get_portfolio_id(con: sqlite3.Connection, name: str) -> Optional[int]:
    row = con.execute("SELECT portfolio_id FROM portfolio WHERE name = ?;", (name,)).fetchone()
    if row is None:
        return None
    return int(row[0])


def _latest_snapshot_on_or_before(con: sqlite3.Connection, portfolio_id: int, asof: date) -> Optional[int]:
    row = con.execute(
        """
        SELECT snapshot_id
        FROM position_snapshot
        WHERE portfolio_id = ?
          AND asof_date <= ?
        ORDER BY asof_date DESC
        LIMIT 1;
        """,
        (portfolio_id, asof.isoformat()),
    ).fetchone()
    if row is None:
        return None
    return int(row[0])


def portfolio_findings(con: sqlite3.Connection, *, asof: date, cfg) -> list[RuleFinding]:
    portfolio_name = str(cfg.portfolio_name)
    portfolio_id = _get_portfolio_id(con, portfolio_name)
    if portfolio_id is None:
        return [
            RuleFinding(
                finding_key="portfolio.missing_portfolio",
                severity="warn",
                category="portfolio",
                horizon="long",
                label="portfolio_not_configured",
                details={"portfolio_name": portfolio_name},
            )
        ]

    snapshot_id = _latest_snapshot_on_or_before(con, portfolio_id, asof)
    if snapshot_id is None:
        return [
            RuleFinding(
                finding_key="portfolio.missing_snapshot",
                severity="info",
                category="portfolio",
                horizon="long",
                label="no_position_snapshot",
                details={"portfolio_name": portfolio_name, "asof": asof.isoformat()},
            )
        ]

    lines = con.execute(
        """
        SELECT a.symbol, l.market_value, l.quantity, m.bucket
        FROM position_snapshot_line l
        JOIN asset a ON a.asset_id = l.asset_id
        LEFT JOIN asset_bucket_map m
          ON m.portfolio_id = ? AND m.asset_id = l.asset_id
        WHERE l.snapshot_id = ?;
        """,
        (portfolio_id, snapshot_id),
    ).fetchall()

    mv_total = 0.0
    mv_by_symbol: dict[str, float] = {}
    bucket_by_symbol: Dict[str, Optional[str]] = {}

    for sym, mv, qty, bucket in lines:
        symbol = str(sym)
        market_value = float(mv) if mv is not None else 0.0
        if market_value == 0.0 and qty is not None:
            # V1: if MV missing, skip weighting (can't infer without prices here)
            continue
        mv_by_symbol[symbol] = mv_by_symbol.get(symbol, 0.0) + market_value
        bucket_by_symbol[symbol] = str(bucket) if bucket is not None else None
        mv_total += market_value

    if mv_total <= 0:
        return [
            RuleFinding(
                finding_key="portfolio.no_market_values",
                severity="info",
                category="portfolio",
                horizon="long",
                label="snapshot_missing_market_values",
                details={"portfolio_name": portfolio_name, "snapshot_id": snapshot_id},
            )
        ]

    weights = {s: v / mv_total for s, v in mv_by_symbol.items()}
    max_sym = max(weights.items(), key=lambda kv: kv[1])

    targets = con.execute(
        """
        SELECT bucket, min_pct, target_pct, max_pct
        FROM allocation_target
        WHERE portfolio_id = ?;
        """,
        (portfolio_id,),
    ).fetchall()

    target_by_bucket = {
        str(r[0]): {"min": float(r[1]), "target": float(r[2]), "max": float(r[3])} for r in targets
    }

    bucket_weights: dict[str, float] = defaultdict(float)
    unbucketed = 0.0
    for sym, w in weights.items():
        b = bucket_by_symbol.get(sym)
        if not b:
            unbucketed += w
            continue
        bucket_weights[b] += w

    pcfg: dict[str, Any] = dict(cfg.portfolio or {})
    drift_warn = float(pcfg.get("drift_warn_pp", 3.0))
    drift_alert = float(pcfg.get("drift_alert_pp", 6.0))
    conc_warn = float(pcfg.get("concentration_warn", 0.15))
    conc_alert = float(pcfg.get("concentration_alert", 0.22))
    cash_bucket = str(pcfg.get("cash_bucket", "CASH"))
    cash_min = float(pcfg.get("cash_min_pct", 0.0))
    cash_max = float(pcfg.get("cash_max_pct", 0.10))

    findings: list[RuleFinding] = []

    findings.append(
        RuleFinding(
            finding_key="portfolio.snapshot_summary",
            severity="info",
            category="portfolio",
            horizon="long",
            label="snapshot_summary",
            details={
                "portfolio_name": portfolio_name,
                "snapshot_id": snapshot_id,
                "mv_total": round(mv_total, 2),
                "largest_position": {"symbol": max_sym[0], "weight": round(max_sym[1], 6)},
                "bucket_weights": {k: round(v, 6) for k, v in sorted(bucket_weights.items())},
                "unbucketed_weight": round(unbucketed, 6),
            },
        )
    )

    if max_sym[1] >= conc_alert:
        sev = "alert"
    elif max_sym[1] >= conc_warn:
        sev = "warn"
    else:
        sev = "info"

    if sev != "info":
        findings.append(
            RuleFinding(
                finding_key="portfolio.concentration",
                severity=sev,
                category="portfolio",
                horizon="long",
                label="concentration_increasing" if sev != "info" else "concentration_ok",
                details={
                    "symbol": max_sym[0],
                    "weight": round(max_sym[1], 6),
                    "thresholds": {"warn": conc_warn, "alert": conc_alert},
                },
            )
        )

    cash_w = bucket_weights.get(cash_bucket, 0.0)
    if cash_w < cash_min or cash_w > cash_max:
        findings.append(
            RuleFinding(
                finding_key="portfolio.cash_band",
                severity="warn",
                category="portfolio",
                horizon="medium",
                label="cash_outside_band",
                details={
                    "cash_bucket": cash_bucket,
                    "cash_weight": round(cash_w, 6),
                    "min": cash_min,
                    "max": cash_max,
                },
            )
        )

    for bucket, w in sorted(bucket_weights.items()):
        t = target_by_bucket.get(bucket)
        if not t:
            continue
        target = float(t["target"])
        drift_pp = abs(w - target) * 100.0
        if drift_pp >= drift_alert:
            sev = "alert"
        elif drift_pp >= drift_warn:
            sev = "warn"
        else:
            continue

        findings.append(
            RuleFinding(
                finding_key=f"portfolio.drift.{bucket}",
                severity=sev,
                category="portfolio",
                horizon="long",
                label="allocation_drift",
                details={
                    "bucket": bucket,
                    "weight": round(w, 6),
                    "target": target,
                    "drift_pp": round(drift_pp, 3),
                    "thresholds_pp": {"warn": drift_warn, "alert": drift_alert},
                },
            )
        )

    if unbucketed >= 0.000001:
        findings.append(
            RuleFinding(
                finding_key="portfolio.unbucketed_positions",
                severity="warn",
                category="portfolio",
                horizon="long",
                label="missing_bucket_mapping",
                details={"unbucketed_weight": round(unbucketed, 6)},
            )
        )

    return findings
