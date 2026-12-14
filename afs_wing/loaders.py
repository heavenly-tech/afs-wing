"""Load and validate wing YAML presets."""

from __future__ import annotations

from pathlib import Path

import yaml

from afs_wing.schema.wing import WingConfig


def load_wing_config(path: Path | str) -> WingConfig:
    p = Path(path).resolve()
    if not p.is_file():
        raise FileNotFoundError(p)
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"wing config must be a mapping: {p}")
    return WingConfig.model_validate(raw)