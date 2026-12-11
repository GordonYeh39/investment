"""Run directly outside CI. Only creates disposable synthetic inputs."""

import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from test_performance import example, run

from inv.performance.providers import private_snapshot


def check():
    if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        raise RuntimeError("local only")
    plan, synthetic = example("C")
    with TemporaryDirectory(dir="/tmp") as folder:
        path = Path(folder) / "bundle"
        raw = synthetic.model_dump_json().encode()
        pin = hashlib.sha256(raw).hexdigest()
        path.touch(mode=0o600)
        path.write_bytes(raw)
        assert run(plan, private_snapshot(path, pin)) == run(plan, synthetic)

        def rejects(file, digest=pin):
            with pytest.raises(ValueError, match="^private snapshot rejected$") as exc:
                private_snapshot(file, digest)
            assert exc.value.__context__ is None

        rejects(path, "0" * 64)
        path.chmod(0o644)
        rejects(path)
        path.chmod(0o400)
        link = path.with_name("link")
        link.symlink_to(path)
        rejects(link)
        path.parent.chmod(0o755)
        rejects(path)
        path.parent.chmod(0o700)
        path.chmod(0o600)
        path.write_bytes(b'{"forbidden":"synthetic"}')
        rejects(path, hashlib.sha256(path.read_bytes()).hexdigest())
        path.write_bytes(raw)
        path.with_name("alias").hardlink_to(path)
        rejects(path)
    print("PASS synthetic private replay and six rejection checks")


if __name__ == "__main__":
    check()
