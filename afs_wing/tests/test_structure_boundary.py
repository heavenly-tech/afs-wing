"""Point masses and root springs affect structural frequencies."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.stages.section_properties import run_section_properties
from afs_wing.schema.boundary import RootSpringBoundary
from afs_wing.schema.wing import PointMass, WingConfig
from common import wing_runtime
from structure.beam_fe import solve_beam_fe

ROOT = Path(__file__).resolve().parents[2]
FAKE = ROOT / "tests" / "fixtures" / "wings" / "fake_test.yaml"


def _activate_base() -> WingConfig:
    cfg = load_wing_config(FAKE)
    sec = run_section_properties(cfg, {}, Path("/tmp/afs-wing-sec"))
    wing_runtime.activate_from_config(cfg, sec.strips)
    return cfg


def test_tip_point_mass_lowers_frequency() -> None:
    _activate_base()
    f0 = min(m.frequency_hz for m in solve_beam_fe(n_elements=6, n_modes=6, mass_formulation="consistent").modes)
    wing_runtime.clear()
    cfg = load_wing_config(FAKE)
    cfg = cfg.model_copy(
        update={
            "point_masses": [
                PointMass(mass_kg=1.0, x_m=0.03, y_m=0.3, label="tip_test"),
            ]
        }
    )
    sec = run_section_properties(cfg, {}, Path("/tmp/afs-wing-sec2"))
    wing_runtime.activate_from_config(cfg, sec.strips)
    f1 = min(m.frequency_hz for m in solve_beam_fe(n_elements=6, n_modes=6, mass_formulation="consistent").modes)
    wing_runtime.clear()
    assert f1 < f0


@pytest.mark.parametrize("stiffness", [1e6, 1e12])
def test_root_spring_stiffness_bracket(stiffness: float) -> None:
    cfg = load_wing_config(FAKE)
    sec0 = run_section_properties(cfg, {}, Path("/tmp/afs-wing-sec-clamped"))
    wing_runtime.activate_from_config(cfg, sec0.strips)
    f_clamped = min(
        m.frequency_hz for m in solve_beam_fe(n_elements=6, n_modes=6, mass_formulation="consistent").modes
    )
    wing_runtime.clear()
    cfg = cfg.model_copy(
        update={
            "boundary": RootSpringBoundary(
                type="root_springs",
                k_bending_transverse_nm=stiffness,
                k_bending_slope_nm_rad=stiffness,
                k_torsion_nm_rad=stiffness,
            )
        }
    )
    sec = run_section_properties(cfg, {}, Path("/tmp/afs-wing-sec3"))
    wing_runtime.activate_from_config(cfg, sec.strips)
    f_spring = min(
        m.frequency_hz for m in solve_beam_fe(n_elements=6, n_modes=6, mass_formulation="consistent").modes
    )
    wing_runtime.clear()
    if stiffness >= 1e12:
        assert math.isclose(f_spring, f_clamped, rel_tol=1e-2)
    else:
        assert f_spring < f_clamped