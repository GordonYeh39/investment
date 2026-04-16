from __future__ import annotations

from pathlib import Path

import yaml


def test_all_repo_configs_are_valid_yaml() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    cfg_dir = repo_root / "configs"
    paths = sorted(cfg_dir.rglob("*.yaml"))
    assert paths, f"expected yaml configs under {cfg_dir}"

    for p in paths:
        text = p.read_text(encoding="utf-8")
        try:
            yaml.safe_load(text)
        except Exception as exc:
            raise AssertionError(f"Invalid YAML: {p.relative_to(repo_root)}") from exc
