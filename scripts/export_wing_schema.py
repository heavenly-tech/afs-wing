#!/usr/bin/env python3
"""Export JSON Schema from afs_wing Pydantic models and record source fingerprint."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from afs_wing.schema.wing import WingConfig  # noqa: E402

SCHEMA_PATH = ROOT / "schemas" / "wing.schema.json"
SHA_PATH = ROOT / "schemas" / "wing.schema.sha256"
SOURCE_PATH = ROOT / "afs_wing" / "schema" / "wing.py"


def schema_source_fingerprint() -> str:
    h = hashlib.sha256()
    h.update(SOURCE_PATH.read_bytes())
    h.update(b"\n")
    h.update((ROOT / "afs_wing" / "schema" / "boundary.py").read_bytes())
    return h.hexdigest()


def main() -> None:
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    schema = WingConfig.model_json_schema()
    schema["$comment"] = (
        "Generated from afs_wing.schema.wing.WingConfig — run scripts/export_wing_schema.py after edits."
    )
    SCHEMA_PATH.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    SHA_PATH.write_text(schema_source_fingerprint() + "\n", encoding="utf-8")
    print(f"Wrote {SCHEMA_PATH.relative_to(ROOT)} and {SHA_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()