from __future__ import annotations

import logging
import re
import sqlite3
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Optional

import feedparser
from pydantic import BaseModel, Field

from inv.db.repo import ensure_news_source, upsert_asset
from inv.util.hashing import sha256_text
from inv.util.http import HttpError, fetch_bytes, log_http_error
from inv.yamlutil import read_yaml_mapping

logger = logging.getLogger(__name__)


class RssSource(BaseModel):
    name: str
    rss_url: str
    trust_tier: int = Field(default=2, ge=1, le=3)


class NewsRssConfig(BaseModel):
    sources: list[RssSource]
    watchlist_symbols: list[str] = Field(default_factory=list)


def load_news_rss_config(path: Path) -> NewsRssConfig:
    data = read_yaml_mapping(path)
    return NewsRssConfig.model_validate(data)


def _parse_published(entry: dict[str, Any]) -> Optional[str]:
    # feedparser normalizes published_parsed/time tuples, but not always present
    if getattr(entry, "published_parsed", None):
        try:
            tt = entry.published_parsed
            if tt:
                return datetime(*tt[:6], tzinfo=timezone.utc).isoformat()
        except Exception:
            pass
    if getattr(entry, "published", None):
        try:
            # Sometimes RFC2822 dates
            dt = parsedate_to_datetime(str(entry.published))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat()
        except Exception:
            return None
    if getattr(entry, "updated_parsed", None):
        try:
            tt = entry.updated_parsed
            if tt:
                return datetime(*tt[:6], tzinfo=timezone.utc).isoformat()
        except Exception:
            pass
    return None


_SYMBOL_RE = re.compile(r"\b[A-Z]{1,5}\b")


def _extract_symbols(text: str, allowed: set[str]) -> set[str]:
    hits = {m.group(0) for m in _SYMBOL_RE.finditer(text)}
    return {s for s in hits if s in allowed}


def ingest_news_rss(
    con: sqlite3.Connection,
    *,
    cfg: NewsRssConfig,
) -> dict[str, Any]:
    allowed = {s.upper() for s in cfg.watchlist_symbols}

    inserted_items = 0
    deduped_items = 0
    linked = 0
    source_errors = 0

    for src in cfg.sources:
        try:
            status, body, _hdrs = fetch_bytes(src.rss_url)
            _ = status
        except (HttpError, OSError) as exc:
            source_errors += 1
            log_http_error(src.rss_url, exc)
            continue

        parsed = feedparser.parse(body)
        source_id = ensure_news_source(
            con,
            name=src.name,
            rss_url=src.rss_url,
            trust_tier=src.trust_tier,
        )

        for entry in parsed.entries:
            title = str(entry.get("title", "")).strip()
            link = str(entry.get("link", "")).strip()
            if not title or not link:
                continue

            summary = None
            if entry.get("summary"):
                summary = str(entry.get("summary")).strip()

            published_at = _parse_published(entry)
            content_hash = sha256_text("|".join([link, published_at or "", title]))

            cur = con.execute(
                """
                INSERT INTO news_item(source_id, published_at, title, url, summary, content_hash)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(url) DO NOTHING;
                """,
                (source_id, published_at, title, link, summary, content_hash),
            )
            if cur.rowcount == 1:
                inserted_items += 1
            else:
                deduped_items += 1

            row = con.execute("SELECT news_id FROM news_item WHERE url = ?;", (link,)).fetchone()
            if row is None:
                continue
            news_id = int(row[0])

            blob = f"{title}\n{summary or ''}"
            syms = _extract_symbols(blob, allowed)
            for sym in sorted(syms):
                asset_id = upsert_asset(con, symbol=sym, asset_type="ETF", name=None)
                con.execute(
                    """
                    INSERT INTO news_asset_link(news_id, asset_id, match_method)
                    VALUES (?, ?, 'symbol_token')
                    ON CONFLICT(news_id, asset_id) DO NOTHING;
                    """,
                    (news_id, asset_id),
                )
                linked += 1

    return {
        "news.inserted_items": inserted_items,
        "news.deduped_items": deduped_items,
        "news.asset_links": linked,
        "news.source_errors": source_errors,
    }
