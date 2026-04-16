from __future__ import annotations

import logging
import traceback
from datetime import date
from pathlib import Path
from typing import Any, Optional

from inv.config import LoadedConfigs
from inv.db.connect import connect
from inv.db.repo import finish_ingest_run, insert_ingest_run_start
from inv.ingest.allocation_targets import load_allocation_targets, upsert_allocation_targets
from inv.ingest.econ_manual import ingest_econ_manual, load_econ_manual_config
from inv.ingest.macro_fred import ingest_macro_fred, load_macro_fred_config
from inv.ingest.market_stooq import ingest_market_stooq, load_market_stooq_config
from inv.ingest.news_rss import ingest_news_rss, load_news_rss_config
from inv.ingest.portfolio_csv import import_positions_csv, load_portfolio_csv_config
from inv.ingest.seed_portfolio import load_asset_bucket_map, seed_assets_and_buckets

logger = logging.getLogger(__name__)


def _merge_stats(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    out = dict(a)
    for k, v in b.items():
        if k in out and isinstance(out[k], (int, float)) and isinstance(v, (int, float)):
            out[k] = out[k] + v
        else:
            out[k] = v
    return out


def ingest_daily(
    cfg: LoadedConfigs,
    *,
    asof: date,
    positions_csv: Optional[Path] = None,
) -> dict[str, Any]:
    root = cfg.root
    db_path = (root / cfg.app.paths.db_path).resolve()

    con = connect(db_path)
    ingest_run_id = insert_ingest_run_start(con, job_name=f"ingest_daily:{asof.isoformat()}")
    con.commit()

    stats: dict[str, Any] = {"asof": asof.isoformat()}
    status = "success"
    err: Optional[str] = None

    try:
        # Portfolio metadata (idempotent)
        stats = _merge_stats(
            stats,
            upsert_allocation_targets(
                con,
                cfg=load_allocation_targets(root / "configs/portfolio/main_targets.yaml"),
            ),
        )
        stats = _merge_stats(
            stats,
            seed_assets_and_buckets(
                con,
                cfg=load_asset_bucket_map(root / "configs/portfolio/asset_bucket_map.yaml"),
            ),
        )

        # Market + macro + calendar + news
        stats = _merge_stats(
            stats,
            ingest_market_stooq(
                con,
                cfg=load_market_stooq_config(root / "configs/sources/market_stooq.yaml"),
                asof=asof,
            ),
        )
        stats = _merge_stats(
            stats,
            ingest_macro_fred(con, cfg=load_macro_fred_config(root / "configs/sources/macro_fred.yaml")),
        )
        stats = _merge_stats(
            stats,
            ingest_econ_manual(con, cfg=load_econ_manual_config(root / "configs/sources/econ_calendar.yaml")),
        )

        news_cfg = load_news_rss_config(root / "configs/sources/news_rss.yaml")
        stats = _merge_stats(stats, ingest_news_rss(con, cfg=news_cfg))

        if positions_csv is not None:
            stats = _merge_stats(
                stats,
                import_positions_csv(
                    con,
                    cfg=load_portfolio_csv_config(root / "configs/portfolio/portfolio_csv.yaml"),
                    csv_path=positions_csv,
                    asof_date=asof.isoformat(),
                    source=f"csv:{positions_csv.name}",
                ),
            )

        con.commit()
    except Exception as exc:
        con.rollback()
        status = "error"
        err = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
        logger.exception("ingest_daily failed", extra={"structured": {"error": str(exc)}})
    finally:
        finish_ingest_run(con, ingest_run_id=ingest_run_id, status=status, stats=stats, error=err)
        con.commit()
        con.close()

    if status != "success":
        raise RuntimeError(err or "ingest_daily failed")

    return stats
