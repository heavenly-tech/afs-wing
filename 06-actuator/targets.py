#!/usr/bin/env python3
"""Stage 05 thesis actuator targets and Table 3 kinematic check (not reproduced yet)."""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.thesis_data import ACTUATOR_MASS_POINT, STAGE05_ACTUATOR_TARGETS

from common.output_paths import stage_results_dir

STAGE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = stage_results_dir(STAGE_DIR)


def get_targets() -> dict:
    """Return Stage 05 actuator reference values and computed kinematic baseline check."""
    a_t = STAGE05_ACTUATOR_TARGETS["a_t_max_mm"]
    b_t = STAGE05_ACTUATOR_TARGETS["b_t_mm"]
    delta_tab = STAGE05_ACTUATOR_TARGETS["delta_max_deg"]

    delta_computed_deg = math.degrees(math.atan(a_t / b_t))
    delta_diff_deg = delta_computed_deg - delta_tab
    delta_diff_pct = 100.0 * (delta_computed_deg - delta_tab) / delta_tab
    b_t_for_tabulated_delta_mm = a_t / math.tan(math.radians(delta_tab))
    a_t_for_tabulated_delta_mm = b_t * math.tan(math.radians(delta_tab))

    return {
        "stage": "06-actuator",
        "status": "not_reproduced",
        "targets": STAGE05_ACTUATOR_TARGETS,
        "actuator_location": ACTUATOR_MASS_POINT,
        "kinematic_consistency_check": {
            "formula": "delta = arctan(a_t / b_t)",
            "a_t_max_mm": a_t,
            "b_t_mm": b_t,
            "baseline_delta_max_deg": delta_computed_deg,
            "tabulated_delta_max_deg": delta_tab,
            "computed_delta_max_deg": delta_computed_deg,
            "discrepancy_deg": delta_diff_deg,
            "discrepancy_pct": delta_diff_pct,
            "b_t_required_for_tabulated_delta_mm": b_t_for_tabulated_delta_mm,
            "a_t_required_for_tabulated_delta_mm": a_t_for_tabulated_delta_mm,
            "is_consistent": abs(delta_diff_deg) < 0.1,
            "baseline_policy": (
                f"Stage 06 uses the computed {delta_computed_deg:.1f} deg (arctan(a_t / b_t)) "
                f"as the RR / rebuilt structural baseline; the thesis Table 3 value "
                f"({delta_tab} deg, p.11) is kept as a thesis comparison value only."
            ),
            "inconsistency_note": (
                f"Thesis Table 3 (p.11) lists a_t,max = +/-{a_t} mm, b_t = {b_t} mm, "
                f"and delta_max = +/-{delta_tab} deg, but from right-triangle horn kinematics "
                f"delta = arctan(a_t / b_t) = {delta_computed_deg:.1f} deg rather "
                f"than {delta_tab} deg (achieving {delta_tab} deg at a_t = {a_t} mm requires "
                f"b_t = {b_t_for_tabulated_delta_mm:.3f} mm). "
                f"Stage 05 adopts {delta_computed_deg:.1f} deg as baseline and keeps "
                f"{delta_tab} deg as the thesis comparison value."
            ),
        },
    }


def write_targets(out_path: Path | None = None) -> dict:
    """Write Stage 05 targets JSON for the Typst stub report."""
    payload = get_targets()
    target_path = out_path or (RESULTS_DIR / "targets.json")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    write_targets()
    print(f"Stage 06-actuator targets written to {RESULTS_DIR / 'targets.json'}")
