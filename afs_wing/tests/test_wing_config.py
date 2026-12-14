"""Wing YAML schema and pipeline smoke tests."""

from __future__ import annotations

import subprocess
from hashlib import sha256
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


def _tracked_worktree_hashes() -> dict[str, str]:
    """SHA-256 of every tracked file present in the working tree."""
    proc = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    rels = [p.decode() for p in proc.stdout.split(b"\0") if p]
    hashes: dict[str, str] = {}
    for rel in rels:
        path = ROOT / rel
        if path.is_file():
            hashes[rel] = sha256(path.read_bytes()).hexdigest()
    return hashes


def test_git_clean_after_fake_wing_build() -> None:
    """fake_test pipeline must not change tracked files (only thesis/legacy may)."""
    before_hashes = _tracked_worktree_hashes()
    before_porcelain = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    run_pipeline(ROOT, FAKE_TEST_YAML, force=True)
    after_hashes = _tracked_worktree_hashes()
    changed_paths = sorted(
        rel for rel in set(before_hashes) | set(after_hashes) if before_hashes.get(rel) != after_hashes.get(rel)
    )
    assert changed_paths == [], (
        "fake_test pipeline changed tracked file content:\n" + "\n".join(changed_paths)
    )
    after_porcelain = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert after_porcelain == before_porcelain, (
        "fake_test pipeline changed tracked git status:\n"
        f"before:\n{before_porcelain}\nafter:\n{after_porcelain}"
    )