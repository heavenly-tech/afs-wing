#!/usr/bin/env python3
"""Stage 04 thesis control targets (not reproduced yet)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.thesis_data import STAGE03_FLUTTER_TARGETS, STAGE04_CONTROL_TARGETS

from common.output_paths import stage_results_dir

STAGE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = stage_results_dir(STAGE_DIR)


def get_targets() -> dict:
    """Return Stage 04 control thesis targets and derived reference speeds."""
    u_f_thesis = STAGE03_FLUTTER_TARGETS["open_loop_flutter_speed_ms"]
    ssm_pct = STAGE04_CONTROL_TARGETS["ssm_speed_percent_flutter"]
    asm_delta_u = STAGE04_CONTROL_TARGETS["asm_speed_below_flutter_ms"]

    return {
        "stage": "05-control",
        "status": "not_reproduced",
        "targets": STAGE04_CONTROL_TARGETS,
        "derived_from_thesis_flutter_target": {
            "thesis_open_loop_flutter_ms": u_f_thesis,
            "ssm_test_airspeed_ms": u_f_thesis * (ssm_pct / 100.0),
            "asm_test_airspeed_ms": u_f_thesis - asm_delta_u,
            "note": (
                f"Derived from the thesis open-loop flutter comparison value "
                f"({u_f_thesis} m/s, {STAGE03_FLUTTER_TARGETS['open_loop_flutter_speed_ref']}) "
                "for reference only; Stage 04 baseline simulations will use the "
                "Stage 03 M_rebuilt flutter speed."
            ),
        },
    }


def write_targets(out_path: Path | None = None) -> dict:
    """Write Stage 04 targets JSON for the Typst stub report."""
    payload = get_targets()
    target_path = out_path or (RESULTS_DIR / "targets.json")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    write_targets()
    print(f"Stage 05-control targets written to {RESULTS_DIR / 'targets.json'}")
