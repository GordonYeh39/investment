from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, Field

from inv.yamlutil import read_yaml_mapping


class PathsConfig(BaseModel):
    db_path: str = Field(default="./data/investment.sqlite3")
    reports_dir: str = Field(default="./reports")
    logs_dir: str = Field(default="./data/logs")
    raw_dir: str = Field(default="./data/raw")


class AppConfig(BaseModel):
    timezone: str = Field(default="America/Los_Angeles")
    log_level: str = Field(default="INFO")
    store_raw_payloads: bool = Field(default=False)
    paths: PathsConfig = Field(default_factory=PathsConfig)


class LoadedConfigs(BaseModel):
    root: Path
    app: AppConfig
    files: dict[str, Any] = Field(default_factory=dict)


def load_dotenv(root: Path) -> None:
    try:
        from dotenv import load_dotenv  # type: ignore
    except Exception:
        return

    env_path = root / ".env"
    if env_path.is_file():
        load_dotenv(env_path)


def load_configs(*, root: Path, config_dir: Optional[Path] = None) -> LoadedConfigs:
    load_dotenv(root)

    cfg_dir = config_dir or (root / "configs")
    app_path = cfg_dir / "app.yaml"
    if not app_path.is_file():
        raise FileNotFoundError(f"Missing {app_path}")

    app_dict = read_yaml_mapping(app_path)
    app = AppConfig.model_validate(app_dict)

    # Env overrides (handy for CI / one-off runs)
    db_env = os.environ.get("INVESTMENT_DB_PATH")
    if db_env:
        app.paths.db_path = db_env

    files: dict[str, Any] = {}
    for path in sorted(cfg_dir.rglob("*.yaml"), key=lambda p: str(p.as_posix())):
        rel = path.relative_to(cfg_dir).as_posix()
        files[rel] = read_yaml_mapping(path)

    return LoadedConfigs(root=root, app=app, files=files)


def config_fingerprint(files: dict[str, Any]) -> str:
    """
    Stable fingerprint for auditing rule runs.

    V1: hash only the loaded YAML dicts in sorted key order.
    """
    canonical = yaml.safe_dump(files, sort_keys=True, allow_unicode=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
