"""Root spring beam FE vs independent stiffness references (not ill-conditioned full eigh)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.stages.section_properties import run_section_properties
from afs_wing.schema.boundary import RootSpringBoundary
from common import wing_runtime
from structure.beam_fe import solve_beam_fe

ROOT = Path(__file__).resolve().parents[2]
THESIS = ROOT / "wings" / "thesis.yaml"
_SEC = Path("/tmp/afs-wing-spring-test")
_CONVERGED_LARGE_KW_KS_HZ = 1.368


def _activate_springs(kw: float, ks: float, kt: float) -> None:
    cfg = load_wing_config(THESIS)
    cfg = cfg.model_copy(
        update={
            "boundary": RootSpringBoundary(
                type="root_springs",
                k_bending_transverse_nm=kw,
                k_bending_slope_nm_rad=ks,
                k_torsion_nm_rad=kt,
            )
        }
    )
    wing_runtime.clear()
    sec = run_section_properties(cfg, {}, _SEC)
    wing_runtime.activate_from_config(cfg, sec.strips)


def _first_hz() -> float:
    return float(solve_beam_fe(n_elements=96, n_modes=3, mass_formulation="consistent").modes[0].frequency_hz)


@pytest.mark.parametrize(
    "kw,ks,kt,expected_first_hz",
    [
        (100.0, 100.0, 100.0, 1.51),
        (1e8, 1e8, 0.5, 0.969),
    ],
)
def test_soft_spring_first_mode_hz(kw: float, ks: float, kt: float, expected_first_hz: float) -> None:
    _activate_springs(kw, ks, kt)
    reported = _first_hz()
    wing_runtime.clear()
    assert reported == pytest.approx(expected_first_hz, rel=0.05, abs=0.05)


@pytest.mark.parametrize("k", [1e6, 1e8, 1e9, 1e10, 1e11, 1e12])
def test_large_kw_ks_converged_first_mode(k: float) -> None:
    """kw=ks sweep plateaus at ~1.368 Hz once bending springs are treated as clamped."""
    _activate_springs(k, k, 1.0)
    reported = _first_hz()
    wing_runtime.clear()
    assert reported == pytest.approx(_CONVERGED_LARGE_KW_KS_HZ, abs=0.01)


def test_stiff_bending_soft_torsion_matches_converged() -> None:
    _activate_springs(1e12, 1e12, 1.0)
    reported = _first_hz()
    wing_runtime.clear()
    assert reported == pytest.approx(_CONVERGED_LARGE_KW_KS_HZ, abs=0.01)


def test_torsion_stiffness_scales_sqrt_k() -> None:
    _activate_springs(1e12, 1e12, 0.5)
    f_half = _first_hz()
    _activate_springs(1e12, 1e12, 1.0)
    f_one = _first_hz()
    wing_runtime.clear()
    assert f_one == pytest.approx(f_half * math.sqrt(2.0), rel=0.02, abs=0.02)


def test_all_springs_stiff_matches_clamped_root() -> None:
    wing_runtime.clear()
    cfg = load_wing_config(THESIS)
    sec = run_section_properties(cfg, {}, _SEC)
    wing_runtime.activate_from_config(cfg, sec.strips)
    clamped_first = _first_hz()

    _activate_springs(1e12, 1e12, 1e12)
    spring_first = _first_hz()
    wing_runtime.clear()
    assert spring_first == pytest.approx(clamped_first, rel=1e-4, abs=0.02)