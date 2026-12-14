"""Stage cache: editing listed source files invalidates structure_modal."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.manifest import sha256_file
from afs_wing.pipeline.runner import run_pipeline
from afs_wing.pipeline.stage_inputs import REPO_ROOT, STAGE_SOURCE_FILES, stage_inputs_hash

ROOT = Path(__file__).resolve().parents[2]
THESIS = ROOT / "wings" / "thesis.yaml"


def _mtime_marker(stage_dir: Path) -> float:
    p = stage_dir / "structure_modal.json"
    return p.stat().st_mtime if p.is_file() else 0.0


@pytest.mark.parametrize("rel_path", STAGE_SOURCE_FILES["structure_modal"])
def test_structure_modal_sources_list_real_files(rel_path: str) -> None:
    assert (REPO_ROOT / rel_path).is_file(), f"missing stage source {rel_path}"


def test_thesis_data_in_structure_modal_sources() -> None:
    assert "common/thesis_data.py" in STAGE_SOURCE_FILES["structure_modal"]
    assert "02-analytical/src/analytical/analytical.py" in STAGE_SOURCE_FILES["structure_modal"]


def test_editing_source_changes_inputs_hash(tmp_path: Path) -> None:
    cfg = load_wing_config(THESIS)
    h0 = stage_inputs_hash("structure_modal", cfg, {})
    target = REPO_ROOT / "common/thesis_data.py"
    text = target.read_text(encoding="utf-8")
    marker = "\n# stage-cache-test-marker\n"
    if marker.strip() in text:
        pytest.skip("marker already present")
    try:
        target.write_text(text + marker, encoding="utf-8")
        h1 = stage_inputs_hash("structure_modal", cfg, {})
        assert h1 != h0
    finally:
        target.write_text(text, encoding="utf-8")