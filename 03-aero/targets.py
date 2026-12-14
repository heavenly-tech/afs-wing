#!/usr/bin/env python3
"""Stage 02 thesis targets and parameter summary (not reproduced yet)."""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.thesis_data import (
    PRINTED_MATRICES,
    STAGE02_AERO_TARGETS,
    WING_GEOMETRY,
    WING_SECTIONS,
)

from common.output_paths import stage_results_dir

STAGE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = stage_results_dir(STAGE_DIR)


def get_targets() -> dict:
    """Return Stage 02 aerodynamic thesis targets and derived geometric factors."""
    c = WING_GEOMETRY["chord_c"]
    g = STAGE02_AERO_TARGETS["g_chord_fraction"]

    # Control-surface effectiveness ratios from thesis p.8 (evaluated at g = 0.30)
    a2_over_a1 = (math.acos(1.0 - 2.0 * g) + 2.0 * math.sqrt(g * (1.0 - g))) / math.pi
    b2_over_a1 = -((1.0 - g) * math.sqrt(g * (1.0 - g))) / math.pi

    section_eccentricities = [
        {
            "section": s.name,
            "y_start_m": s.y_start,
            "y_end_m": s.y_end,
            "xf_m": s.xf,
            "e_ratio": s.xf / c - 0.25,
            "page_ref": s.page_ref,
        }
        for s in WING_SECTIONS
    ]

    return {
        "stage": "03-aero",
        "status": "not_reproduced",
        "targets": STAGE02_AERO_TARGETS,
        "geometry": {
            "span_b_m": WING_GEOMETRY["span_b"],
            "chord_c_m": c,
            "x_ac_m": WING_GEOMETRY["x_ac"],
            "ysr_m": WING_GEOMETRY["ysr"],
            "yst_m": WING_GEOMETRY["yst"],
            "xs_m": WING_GEOMETRY["xs"],
            "g_chord_fraction": g,
            "page_ref": WING_GEOMETRY["page_ref"],
        },
        "computed_constants": {
            "a_max_rad_inv": STAGE02_AERO_TARGETS["a_max_rad_inv"],
            "a2_over_a1_at_g": a2_over_a1,
            "b2_over_a1_at_g": b2_over_a1,
            "section_eccentricities": section_eccentricities,
        },
        "printed_matrix_targets_p24": {
            "K_aero_coeff_top_right": PRINTED_MATRICES["K_aero_coeff"][0][2:],
            "C_aero_coeff_top_left": PRINTED_MATRICES["C_aero_coeff"][0][:2],
            "g_ctrl_U1": PRINTED_MATRICES["g_ctrl_U1"],
            "h_gust_U1": PRINTED_MATRICES["h_gust_U1"],
            "page_ref": PRINTED_MATRICES["page_ref"],
        },
    }


def write_targets(out_path: Path | None = None) -> dict:
    """Write Stage 02 targets JSON for the Typst stub report."""
    payload = get_targets()
    target_path = out_path or (RESULTS_DIR / "targets.json")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    write_targets()
    print(f"Stage 03-aero targets written to {RESULTS_DIR / 'targets.json'}")
