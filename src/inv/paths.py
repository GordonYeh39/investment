from __future__ import annotations

import os
from pathlib import Path
from typing import Optional


def _is_project_root(path: Path) -> bool:
    return (path / "pyproject.toml").is_file() and (path / "migrations").is_dir()


def resolve_project_root(*, cwd: Optional[Path] = None) -> Path:
    """
    Resolve the repository root for local development.

    Resolution order:
    - INVESTMENT_PROJECT_ROOT env var
    - walk parents from cwd for pyproject.toml + migrations/
    - infer from this file location (src-layout: .../investment/src/inv/paths.py -> .../investment)
    """
    env = os.environ.get("INVESTMENT_PROJECT_ROOT")
    if env:
        root = Path(env).expanduser().resolve()
        if not _is_project_root(root):
            raise ValueError(
                f"INVESTMENT_PROJECT_ROOT is set but does not look like an investment repo root: {root}"
            )
        return root

    start = (cwd or Path.cwd()).resolve()
    for p in [start, *start.parents]:
        if _is_project_root(p):
            return p

    here = Path(__file__).resolve()
    inferred = here.parents[2]  # .../investment/src/inv -> .../investment
    if _is_project_root(inferred):
        return inferred

    raise ValueError(
        "Could not resolve project root. Run from the investment/ directory or set INVESTMENT_PROJECT_ROOT."
    )
