"""Load and validate wing YAML presets."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from afs_wing.schema.wing import PLACEHOLDER, WingConfig


def load_wing_config(path: Path | str) -> WingConfig:
    p = Path(path).resolve()
    if not p.is_file():
        raise FileNotFoundError(p)
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"wing config must be a mapping: {p}")
    try:
        return WingConfig.model_validate(raw)
    except ValidationError as exc:
        lines = [f"wing config validation failed for {p.name}:"]
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", ()))
            msg = err.get("msg", "invalid")
            if PLACEHOLDER in msg or "REPLACE_ME" in str(err.get("input", "")):
                lines.append(f"  - {loc}: fill in REPLACE_ME with your design value")
            else:
                lines.append(f"  - {loc}: {msg}")
        raise ValueError("\n".join(lines)) from exc