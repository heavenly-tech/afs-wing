"""Root spring beam FE vs independent stiffness references (not ill-conditioned full eigh)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from scipy.linalg import eigh

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.stages.section_properties import run_section_properties
from afs_wing.schema.boundary import RootSpringBoundary
from common import wing_runtime
from structure.beam_fe import (
    ILL_CONDITIONED_SPRING_RATIO,
    STIFF_SPRING_CLAMP_RATIO,
    _root_spring_reference_stiffness,
    assemble_beam_fe,
    solve_beam_fe,
)

ROOT = Path(__file__).resolve().parents[2]
THESIS = ROOT / "wings" / "thesis.yaml"
_SEC = Path("/tmp/afs-wing-spring-test")
_CONVERGED_LARGE_KW_KS_HZ = 1.368


def _activate_springs(kw: float, ks: float, kt: float) -> tuple[float, float, float]:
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
    assembled = assemble_beam_fe(n_elements=96)
    return _root_spring_reference_stiffness(
        assembled["y_nodes"], wing_runtime.sections_or_default()
    )


def _first_hz() -> float:
    return float(solve_beam_fe(n_elements=96, n_modes=3, mass_formulation="consistent").modes[0].frequency_hz)


def _reference_partial_clamp_first_hz(k_theta: float) -> float:
    """Independent reference: clamp root w and w′, finite torsion spring on θ."""
    assembled = assemble_beam_fe(n_elements=96)
    k = assembled["K"].copy()
    m = assembled["M"]
    ndof = k.shape[0]
    k[2, 2] += k_theta
    free = np.array([i for i in range(ndof) if i >= 3 or i == 2], dtype=int)
    kf = k[np.ix_(free, free)]
    mf = m[np.ix_(free, free)]
    ev = eigh(kf, mf, eigvals_only=True)
    return math.sqrt(max(float(ev[0]), 0.0)) / (2.0 * math.pi)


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


@pytest.mark.parametrize("k", [1e6, 1e8, 1e9])
def test_moderate_kw_ks_converged_first_mode(k: float) -> None:
    _activate_springs(k, k, 1.0)
    reported = _first_hz()
    wing_runtime.clear()
    assert reported == pytest.approx(_CONVERGED_LARGE_KW_KS_HZ, abs=0.01)


def test_local_scale_spring_not_clamped_and_between_soft_and_clamped() -> None:
    k_w, k_s, k_t = _activate_springs(1.0, 1.0, 1.0)
    soft = _first_hz()
    wing_runtime.clear()

    _activate_springs(k_w, k_s, k_t)
    at_beam_scale = _first_hz()
    wing_runtime.clear()

    wing_runtime.clear()
    cfg = load_wing_config(THESIS)
    sec = run_section_properties(cfg, {}, _SEC)
    wing_runtime.activate_from_config(cfg, sec.strips)
    clamped = _first_hz()
    wing_runtime.clear()

    assert k_w < STIFF_SPRING_CLAMP_RATIO * k_w
    assert soft < at_beam_scale < clamped


def test_ill_conditioned_threshold_continuous() -> None:
    k_w, k_s, k_t = _activate_springs(1.0, 1.0, 1.0)
    below = (ILL_CONDITIONED_SPRING_RATIO - 1.0) * k_w
    above = (ILL_CONDITIONED_SPRING_RATIO + 1.0) * k_w
    assert below < STIFF_SPRING_CLAMP_RATIO * k_w

    _activate_springs(below, 100.0, 1.0)
    f_below = _first_hz()
    wing_runtime.clear()

    _activate_springs(above, 100.0, 1.0)
    f_above = _first_hz()
    wing_runtime.clear()

    assert f_below == pytest.approx(f_above, abs=0.05)


def test_ill_conditioned_above_matches_partial_clamp_reference() -> None:
    k_w, _, _ = _activate_springs(1.0, 1.0, 1.0)
    above = (ILL_CONDITIONED_SPRING_RATIO + 1.0) * k_w
    _activate_springs(above, above, 1.0)
    reported = _first_hz()
    ref = _reference_partial_clamp_first_hz(1.0)
    wing_runtime.clear()
    assert reported == pytest.approx(ref, abs=0.02)


def test_stiff_bending_soft_torsion_matches_independent_reference() -> None:
    _activate_springs(1e12, 1e12, 1.0)
    reported = _first_hz()
    ref = _reference_partial_clamp_first_hz(1.0)
    wing_runtime.clear()
    assert reported == pytest.approx(ref, abs=0.02)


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