"""Resolve Stage 02-analytical output directories (never fixed at import time)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_STAGE_DIR = Path(__file__).resolve().parents[1] / "02-analytical"
_REPO_ROOT = _STAGE_DIR.parent


@dataclass(frozen=True)
class AnalyticalOutputPaths:
    results_dir: Path
    figures_dir: Path
    out_dir: Path
    figure_data_dir: Path
    repo_root: Path


def analytical_output_paths() -> AnalyticalOutputPaths:
    verify_root = os.environ.get("AFS_WING_VERIFY_ROOT")
    build_root = os.environ.get("AFS_WING_BUILD_STAGE_ROOT")
    if verify_root:
        vroot = Path(verify_root)
        results = vroot / "02-analytical" / "results"
        figures = vroot / "02-analytical" / "figures"
        out_dir = vroot / "02-analytical" / "out" / "mystran"
    elif build_root:
        broot = Path(build_root)
        results = broot / "results"
        figures = broot / "figures"
        out_dir = broot / "out" / "mystran"
    else:
        results = _STAGE_DIR / "results"
        figures = _STAGE_DIR / "figures"
        out_dir = _STAGE_DIR / "out" / "mystran"
    return AnalyticalOutputPaths(
        results_dir=results,
        figures_dir=figures,
        out_dir=out_dir,
        figure_data_dir=results / "figure_data",
        repo_root=_REPO_ROOT,
    )


def stage_results_dir(stage_dir: Path) -> Path:
    """Return results/ for a stage, or verify-root mirror when regenerating off-tree."""
    verify = os.environ.get("AFS_WING_VERIFY_ROOT")
    if verify:
        rel = stage_dir.resolve().relative_to(_REPO_ROOT)
        return Path(verify) / rel / "results"
    return stage_dir / "results"


def stage_figures_dir(stage_dir: Path) -> Path:
    verify = os.environ.get("AFS_WING_VERIFY_ROOT")
    if verify:
        rel = stage_dir.resolve().relative_to(_REPO_ROOT)
        return Path(verify) / rel / "figures"
    return stage_dir / "figures"