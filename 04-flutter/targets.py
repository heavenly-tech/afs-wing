#!/usr/bin/env python3
"""Stage 03 thesis flutter targets (not reproduced yet)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.thesis_data import STAGE02_AERO_TARGETS, STAGE03_FLUTTER_TARGETS

from common.output_paths import stage_results_dir

STAGE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = stage_results_dir(STAGE_DIR)


def get_targets() -> dict:
    """Return Stage 03 flutter thesis targets (not reproduced yet)."""
    freq_hz = STAGE03_FLUTTER_TARGETS["open_loop_flutter_freq_hz"]
    return {
        "stage": "04-flutter",
        "status": "not_reproduced",
        "thesis_reference_only": True,
        "thesis_reference": STAGE03_FLUTTER_TARGETS,
        "targets": STAGE03_FLUTTER_TARGETS,
        "sweep": {
            "u_min_ms": STAGE02_AERO_TARGETS["u_min_ms"],
            "u_step_ms": STAGE02_AERO_TARGETS["u_step_ms"],
            "u_max_ms": STAGE02_AERO_TARGETS["u_max_ms"],
            "page_ref": STAGE02_AERO_TARGETS["page_ref"],
        },
        "derived_checks": {
            "period_from_thesis_freq_s": 1.0 / freq_hz,
        },
    }


def write_targets(out_path: Path | None = None) -> dict:
    """Write Stage 03 targets JSON for the Typst stub report."""
    payload = get_targets()
    target_path = out_path or (RESULTS_DIR / "targets.json")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    write_targets()
    print(f"Stage 04-flutter targets written to {RESULTS_DIR / 'targets.json'}")
