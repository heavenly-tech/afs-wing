"""Root spring eigenproblem vs direct scipy.linalg.eigh on assembled matrices."""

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
from structure.beam_fe import _elastic_eigen_indices, assemble_beam_fe, solve_beam_fe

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


def _direct_first_n_hz(kw: float, ks: float, kt: float, n: int) -> list[float]:
    assembled = assemble_beam_fe(n_elements=96)
    k = assembled["K"].copy()
    m = assembled["M"]
    ndof = k.shape[0]
    wing_diag = np.diag(k[3:ndof, 3:ndof])
    wing_k_scale = float(np.median(wing_diag[wing_diag > 0.0]))
    free_parts: list[int] = []
    for j, k_s in enumerate((kw, ks, kt)):
        if k_s >= 100.0 * wing_k_scale:
            continue
        k[j, j] += k_s
        free_parts.append(j)
    free_parts.extend(range(3, ndof))
    free = np.array(free_parts, dtype=int)
    k_f = k[np.ix_(free, free)]
    m_f = m[np.ix_(free, free)]
    ev = eigh(k_f, m_f, eigvals_only=True)
    mode_indices = _elastic_eigen_indices(ev, n)
    freqs = [math.sqrt(float(ev[i])) / (2.0 * math.pi) for i in mode_indices[:n]]
    return freqs


def _reported_first_n_hz(n: int) -> list[float]:
    return [float(m.frequency_hz) for m in solve_beam_fe(n_elements=96, n_modes=n, mass_formulation="consistent").modes]


@pytest.mark.parametrize(
    "kw,ks,kt",
    [
        (100.0, 100.0, 100.0),
        (1e8, 1e8, 0.5),
        (1e12, 1e12, 1.0),
        (1e12, 1e12, 1e6),
    ],
)
def test_soft_spring_spectrum_matches_direct_eigh(kw: float, ks: float, kt: float) -> None:
    _activate_springs(kw, ks, kt)
    n = 5
    direct = _direct_first_n_hz(kw, ks, kt, n)
    reported = _reported_first_n_hz(n)
    wing_runtime.clear()
    assert len(reported) == n
    for i in range(n):
        assert reported[i] == pytest.approx(direct[i], rel=1e-4, abs=0.02)