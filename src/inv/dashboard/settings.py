from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from inv.yamlutil import read_yaml_mapping


def load_dashboard_settings(root: Path) -> Dict[str, Any]:
    return read_yaml_mapping(root / "configs/dashboard/settings.yaml")


def default_thresholds() -> Dict[str, float]:
    return {
        "ahead_min": 1.05,
        "on_track_min": 0.97,
        "slightly_behind_min": 0.93,
        "behind_min": 0.88,
    }
