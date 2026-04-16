from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Optional


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON;")
    return con


def exec_script(con: sqlite3.Connection, sql: str) -> None:
    con.executescript(sql)


def fetch_one(con: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> Optional[sqlite3.Row]:
    cur = con.execute(sql, params)
    return cur.fetchone()


def fetch_all(con: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    cur = con.execute(sql, params)
    return list(cur.fetchall())
