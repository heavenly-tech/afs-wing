"""Wing YAML schema and pipeline smoke tests."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml
from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.runner import STUB_STAGES, run_pipeline
from afs_wing.schema.wing import PLACEHOLDER, WingConfig

ROOT = Path(__file__).resolve().parents[2]
FAKE_TEST_YAML = ROOT / "tests" / "fixtures" / "wings" / "fake_test.yaml"


def test_template_yaml_rejects_placeholders() -> None:
    with pytest.raises(ValueError, match="REPLACE_ME|validation failed"):
        load_wing_config(ROOT / "wings" / "template.yaml")


def test_fake_test_yaml_validates() -> None:
    cfg = load_wing_config(FAKE_TEST_YAML)
    assert cfg.meta.name == "fake_test"


def test_spar_gap_at_same_x_rejected() -> None:
    cfg = load_wing_config(FAKE_TEST_YAML)
    a, b = cfg.spars[0], cfg.spars[1]
    gap_spar = b.model_copy(update={"y_start_m": a.y_end_m + 0.05, "x_over_c": a.x_over_c})
    bad = cfg.model_copy(update={"spars": [a, gap_spar]})
    with pytest.raises(ValueError, match="spars gap"):
        WingConfig.model_validate(bad.model_dump())


def test_thesis_yaml_legacy_labels() -> None:
    cfg = load_wing_config(ROOT / "wings" / "thesis.yaml")
    assert "legacy" in cfg.meta.description.lower() or "appendix" in cfg.meta.description.lower()
    assert cfg.analysis.beam_n_elements == 96


def test_stub_stages_flagged(tmp_path: Path) -> None:
    build = run_pipeline(ROOT, FAKE_TEST_YAML, force=True)
    manifest = yaml.safe_load((build / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["unimplemented_stages"] == list(STUB_STAGES)
    for stage in STUB_STAGES:
        assert (build / stage / f"{stage}.json").is_file()


def test_schema_json_matches_pydantic() -> None:
    from scripts.check_wing_schema_staleness import main as schema_fresh_main

    schema_fresh_main()
    cfg = load_wing_config(FAKE_TEST_YAML)
    assert cfg.analysis.n_modes >= 4


def test_git_clean_after_fake_wing_build() -> None:
    run_pipeline(ROOT, FAKE_TEST_YAML, force=True)
    out = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    dirty = [ln for ln in out.stdout.splitlines() if ln.strip()]
    assert dirty == [], f"tracked tree dirty after pipeline:\n" + "\n".join(dirty)