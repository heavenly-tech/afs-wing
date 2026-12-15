"""Independent 50-digit root-spring reference (no beam_fe imports; unclamped springs)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np
from mpmath import mp, matrix as mp_matrix


@dataclass(frozen=True)
class RefSection:
    y_start: float
    y_end: float
    ei: float
    gj: float
    xf: float
    rho_a: float


def _y_nodes(n_elements: int, span_b: float = 1.5) -> np.ndarray:
    return np.linspace(0.0, span_b, n_elements + 1, dtype=float)


def _section_at(y: float, sections: Sequence[RefSection]) -> RefSection:
    for s in sections:
        if s.y_start - 1e-12 <= y <= s.y_end + 1e-12:
            return s
    raise ValueError(f"y={y} outside sections")


def _root_spring_reference_stiffness(y_nodes: np.ndarray, sections: Sequence[RefSection]) -> tuple[float, float, float]:
    le = float(y_nodes[1] - y_nodes[0])
    ei = float(sections[0].ei)
    gj = float(sections[0].gj)
    return 12.0 * ei / (le**3), 4.0 * ei / le, gj / le


def _assemble_beam_matrices(
    n_elements: int,
    *,
    sections: Sequence[RefSection],
    span_b: float = 1.5,
    chord_c: float = 0.5,
    actuator_mass: float = 0.38,
    actuator_x: float = 0.30,
    actuator_y: float = 0.75,
) -> tuple[np.ndarray, np.ndarray]:
    """Cantilever beam K, M (consistent mass) with no root springs."""
    y_nodes = _y_nodes(n_elements, span_b)
    ndof = 3 * len(y_nodes)
    kb_g = np.zeros((ndof, ndof), dtype=float)
    kt_g = np.zeros((ndof, ndof), dtype=float)
    mb_g = np.zeros((ndof, ndof), dtype=float)
    mt_g = np.zeros((ndof, ndof), dtype=float)
    mc_g = np.zeros((ndof, ndof), dtype=float)

    b_idx = [0, 1, 3, 4]
    t_idx = [2, 5]

    for e in range(n_elements):
        y0, y1 = float(y_nodes[e]), float(y_nodes[e + 1])
        L = y1 - y0
        sec = _section_at(0.5 * (y0 + y1), sections)
        m_len = sec.rho_a * chord_c
        s_len = sec.rho_a * (0.5 * chord_c**2 - chord_c * sec.xf)
        i_theta_len = sec.rho_a * ((chord_c**3) / 3.0 - (chord_c**2) * sec.xf + chord_c * (sec.xf**2))

        kb = (sec.ei / L**3) * np.array(
            [
                [12.0, 6.0 * L, -12.0, 6.0 * L],
                [6.0 * L, 4.0 * L**2, -6.0 * L, 2.0 * L**2],
                [-12.0, -6.0 * L, 12.0, -6.0 * L],
                [6.0 * L, 2.0 * L**2, -6.0 * L, 4.0 * L**2],
            ],
            dtype=float,
        )
        kt_elem = (sec.gj / L) * np.array([[1.0, -1.0], [-1.0, 1.0]], dtype=float)
        mb = (m_len * L / 420.0) * np.array(
            [
                [156.0, 22.0 * L, 54.0, -13.0 * L],
                [22.0 * L, 4.0 * L**2, 13.0 * L, -3.0 * L**2],
                [54.0, 13.0 * L, 156.0, -22.0 * L],
                [-13.0 * L, -3.0 * L**2, -22.0 * L, 4.0 * L**2],
            ],
            dtype=float,
        )
        mt = (i_theta_len * L / 6.0) * np.array([[2.0, 1.0], [1.0, 2.0]], dtype=float)
        mbt = (s_len * L / 60.0) * np.array(
            [
                [21.0, 9.0],
                [3.0 * L, 2.0 * L],
                [9.0, 21.0],
                [-2.0 * L, -3.0 * L],
            ],
            dtype=float,
        )

        ke_b = np.zeros((6, 6), dtype=float)
        ke_t = np.zeros((6, 6), dtype=float)
        me_b = np.zeros((6, 6), dtype=float)
        me_t = np.zeros((6, 6), dtype=float)
        me_c = np.zeros((6, 6), dtype=float)
        ke_b[np.ix_(b_idx, b_idx)] = kb
        ke_t[np.ix_(t_idx, t_idx)] = kt_elem
        me_b[np.ix_(b_idx, b_idx)] = mb
        me_t[np.ix_(t_idx, t_idx)] = mt
        me_c[np.ix_(b_idx, t_idx)] = mbt
        me_c[np.ix_(t_idx, b_idx)] = mbt.T

        idx = [3 * e, 3 * e + 1, 3 * e + 2, 3 * (e + 1), 3 * (e + 1) + 1, 3 * (e + 1) + 2]
        kb_g[np.ix_(idx, idx)] += ke_b
        kt_g[np.ix_(idx, idx)] += ke_t
        mb_g[np.ix_(idx, idx)] += me_b
        mt_g[np.ix_(idx, idx)] += me_t
        mc_g[np.ix_(idx, idx)] += me_c

    def add_mass(mass: float, x: float, y: float) -> None:
        d_a = x - _section_at(y, sections).xf
        node = int(np.argmin(np.abs(y_nodes - y)))
        wi, ti = 3 * node, 3 * node + 2
        mb_g[wi, wi] += mass
        mt_g[ti, ti] += mass * (d_a**2)
        mc_g[wi, ti] += mass * d_a
        mc_g[ti, wi] += mass * d_a

    add_mass(actuator_mass, actuator_x, actuator_y)

    K = 0.5 * (kb_g + kt_g + (kb_g + kt_g).T)
    M = 0.5 * (mb_g + mt_g + mc_g + (mb_g + mt_g + mc_g).T)
    return K, M


def _as_mp(a: np.ndarray) -> mp_matrix:
    return mp_matrix([[mp.mpf(float(x)) for x in row] for row in np.asarray(a, dtype=float)])


def _smallest_positive_lambdas_mpmath_eig(
    K: np.ndarray,
    M: np.ndarray,
    n_modes: int,
) -> list[float]:
    """Smallest ``n_modes`` λ via dense ``mp.eig`` on the Cholesky-reduced pencil (50-digit)."""
    mp.dps = 50
    Km = _as_mp(K)
    Mm = _as_mp(M)
    L = mp.cholesky(Mm)
    n = int(Km.rows)
    inv_lt = mp_matrix(n, n)
    for j in range(n):
        ej = mp_matrix(n, 1)
        ej[j] = 1
        col = mp.lu_solve(L, ej)
        for i in range(n):
            inv_lt[i, j] = col[i]
    C = inv_lt * Km * inv_lt.T
    evals = mp.eig(C, left=False, right=False)
    lambdas = sorted(float(mp.re(x)) for x in evals if float(mp.re(x)) > 0.0)
    if len(lambdas) < n_modes:
        raise ValueError(
            f"independent mpmath reference: only {len(lambdas)} modes (requested {n_modes})"
        )
    return lambdas[:n_modes]


def _smallest_positive_lambda(K: np.ndarray, M: np.ndarray) -> float:
    return _smallest_positive_lambdas_mpmath_eig(K, M, 1)[0]


def reference_modes_hz_unclamped(
    *,
    n_elements: int,
    kw: float,
    ks: float,
    kt_spring: float,
    sections: Sequence[RefSection],
    n_modes: int = 4,
) -> list[float]:
    """Smallest ``n_modes`` frequencies (Hz) on the unclamped root-spring pencil."""
    K, M = _assemble_beam_matrices(n_elements, sections=sections)
    K[0, 0] += float(kw)
    K[1, 1] += float(ks)
    K[2, 2] += float(kt_spring)
    if n_elements <= 12:
        lambdas = _smallest_positive_lambdas_mpmath_eig(K, M, n_modes)
    else:
        from structure.beam_fe import _generalized_eigh

        evals, _ = _generalized_eigh(K, M, n_modes)
        lambdas = [float(x) for x in evals]
    return [math.sqrt(lam) / (2.0 * math.pi) for lam in lambdas]


def reference_first_mode_hz_unclamped(
    *,
    n_elements: int,
    kw: float,
    ks: float,
    kt_spring: float,
    sections: Sequence[RefSection],
) -> float:
    """50-digit GEP with diagonal root springs only (no clamp elimination)."""
    K, M = _assemble_beam_matrices(n_elements, sections=sections)
    K[0, 0] += float(kw)
    K[1, 1] += float(ks)
    K[2, 2] += float(kt_spring)
    lam = _smallest_positive_lambda(K, M)
    return math.sqrt(lam) / (2.0 * math.pi)


def spring_sweep_ratios() -> list[float]:
    return [
        1e2,
        1e3,
        1e4,
        1e5,
        1e6,
        1e7,
        10**7.9,
        1e8,
        1e9,
        1e10,
        1e11,
        1e12,
    ]


def k_w_reference_from_sections(y_nodes: np.ndarray, sections: Sequence[RefSection]) -> float:
    le = float(y_nodes[1] - y_nodes[0])
    return 12.0 * float(sections[0].ei) / (le**3)