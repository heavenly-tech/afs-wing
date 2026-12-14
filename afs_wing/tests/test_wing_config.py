"""Wing YAML schema and pipeline smoke tests."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.runner import STUB_STAGES, run_pipeline
from afs_wing.schema.wing import PLACEHOLDER, WingConfig

ROOT = Path(__file__).resolve().parents[2]


def test_template_yaml_rejects_placeholders() -> None:
    with pytest.raises(Exception):
        load_wing_config(ROOT / "wings" / "template.yaml")


def test_fake_test_yaml_validates() -> None:
    cfg = load_wing_config(ROOT / "wings" / "fake_test.yaml")
    assert cfg.meta.name == "fake_test"


def test_thesis_yaml_legacy_labels() -> None:
    cfg = load_wing_config(ROOT / "wings" / "thesis.yaml")
    assert "legacy" in cfg.meta.description.lower() or "appendix" in cfg.meta.description.lower()
    assert cfg.analysis.beam_n_elements == 96


def test_stub_stages_flagged(tmp_path: Path) -> None:
    build = run_pipeline(ROOT, ROOT / "wings" / "fake_test.yaml", force=True)
    manifest = yaml.safe_load((build / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["unimplemented_stages"] == list(STUB_STAGES)
    for stage in STUB_STAGES:
        assert (build / stage / f"{stage}.json").is_file()


def test_schema_json_matches_pydantic() -> None:
    raw = yaml.safe_load((ROOT / "wings" / "fake_test.yaml").read_text(encoding="utf-8"))
    WingConfig.model_validate(raw)
    assert PLACEHOLDER not in str(raw)