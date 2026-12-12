"""Regenerate wire documentation from installed daily contracts."""

import json
from pathlib import Path

from inv.daily.models import Export, Study
from inv.daily.pipeline import ARTIFACTS

if __name__ == "__main__":
    for t in (Export, Study, *ARTIFACTS):
        path = Path(__file__).with_name(t.__name__ + ".schema.json")
        path.write_text(json.dumps(t.model_json_schema(), sort_keys=True) + "\n")
