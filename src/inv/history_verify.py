"""Verify a public history manifest with a private cache or a fresh download."""

import argparse
import json
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from inv.history import ROOT, digest, run


def verify(manifest, archive=None, fresh=False):
    expected = json.loads(manifest.read_bytes())
    if fresh:
        path = run(expected["end"])
        actual = json.loads(path.read_bytes())
        if actual["result"] != expected["result"]:
            raise ValueError("fresh data or trajectory differs from reference")
        run(None, path)
        return
    run(None, manifest)
    if archive:
        if archive.resolve().is_relative_to(
            Path.cwd().resolve()
        ) and not archive.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError("keep private backups outside checkout or in .research/history")
        with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
            z.write(manifest, "manifest.json")
            for sha in set(expected["sources"].values()):
                z.write(ROOT / "raw" / sha, "raw/" + sha)
        # Exercise recovery in a blank directory, without extracting unknown entries.
        with tempfile.TemporaryDirectory() as folder, ZipFile(archive) as z:
            root = Path(folder)
            (root / "raw").mkdir()
            restored = root / "manifest.json"
            restored.write_bytes(z.read("manifest.json"))
            if restored.read_bytes() != manifest.read_bytes():
                raise ValueError("manifest differs")
            for sha in set(expected["sources"].values()):
                data = z.read("raw/" + sha)
                if digest(data) != sha:
                    raise ValueError("backup corrupt")
                (root / "raw" / sha).write_bytes(data)
            run(None, restored, root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--backup", type=Path)
    options.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    verify(args.manifest, args.backup, args.fresh)
    print("Verified")
