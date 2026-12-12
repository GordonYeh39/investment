"""Check local inline Markdown file links without contacting remote services."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_tracked_markdown_links():
    paths = subprocess.check_output(["git", "ls-files", "-z", "*.md"], cwd=ROOT, text=True).split(
        "\0"
    )
    missing = []
    for name in filter(None, paths):
        page = ROOT / name
        for dest in re.findall(r"\]\(([^)#\s]+)", page.read_text(encoding="utf-8")):
            if ":" not in dest and not (page.parent / dest).exists():
                missing.append(f"{name} -> {dest}")
    assert not missing, missing
