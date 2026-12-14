#!/usr/bin/env python3
"""Compare wings/thesis staged build to committed repo results (verify tolerances)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_MODAL = ROOT / "build" / "thesis" / "structure_modal"
STAGES = (
    "02-analytical/results",
    "01-structure/results",
    "03-aero/results",
    "04-flutter/results",
    "05-control/results",
    "06-actuator/results",
)


def _extract_git_paths(dest: Path, *paths: str) -> None:
    with tempfile.NamedTemporaryFile(suffix=".tar") as tmp:
        subprocess.run(
            ["git", "archive", "--format=tar", "HEAD", *paths],
            cwd=ROOT,
            check=True,
            stdout=tmp,
        )
        tmp.flush()
        with tarfile.open(tmp.name) as tf:
            tf.extractall(dest)


def main() -> None:
    if not (BUILD_MODAL / "results" / "summary.json").is_file():
        raise SystemExit(f"missing {BUILD_MODAL}/results — run make all WING=thesis first")

    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "verify_generated_artifacts",
        ROOT / "scripts" / "verify-generated-artifacts.py",
    )
    assert spec and spec.loader
    vga = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vga)
    VerifyReport = vga.VerifyReport
    _compare_artifact_trees = vga._compare_artifact_trees

    with tempfile.TemporaryDirectory(prefix="afs-wing-thesis-verify-") as tmp:
        tmp_path = Path(tmp)
        committed_root = tmp_path / "committed"
        committed_root.mkdir()
        _extract_git_paths(committed_root, *STAGES)

        regen_root = tmp_path / "regen"
        modal_dst = regen_root / "02-analytical"
        shutil.copytree(BUILD_MODAL / "results", modal_dst / "results", dirs_exist_ok=True)
        if (BUILD_MODAL / "figures").is_dir():
            shutil.copytree(BUILD_MODAL / "figures", modal_dst / "figures", dirs_exist_ok=True)
        for rel in STAGES[1:]:
            stage, _ = rel.split("/")
            src = ROOT / stage / "results"
            if src.is_dir():
                shutil.copytree(src, regen_root / rel, dirs_exist_ok=True)

        vga._REPORT = VerifyReport()
        _compare_artifact_trees(
            committed_root=committed_root,
            regen_root=regen_root,
            git_materialize=None,
        )
        vga._REPORT.finish()
    print("verify-wing-thesis-build: OK")


if __name__ == "__main__":
    main()