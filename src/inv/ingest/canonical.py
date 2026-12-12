"""Point-v1 canonical JSON bytes."""

import json
from hashlib import sha256


def encode(value):
    return json.dumps(
        value, sort_keys=True, allow_nan=False, ensure_ascii=False, separators=(",", ":")
    ).encode()


def digest(value):
    return sha256(encode(value)).hexdigest()
