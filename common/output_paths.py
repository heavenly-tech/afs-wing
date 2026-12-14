"""Stage output directories (supports AFS_WING_VERIFY_ROOT for CI drift checks)."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def stage_results_dir(stage_dir: Path) -> Path:
    """Return results/ for a stage, or verify-root mirror when regenerating off-tree."""
    verify = os.environ.get("AFS_WING_VERIFY_ROOT")
    if verify:
        rel = stage_dir.resolve().relative_to(REPO_ROOT)
        return Path(verify) / rel / "results"
    return stage_dir / "results"


def stage_figures_dir(stage_dir: Path) -> Path:
    verify = os.environ.get("AFS_WING_VERIFY_ROOT")
    if verify:
        rel = stage_dir.resolve().relative_to(REPO_ROOT)
        return Path(verify) / rel / "figures"
    return stage_dir / "figures"