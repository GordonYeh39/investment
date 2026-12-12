"""Public entry point accepts only the packaged synthetic scenario."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from .demo import load
from .pipeline import ARTIFACTS, run


def render(records):
    plan, ledger, performance, registry, feedback = records
    lines = [
        f"# SYNTHETIC · {feedback.status}",
        f"Run `{feedback.run_id}`",
        f"{feedback.as_of.isoformat()} · historical fixture · no forward evidence",
        "## Investment plan",
    ]
    for d in plan.decisions:
        lines.extend(
            [
                f"- **{d.version} · {d.action}** · change USD {d.size_usd:.2f}",
                f"  - {d.risk} {d.entry} {d.exit}",
                f"  - {d.evidence} · {d.alternative}",
            ]
        )
    lines.append("## Paper ledger")
    for p in ledger.portfolios:
        b = p.book
        lines.append(
            f"- {b.version} · NAV {b.nav.values[-1]:.2f} · cash {b.holdings.snapshots[-1].cash:.2f} · {len(p.fills)} modeled fills · fees {sum(f.cost for f in p.fills):.2f}"
        )
    lines.append("## Relative performance")
    if performance.results:
        c = performance.results[0].report.candidate
        lines.append(f"TWR {c.twr:+.3%} · drawdown {c.max_drawdown:.3%}")
        lines.extend(
            f"- {m.role} · {m.benchmark.twr:+.3%} · active {m.excess:+.3%}"
            for m in performance.results[0].report.comparisons
        )
    lines.extend("- " + s for s in feedback.outcomes)
    lines.append("## Strategy registry")
    lines.extend(f"- {e.family} · **{e.disposition}** · {e.validation}" for e in registry.entries)
    lines.extend(["## Decision and feedback", feedback.cause, feedback.corrective_action])
    return "\n\n".join(lines) + "\n"


def publish(root: Path, records):
    folder = root / records[0].run_id
    files = {}
    for schema, obj in zip(ARTIFACTS, records, strict=True):
        raw = obj.model_dump_json(indent=2) + "\n"
        parsed = schema.model_validate_json(raw)
        if parsed != obj or parsed.run_id != folder.name or parsed.mode != "synthetic":
            raise ValueError("artifact mismatch")
        files[schema.__name__ + ".json"] = raw
    files["summary.md"] = render(records)
    root.mkdir(parents=True, exist_ok=True)
    if not folder.exists():
        with TemporaryDirectory(dir=root) as tmp:
            for name, body in files.items():
                (Path(tmp) / name).write_text(body)
            Path(tmp).rename(folder)
    for name, body in files.items():
        if (folder / name).read_bytes() != body.encode():
            raise ValueError("immutable run conflict")
    return folder


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true", required=True)
    parser.parse_args()
    records = run(*load(), synthetic=True)
    out = publish(Path(".research/daily/synthetic"), records)
    print(render(records))
    print(f"Files in {out}")
    return 2 if records[-1].status == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
