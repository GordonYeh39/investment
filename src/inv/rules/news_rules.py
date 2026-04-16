from __future__ import annotations

import re
import sqlite3
from datetime import date
from typing import Any, Dict, Optional

from inv.db.repo import RuleFinding


def _compile_taxonomy(keywords) -> list[tuple[list[re.Pattern[str]], dict[str, Any]]]:
    compiled: list[tuple[list[re.Pattern[str]], dict[str, Any]]] = []
    for r in keywords.rules:
        pats = [re.compile(p, re.IGNORECASE) for p in r.patterns]
        compiled.append((pats, {"name": r.name, "item_type": r.item_type, "horizon": r.horizon}))
    return compiled


def news_findings(con: sqlite3.Connection, *, asof: date, cfg, keywords) -> list[RuleFinding]:
    ncfg: dict[str, Any] = dict(cfg.news or {})
    max_items = int(ncfg.get("max_items", 25))

    rows = con.execute(
        """
        SELECT n.news_id, n.title, n.url, n.published_at, s.name AS source, s.trust_tier
        FROM news_item n
        JOIN news_source s ON s.source_id = n.source_id
        WHERE date(COALESCE(n.published_at, n.fetched_at)) = ?
        ORDER BY COALESCE(n.published_at, n.fetched_at) DESC
        LIMIT ?;
        """,
        (asof.isoformat(), max_items),
    ).fetchall()

    compiled = _compile_taxonomy(keywords)
    findings: list[RuleFinding] = []

    for news_id, title, url, published_at, source, trust_tier in rows:
        blob = str(title)
        matched: Optional[Dict[str, Any]] = None
        for pats, meta in compiled:
            if any(p.search(blob) for p in pats):
                matched = meta
                break

        if matched is None:
            item_type = "unknown"
            horizon = "noise"
            process = "review_but_no_action"
        else:
            item_type = str(matched["item_type"])
            horizon = str(matched["horizon"])
            if int(trust_tier) <= 2 and horizon in {"medium", "long"}:
                process = "watch_closely"
            else:
                process = "review_but_no_action"

        findings.append(
            RuleFinding(
                finding_key=f"news.item.{int(news_id)}",
                severity="info",
                category="news",
                horizon=horizon,
                label=process,
                details={
                    "news_id": int(news_id),
                    "title": str(title),
                    "url": str(url),
                    "published_at": published_at,
                    "source": str(source),
                    "trust_tier": int(trust_tier),
                    "item_type": item_type,
                },
            )
        )

    return findings
