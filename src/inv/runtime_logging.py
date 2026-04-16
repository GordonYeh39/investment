from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)

        # Optional structured fields
        extra = getattr(record, "structured", None)
        if isinstance(extra, dict):
            payload["extra"] = extra

        return json.dumps(payload, ensure_ascii=False)


def configure_logging(*, level: str = "INFO", log_dir: Optional[Path] = None) -> None:
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level.upper())

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JsonFormatter())
    root.addHandler(handler)

    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_dir / "inv.log", encoding="utf-8")
        file_handler.setFormatter(_JsonFormatter())
        root.addHandler(file_handler)


class LogFields(logging.Filter):
    """
    Injects default structured fields into every log record.
    """

    def __init__(self, job: Optional[str] = None, run_id: Optional[str] = None) -> None:
        super().__init__()
        self.job = job
        self.run_id = run_id

    def filter(self, record: logging.LogRecord) -> bool:
        base = getattr(record, "structured", None)
        merged: dict[str, Any] = {}
        if isinstance(base, dict):
            merged.update(base)
        if self.job:
            merged.setdefault("job", self.job)
        if self.run_id:
            merged.setdefault("run_id", self.run_id)
        if merged:
            record.structured = merged
        return True
