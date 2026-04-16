from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from inv.yamlutil import read_yaml_mapping


class ManualEventInstance(BaseModel):
    scheduled_at: str
    period: str = ""
    importance: str = Field(default="med")
    source: str = Field(default="manual_yaml")


class ManualEvent(BaseModel):
    title: str
    category: str
    country: str = Field(default="US")
    instances: list[ManualEventInstance]


class EconManualConfig(BaseModel):
    events: list[ManualEvent]


def load_econ_manual_config(path: Path) -> EconManualConfig:
    return EconManualConfig.model_validate(read_yaml_mapping(path))


def ingest_econ_manual(con: sqlite3.Connection, *, cfg: EconManualConfig) -> dict[str, Any]:
    upserted_instances = 0

    for ev in cfg.events:
        con.execute(
            """
            INSERT INTO econ_event(country, title, category)
            VALUES (?, ?, ?)
            ON CONFLICT(country, title, category) DO NOTHING;
            """,
            (ev.country, ev.title, ev.category),
        )
        row = con.execute(
            """
            SELECT event_id
            FROM econ_event
            WHERE country = ? AND title = ? AND category = ?;
            """,
            (ev.country, ev.title, ev.category),
        ).fetchone()
        assert row is not None
        event_id = int(row[0])

        for inst in ev.instances:
            con.execute(
                """
                INSERT INTO econ_event_instance(event_id, scheduled_at, period, importance, source)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(event_id, scheduled_at, period) DO UPDATE SET
                  importance=excluded.importance,
                  source=excluded.source;
                """,
                (event_id, inst.scheduled_at, inst.period, inst.importance, inst.source),
            )
            upserted_instances += 1

    return {"econ.instances_upserted": upserted_instances}
