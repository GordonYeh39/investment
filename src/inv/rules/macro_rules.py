from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from typing import Any, Optional, Tuple

from inv.db.repo import RuleFinding


def _latest_value(con: sqlite3.Connection, key: str) -> Optional[Tuple[str, float]]:
    row = con.execute(
        """
        SELECT o.date, o.value
        FROM macro_observation o
        JOIN macro_series s ON s.series_id = o.series_id
        WHERE s.key = ?
        ORDER BY o.date DESC
        LIMIT 1;
        """,
        (key,),
    ).fetchone()
    if row is None:
        return None
    return str(row[0]), float(row[1])


def _value_near_date(con: sqlite3.Connection, key: str, near: date) -> Optional[Tuple[str, float]]:
    row = con.execute(
        """
        SELECT o.date, o.value
        FROM macro_observation o
        JOIN macro_series s ON s.series_id = o.series_id
        WHERE s.key = ?
          AND o.date <= ?
        ORDER BY o.date DESC
        LIMIT 1;
        """,
        (key, near.isoformat()),
    ).fetchone()
    if row is None:
        return None
    return str(row[0]), float(row[1])


def _yoy_percent_for_monthly_index(con: sqlite3.Connection, key: str, near: date) -> Optional[Tuple[str, float]]:
    latest = _value_near_date(con, key, near)
    if not latest:
        return None
    latest_date = date.fromisoformat(latest[0])
    prior = latest_date.replace(year=latest_date.year - 1)
    prior_obs = _value_near_date(con, key, prior)
    if not prior_obs:
        return None
    if prior_obs[1] == 0:
        return None
    yoy = (latest[1] / prior_obs[1] - 1.0) * 100.0
    return latest[0], float(yoy)


def macro_findings(con: sqlite3.Connection, *, asof: date, cfg) -> list[RuleFinding]:
    mcfg: dict[str, Any] = dict(cfg.macro or {})
    keys_cfg = mcfg.get("watch_keys", [])
    if not isinstance(keys_cfg, list):
        keys_cfg = []

    findings: list[RuleFinding] = []

    # Simple “macro risk elevated” composite (fully configurable thresholds)
    fed_key = str(mcfg.get("fed_funds_key", "FEDFUNDS"))
    unrate_key = str(mcfg.get("unemployment_key", "UNRATE"))
    cpi_index_key = str(mcfg.get("cpi_index_key", "CPIAUCSL"))

    fed = _latest_value(con, fed_key)
    unrate = _latest_value(con, unrate_key)
    cpi_yoy = _yoy_percent_for_monthly_index(con, cpi_index_key, asof)

    if fed:
        findings.append(
            RuleFinding(
                finding_key="macro.latest.FEDFUNDS",
                severity="info",
                category="macro",
                horizon="long",
                label="macro_latest",
                details={"key": fed_key, "date": fed[0], "value": fed[1]},
            )
        )
    if unrate:
        findings.append(
            RuleFinding(
                finding_key="macro.latest.UNRATE",
                severity="info",
                category="macro",
                horizon="long",
                label="macro_latest",
                details={"key": unrate_key, "date": unrate[0], "value": unrate[1]},
            )
        )
    if cpi_yoy:
        findings.append(
            RuleFinding(
                finding_key="macro.cpi.yoy",
                severity="info",
                category="macro",
                horizon="long",
                label="macro_cpi_yoy",
                details={"key": cpi_index_key, "date": cpi_yoy[0], "yoy_pct": cpi_yoy[1]},
            )
        )

    fed_thr = float(mcfg.get("fed_funds_elevated", 4.5))
    unrate_jump = float(mcfg.get("unemployment_3m_jump", 0.4))
    cpi_high = float(mcfg.get("cpi_yoy_high", 3.5))

    elevated_reasons: list[dict[str, Any]] = []

    if fed and fed[1] >= fed_thr:
        elevated_reasons.append({"reason": "fed_funds_elevated", "value": fed[1], "threshold": fed_thr})

    if unrate:
        past = _value_near_date(con, unrate_key, asof - timedelta(days=90))
        if past:
            if unrate[1] - past[1] >= unrate_jump:
                elevated_reasons.append(
                    {
                        "reason": "unemployment_moving_up",
                        "latest": {"date": unrate[0], "value": unrate[1]},
                        "prior_90d": {"date": past[0], "value": past[1]},
                        "threshold_delta": unrate_jump,
                    }
                )

    if cpi_yoy and cpi_yoy[1] >= cpi_high:
        elevated_reasons.append(
            {"reason": "inflation_pressure", "cpi_yoy_pct": cpi_yoy[1], "threshold": cpi_high}
        )

    if elevated_reasons:
        findings.append(
            RuleFinding(
                finding_key="macro.risk_elevated",
                severity="warn",
                category="macro",
                horizon="medium",
                label="macro_risk_elevated",
                details={"reasons": elevated_reasons, "asof": asof.isoformat()},
            )
        )
    else:
        findings.append(
            RuleFinding(
                finding_key="macro.risk_not_elevated",
                severity="info",
                category="macro",
                horizon="long",
                label="macro_risk_not_elevated",
                details={"asof": asof.isoformat()},
            )
        )

    # Generic “watch key” passthrough for auditability
    for k in keys_cfg:
        if not isinstance(k, str):
            continue
        latest = _latest_value(con, k)
        if not latest:
            continue
        findings.append(
            RuleFinding(
                finding_key=f"macro.watch.{k}",
                severity="info",
                category="macro",
                horizon="long",
                label="macro_watch_key",
                details={"key": k, "date": latest[0], "value": latest[1]},
            )
        )

    return findings
