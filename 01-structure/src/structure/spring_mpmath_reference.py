"""High-precision reference for root-spring beam FE (independent of scipy beam_fe eigh path)."""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np
from mpmath import mp
from scipy.linalg import eigh

from common import wing_runtime
from structure.beam_fe import STIFF_SPRING_CLAMP_RATIO, _root_spring_reference_stiffness, assemble_beam_fe


def _mp_rayleigh_quotient(K: np.ndarray, M: np.ndarray, v: np.ndarray) -> float:
    """50-digit Rayleigh quotient λ = (vᵀ K v) / (vᵀ M v) for a physical mode shape."""
    mp.dps = 50
    n = len(v)
    num = mp.mpf(0)
    den = mp.mpf(0)
    for i in range(n):
        vi = mp.mpf(float(v[i]))
        for j in range(n):
            num += vi * mp.mpf(float(K[i, j])) * mp.mpf(float(v[j]))
        for j in range(n):
            den += vi * mp.mpf(float(M[i, j])) * mp.mpf(float(v[j]))
    if den == 0:
        raise ValueError("mpmath Rayleigh quotient: zero M-norm")
    return float(num / den)


def _apply_root_springs_boundary(
    K: np.ndarray,
    M: np.ndarray,
    y_nodes: np.ndarray,
    sections: Sequence,
    kw: float,
    ks: float,
    kt: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Mirror beam_fe root_springs / stiff-spring clamp (consistent mass path)."""
    ndof = K.shape[0]
    k_w_ref, k_slope_ref, k_theta_ref = _root_spring_reference_stiffness(y_nodes, sections)
    root_spring_clamp: set[int] = set()
    for dof, k_spring, k_ref in (
        (0, kw, k_w_ref),
        (1, ks, k_slope_ref),
        (2, kt, k_theta_ref),
    ):
        k_lim = max(float(k_ref), 1e-30)
        if k_spring >= STIFF_SPRING_CLAMP_RATIO * k_lim:
            root_spring_clamp.add(dof)
        else:
            K[dof, dof] += k_spring

    if root_spring_clamp == {0, 1, 2}:
        free = np.arange(3, ndof)
        return K[np.ix_(free, free)], M[np.ix_(free, free)]
    if root_spring_clamp:
        free = np.array(
            [i for i in range(ndof) if i >= 3 or i not in root_spring_clamp],
            dtype=int,
        )
        return K[np.ix_(free, free)], M[np.ix_(free, free)]
    return K, M


def reference_first_mode_hz(*, n_elements: int = 96, kw: float, ks: float, kt: float) -> float:
    """Independent reference: plain scipy eigh on the clamped pencil + mpmath Rayleigh quotient."""
    assembled = assemble_beam_fe(n_elements=n_elements)
    K = assembled["K"].copy()
    M = assembled["M"]
    sections = wing_runtime.sections_or_default()
    K_f, M_f = _apply_root_springs_boundary(
        K, M, assembled["y_nodes"], sections, float(kw), float(ks), float(kt)
    )
    evals, vecs = eigh(K_f, M_f)
    physical_idx = [i for i, lam in enumerate(evals) if lam >= -1e-12 * max(float(evals[-1]), 1e-30)]
    if not physical_idx:
        raise ValueError("reference eigh found no physical eigenvalues")
    i0 = min(physical_idx, key=lambda i: evals[i])
    lam = max(_mp_rayleigh_quotient(K_f, M_f, vecs[:, i0]), 0.0)
    return math.sqrt(lam) / (2.0 * math.pi)


def spring_stiffness_sweep_first_hz() -> list[tuple[float, float]]:
    """kw=ks=k, kt=1 N·m/rad — used for REPRODUCIBILITY.md table and tests."""
    ratios = [1e2, 1e3, 1e4, 1e5, 1e6, 1e7, 1e7 + 9e6, 1e8, 1e9, 1e10, 1e11, 1e12]
    k_w, _, _ = _root_spring_reference_stiffness(
        assemble_beam_fe(n_elements=96)["y_nodes"], wing_runtime.sections_or_default()
    )
    rows: list[tuple[float, float]] = []
    for ratio in ratios:
        k = ratio * k_w
        hz = reference_first_mode_hz(kw=k, ks=k, kt=1.0)
        rows.append((ratio, hz))
    return rows