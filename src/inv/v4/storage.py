"""Write once. An authorized adapter must supply atomic create and independent download."""

from hashlib import sha256
from pathlib import Path
from typing import Protocol
from inv.ingest.point import private, save
from .contracts import ADAPTER, FILES


class Store(Protocol):
    def create(self, key: str, data: bytes) -> None: ...
    def download(self, key: str) -> bytes: ...


class Local:
    def __init__(self, root: Path):
        private(root)
        self.root = root

    def _file(self, key):
        parts = key.split("/")
        if any(p in ("", ".", "..") for p in parts):
            raise ValueError("unsafe key")
        folder = self.root
        for part in parts[:-1]:
            folder = folder / part
            private(folder)
        path = folder / parts[-1]
        if path.is_symlink():
            raise ValueError("unsafe link")
        return path

    def create(self, key, data):
        save(self._file(key), data)

    def download(self, key):
        return self._file(key).read_bytes()


def persist(store: Store, raw: bytes, pin: str, receipt: bool = False):
    if sha256(raw).hexdigest() != pin:
        raise ValueError("input digest")
    if receipt:
        from .audit import Receipt

        a = Receipt.model_validate_json(raw, strict=True)
        folder = "06_SYSTEM"
        filename = f"{pin}.receipt.json"
    else:
        a = ADAPTER.validate_json(raw, strict=True)
        folder = {
            "A1": "01_DAILY",
            "A2": "02_PORTFOLIO",
            "A3": "03_RESEARCH",
            "A4": "03_RESEARCH",
            "A5": "04_DECISIONS",
            "A6": "05_EVALUATION",
        }[a.agent_id]
        filename = FILES[a.agent_id] + ".json"
    key = (
        f"{folder}/{a.trading_date:%Y/%m/%Y-%m-%d}/{a.workflow_run_id}/{a.agent_run_id}/{filename}"
    )
    try:
        store.create(key, raw)
    except FileExistsError:
        pass
    data = store.download(key)
    if data != raw or sha256(data).hexdigest() != pin:
        raise ValueError("readback mismatch")
    return {"key": key, "sha256": pin, "status": "PASS"}
