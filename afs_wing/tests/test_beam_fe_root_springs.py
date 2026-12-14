"""Root spring eigenproblem vs full-system scipy.linalg.eigh (Kepler reference)."""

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
from structure.beam_fe import assemble_beam_fe, solve_beam_fe

ROOT = Path(__file__).resolve().parents[2]
THESIS = ROOT / "wings" / "thesis.yaml"
_SEC = Path("/tmp/afs-wing-spring-test")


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


def _kepler_direct_first_n_hz(kw: float, ks: float, kt: float, n: int) -> list[float]:
    """Full unreduced K + root diagonal springs; first n eigenvalues (Kepler perturb2)."""
    assembled = assemble_beam_fe(n_elements=96)
    k = assembled["K"].copy()
    k[0, 0] += kw
    k[1, 1] += ks
    k[2, 2] += kt
    m = assembled["M"]
    ev = eigh(k, m, eigvals_only=True)
    freqs = []
    for i in range(min(n, len(ev))):
        lam = max(0.0, float(ev[i]))
        freqs.append(math.sqrt(lam) / (2.0 * math.pi))
    return freqs


def _reported_first_n_hz(n: int) -> list[float]:
    return [float(m.frequency_hz) for m in solve_beam_fe(n_elements=96, n_modes=n, mass_formulation="consistent").modes]


@pytest.mark.parametrize(
    "kw,ks,kt,expected_first_hz",
    [
        (100.0, 100.0, 100.0, 1.51),
        (1e8, 1e8, 0.5, 0.97),
    ],
)
def test_soft_spring_first_mode_hz(kw: float, ks: float, kt: float, expected_first_hz: float) -> None:
    _activate_springs(kw, ks, kt)
    direct = _kepler_direct_first_n_hz(kw, ks, kt, 5)
    reported = _reported_first_n_hz(5)
    wing_runtime.clear()
    assert reported[0] == pytest.approx(direct[0], rel=1e-4, abs=0.01)
    assert reported[0] == pytest.approx(expected_first_hz, rel=0.05, abs=0.05)


@pytest.mark.parametrize(
    "kw,ks,kt",
    [
        (100.0, 100.0, 100.0),
        (1e8, 1e8, 0.5),
        (1e12, 1e12, 1.0),
        (1e12, 1e12, 1e6),
    ],
)
def test_spring_spectrum_matches_kepler_full_eigh(kw: float, ks: float, kt: float) -> None:
    _activate_springs(kw, ks, kt)
    n = 5
    direct = _kepler_direct_first_n_hz(kw, ks, kt, n)
    reported = _reported_first_n_hz(n)
    wing_runtime.clear()
    assert len(reported) == n
    for i in range(n):
        assert reported[i] == pytest.approx(direct[i], rel=1e-4, abs=0.02)