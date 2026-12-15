#!/usr/bin/env python3
"""Generate docs/WING-CONFIG.md from the wing JSON schema and Pydantic metadata."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas" / "wing.schema.json"
OUT = ROOT / "docs" / "WING-CONFIG.md"


def _walk_props(props: dict, prefix: str = "") -> list[str]:
    lines: list[str] = []
    for key, spec in sorted(props.items()):
        path = f"{prefix}.{key}" if prefix else key
        desc = spec.get("description", "")
        typ = spec.get("type") or "|".join(spec.get("anyOf", [{}])[0].keys()) if "anyOf" in spec else "object"
        if spec.get("$ref"):
            typ = spec["$ref"].rsplit("/", 1)[-1]
        lines.append(f"| `{path}` | {typ} | {desc} |")
        if spec.get("type") == "object" and "properties" in spec:
            lines.extend(_walk_props(spec["properties"], path))
    return lines


def main() -> None:
    if not SCHEMA.is_file():
        raise SystemExit("schemas/wing.schema.json missing — run scripts/export_wing_schema.py first")
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    props = schema.get("properties", {})
    table_rows = _walk_props(props)
    body = f"""# Wing configuration (`wings/*.yaml`)

Wing presets are YAML files validated by `afs_wing.schema.wing.WingConfig` (JSON Schema: [`schemas/wing.schema.json`](../schemas/wing.schema.json)).

## Quick start

1. Copy [`wings/template.yaml`](../wings/template.yaml) to `wings/<your-wing>.yaml`.
2. Replace every `REPLACE_ME` token (validation rejects placeholders).
3. Run `make all WING=<your-wing>` — outputs land in `build/<your-wing>/` with a `manifest.json` input-hash cache.

## Legacy thesis preset

[`wings/thesis.yaml`](../wings/thesis.yaml) encodes thesis Appendix B lumped beam inputs (labelled legacy; $\\rho_A$ erroneous per thesis p.17–18). It must reproduce PR #1 modal results in `02-analytical/results/`.

## Top-level fields

| Field | Type | Description |
| --- | --- | --- |
"""
    body += "\n".join(table_rows)
    body += """

## Staleness check

After editing `afs_wing/schema/`, run:

```bash
python3 scripts/export_wing_schema.py
python3 scripts/check_wing_schema_staleness.py
```

CI and `make schema-check` fail if the exported schema fingerprint drifts.
"""
    OUT.write_text(body, encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()