from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo


def today_in_tz(tz_name: str) -> date:
    return datetime.now(tz=ZoneInfo(tz_name)).date()


def format_date(d: date) -> str:
    return d.isoformat()
