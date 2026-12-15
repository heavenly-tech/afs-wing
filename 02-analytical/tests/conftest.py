from __future__ import annotations

from pathlib import Path

import pytest

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.stages.section_properties import run_section_properties
from common import wing_runtime

ROOT = Path(__file__).resolve().parents[2]
_THESIS_SEC_DIR = Path("/tmp/afs-wing-thesis-sections")


@pytest.fixture(autouse=True)
def _thesis_wing_runtime() -> None:
    """Activate thesis.yaml so solver tests use the Bristol reproduction preset."""
    wing_runtime.clear()
    cfg = load_wing_config(ROOT / "wings" / "thesis.yaml")
    sec = run_section_properties(cfg, {}, _THESIS_SEC_DIR)
    wing_runtime.activate_from_config(cfg, sec.strips)
    yield
    wing_runtime.clear()