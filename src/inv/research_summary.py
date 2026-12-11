"""Compact GitHub Actions summary from public registry records."""

import json
from pathlib import Path

from inv.experiment import HOLDS


def summary(root):
    latest = {}
    for path in sorted(root.glob("*.json"), reverse=True):
        row = json.loads(path.read_text())
        latest.setdefault(row["version"], row)
        if len(latest) == len(HOLDS):
            break
    for version in HOLDS:
        row = latest.get(version)
        print(f"### {version}")
        if not row or "failure" in row:
            print("No run" if not row else "Failed at " + " / ".join(map(str, row["failure"])))
            continue
        result = row["result"]
        print(f"Through {result['end']} · retrospective reconstruction from {row['anchor']}\n")
        print("| USD | Strategy | Index | Fills |")
        print("|---|---:|---:|---:|")
        for key in ("paper", "historical"):
            r = result[key]
            print(f"| legacy {key} | {r['nav']:.2f} | {r['benchmark']:.2f} | {r['fills']} |")
        print("\n" + ("Replay verified" if "replay" in row else "Replay pending"))
        print()


if __name__ == "__main__":
    summary(Path("registry"))
