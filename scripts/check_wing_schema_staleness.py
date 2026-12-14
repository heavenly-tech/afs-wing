#!/usr/bin/env python3
"""Exit non-zero if schemas/wing.schema.json is older than the Pydantic source."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.export_wing_schema import SHA_PATH, schema_source_fingerprint  # noqa: E402


def main() -> None:
    if not SHA_PATH.is_file():
        print("missing schemas/wing.schema.sha256 — run scripts/export_wing_schema.py", file=sys.stderr)
        raise SystemExit(1)
    expected = schema_source_fingerprint()
    recorded = SHA_PATH.read_text(encoding="utf-8").strip()
    if recorded != expected:
        print(
            "wing JSON schema is stale (afs_wing/schema/*.py changed); "
            "run scripts/export_wing_schema.py",
            file=sys.stderr,
        )
        raise SystemExit(1)
    print("wing schema freshness: OK")


if __name__ == "__main__":
    main()