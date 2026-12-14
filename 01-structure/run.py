#!/usr/bin/env python3
"""Extract 01-structure FE/MYSTRAN slice from the Stage 1 pipeline outputs."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.output_paths import stage_figures_dir, stage_results_dir
STAGE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = stage_results_dir(STAGE_DIR)
FIGURES_DIR = stage_figures_dir(STAGE_DIR)
_VERIFY = os.environ.get("AFS_WING_VERIFY_ROOT")
SOURCE_RESULTS = (
    Path(_VERIFY) / "02-analytical" / "results"
    if _VERIFY
    else ROOT / "02-analytical" / "results"
)
SOURCE_FIGURES = (
    Path(_VERIFY) / "02-analytical" / "figures"
    if _VERIFY
    else ROOT / "02-analytical" / "figures"
)

FE_FIGURES = (
    "mesh_convergence.png",
    "mode_shapes_fe.png",
)


def main() -> None:
    summary_path = SOURCE_RESULTS / "summary.json"
    convergence_path = SOURCE_RESULTS / "convergence.json"
    if not summary_path.is_file():
        raise FileNotFoundError(
            f"Missing {summary_path}; run 02-analytical/run.py first (make results)."
        )

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    convergence = json.loads(convergence_path.read_text(encoding="utf-8"))

    payload = {
        "stage": "01-structure",
        "inputs": {
            "geometry": summary["inputs"]["geometry"],
            "sections": summary["inputs"]["sections"],
            "actuator": summary["inputs"]["actuator"],
            "thesis_fe_model": summary["inputs"].get("thesis_fe_model"),
        },
        "beam_fe": summary["beam_fe"],
        "mystran": summary["mystran"],
        "convergence": convergence,
        "comparison_table": summary["comparison_table"],
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "structure_summary.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )

    for name in FE_FIGURES:
        src = SOURCE_FIGURES / name
        if src.is_file():
            shutil.copy2(src, FIGURES_DIR / name)

    print(f"01-structure slice written to {RESULTS_DIR / 'structure_summary.json'}")


if __name__ == "__main__":
    main()