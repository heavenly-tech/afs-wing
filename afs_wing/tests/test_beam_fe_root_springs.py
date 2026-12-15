"""Root spring beam FE vs independent mpmath (50-digit, unclamped) reference."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.stages.section_properties import run_section_properties
from afs_wing.schema.boundary import RootSpringBoundary
from common import wing_runtime
from structure.beam_fe import STIFF_SPRING_CLAMP_RATIO, _root_spring_reference_stiffness, assemble_beam_fe, solve_beam_fe
from structure.independent_spring_reference import (
    RefSection,
    k_w_reference_from_sections,
    reference_first_mode_hz_unclamped,
    reference_modes_hz_unclamped,
    spring_sweep_ratios,
)

ROOT = Path(__file__).resolve().parents[2]
THESIS = ROOT / "wings" / "thesis.yaml"
_SEC = Path("/tmp/afs-wing-spring-test")
N_MATCH = 12


def _ref_sections() -> tuple[RefSection, ...]:
    sec = run_section_properties(load_wing_config(THESIS), {}, _SEC)
    return tuple(
        RefSection(
            s.y_start_m,
            s.y_end_m,
            s.ei_nm2,
            s.gj_nm2_rad,
            s.flexural_axis_x_m,
            s.rho_a_kg_m2,
        )
        for s in sec.strips
    )


_REF_SECTIONS = _ref_sections()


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
    assembled = assemble_beam_fe(n_elements=N_MATCH)
    return _root_spring_reference_stiffness(assembled["y_nodes"], wing_runtime.sections_or_default())


def _first_hz(n_elements: int = N_MATCH) -> float:
    return float(
        solve_beam_fe(n_elements=n_elements, n_modes=3, mass_formulation="consistent").modes[0].frequency_hz
    )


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


def _modes_hz(n_elements: int, *, n_modes: int = 4) -> list[float]:
    return [
        float(m.frequency_hz)
        for m in solve_beam_fe(n_elements=n_elements, n_modes=n_modes, mass_formulation="consistent").modes
    ]


@pytest.mark.parametrize("n_elements", [48, 96])
@pytest.mark.parametrize("ratio", spring_sweep_ratios())
def test_production_matches_independent_reference_modes(n_elements: int, ratio: float) -> None:
    assembled = assemble_beam_fe(n_elements=n_elements)
    k_w = k_w_reference_from_sections(assembled["y_nodes"], _REF_SECTIONS)
    k = ratio * k_w
    _activate_springs(k, k, 1.0)
    ref = reference_modes_hz_unclamped(
        n_elements=n_elements,
        kw=k,
        ks=k,
        kt_spring=1.0,
        sections=_REF_SECTIONS,
        n_modes=4,
    )
    reported = _modes_hz(n_elements)
    wing_runtime.clear()
    for got, expected in zip(reported, ref, strict=True):
        assert got == pytest.approx(expected, rel=1e-4)


@pytest.mark.parametrize("ratio", spring_sweep_ratios())
def test_production_matches_independent_reference_n12(ratio: float) -> None:
    assembled = assemble_beam_fe(n_elements=N_MATCH)
    k_w = k_w_reference_from_sections(assembled["y_nodes"], _REF_SECTIONS)
    k = ratio * k_w
    _activate_springs(k, k, 1.0)
    ref = reference_first_mode_hz_unclamped(
        n_elements=N_MATCH, kw=k, ks=k, kt_spring=1.0, sections=_REF_SECTIONS
    )
    reported = _first_hz(N_MATCH)
    wing_runtime.clear()
    assert reported == pytest.approx(ref, rel=1e-4)


@pytest.mark.parametrize("k", [1e6, 1e8, 1e9])
def test_moderate_kw_ks_converged_first_mode(k: float) -> None:
    _activate_springs(k, k, 1.0)
    reported = _first_hz(96)
    wing_runtime.clear()
    assert reported == pytest.approx(1.368, abs=0.01)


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


def test_kw_continuity_across_fifty_times_reference() -> None:
    k_w, _, _ = _activate_springs(1.0, 1.0, 1.0)
    k_below = 49.0 * k_w
    k_above = 51.0 * k_w
    _activate_springs(k_below, 100.0, 1.0)
    f_below = _first_hz()
    wing_runtime.clear()
    _activate_springs(k_above, 100.0, 1.0)
    f_above = _first_hz()
    wing_runtime.clear()
    assert f_below == pytest.approx(f_above, rel=1e-4)


def test_stiff_bending_soft_torsion_partial_clamp_plateau() -> None:
    k_w, k_s, _ = _activate_springs(1.0, 1.0, 1.0)
    wing_runtime.clear()
    huge_w = STIFF_SPRING_CLAMP_RATIO * k_w * 10.0
    huge_s = STIFF_SPRING_CLAMP_RATIO * k_s * 10.0
    _activate_springs(huge_w, huge_s, 1.0)
    reported = _first_hz()
    ref = reference_first_mode_hz_unclamped(
        n_elements=N_MATCH,
        kw=huge_w,
        ks=huge_s,
        kt_spring=1.0,
        sections=_REF_SECTIONS,
    )
    wing_runtime.clear()
    assert reported == pytest.approx(ref, rel=1e-4)


def test_torsion_stiffness_scales_sqrt_k() -> None:
    k_w, k_s, _ = _activate_springs(1.0, 1.0, 1.0)
    wing_runtime.clear()
    huge_w = STIFF_SPRING_CLAMP_RATIO * k_w * 10.0
    huge_s = STIFF_SPRING_CLAMP_RATIO * k_s * 10.0
    _activate_springs(huge_w, huge_s, 0.5)
    f_half = _first_hz()
    _activate_springs(huge_w, huge_s, 1.0)
    f_one = _first_hz()
    wing_runtime.clear()
    assert f_one == pytest.approx(f_half * math.sqrt(2.0), rel=0.02, abs=0.02)


def test_all_springs_stiff_matches_clamped_root() -> None:
    wing_runtime.clear()
    cfg = load_wing_config(THESIS)
    sec = run_section_properties(cfg, {}, _SEC)
    wing_runtime.activate_from_config(cfg, sec.strips)
    clamped_first = _first_hz(96)

    k_w, k_s, k_t = _activate_springs(1.0, 1.0, 1.0)
    wing_runtime.clear()
    huge = STIFF_SPRING_CLAMP_RATIO * max(k_w, k_s, k_t) * 10.0
    _activate_springs(huge, huge, huge)
    spring_first = _first_hz(96)
    wing_runtime.clear()
    assert spring_first == pytest.approx(clamped_first, rel=1e-4, abs=0.02)