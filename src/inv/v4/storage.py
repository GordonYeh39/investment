"""Write once. An authorized adapter must supply atomic create and independent download."""

from hashlib import sha256
from pathlib import Path
from typing import Protocol
from inv.ingest.point import private, save
from .contracts import FILES, Hash, Id, Record
from pydantic import model_validator
from .audit import parse, Receipt, Window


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
        a = Receipt.model_validate_json(raw, strict=True)
        folder = "06_SYSTEM"
        filename = f"{pin}.receipt.json"
    else:
        a = parse(raw)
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


class Registration(Record):
    window: Window
    artifacts: dict[Id, str]
    sources: dict[Hash, str]

    @model_validator(mode="after")
    def exact(self):
        w = self.window
        required = {t.sha256 for t in w.sources} | {
            p for p in (w.research_pin, w.semantic_pin) if p
        }
        if self.sources.keys() != required or self.artifacts.keys() != {
            r.artifact_id for r in w.expected
        }:
            raise ValueError("incomplete registration")
        keys = [*self.artifacts.values(), *self.sources.values()]
        if len(keys) != len(set(keys)) or any(not k.strip() for k in keys):
            raise ValueError("ambiguous registration")
        return self


def verify_delivery(store: Store, manifest_key: str, trusted_pin: str):
    """Trusted verifier entry. Never use a producer-provided pin or publish these results."""
    import json
    from .audit import unique, digest, validate, verify_receipt

    raw = store.download(manifest_key)
    if digest(raw) != trusted_pin:
        raise ValueError("manifest pin mismatch")
    json.loads(raw, object_pairs_hook=unique)
    registration = Registration.model_validate_json(raw, strict=True)
    w = registration.window
    blobs = []
    sources = {}
    for ref in w.expected:
        try:
            blobs.append((ref.artifact_id, store.download(registration.artifacts[ref.artifact_id])))
        except FileNotFoundError:
            continue
    for pin, key in registration.sources.items():
        try:
            sources[pin] = store.download(key)
        except FileNotFoundError:
            continue
    report = validate(w, blobs, sources)
    delivery = {}
    for ref in w.expected:
        r = Receipt.model_validate(report["receipts"][ref.producer])
        data = r.model_dump_json().encode()
        pin = digest(data)
        entry = persist(store, data, pin, receipt=True)
        verify_receipt(store.download(entry["key"]), pin, ref, w)
        delivery[ref.producer] = entry
    return {
        "manifest_sha256": trusted_pin,
        "workflow_status": report["status"],
        "receipts": delivery,
    }
