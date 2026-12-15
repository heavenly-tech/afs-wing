"""1-D finite-element beam model for coupled bending-torsion modal analysis.

Implements a cantilever Euler-Bernoulli bending (Hermite cubic, DOFs w, dw/dy)
plus St-Venant torsion (linear, DOF theta) beam along span y in [0, b], with
piecewise-constant section properties (EI, GJ, xf, rhoA) and inertial
bending-torsion coupling matching thesis Eq. 4-7:
    z(x, y, t) = w(y, t) + (x - x_f) * theta(y, t)

Supports both consistent mass matrices (primary converged reference) and
lumped nodal mass matrices (for direct cross-verification with MYSTRAN CONM2).
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import math
import warnings
from typing import Literal, Sequence

logger = logging.getLogger(__name__)

# Treat a root spring as numerically clamped when k_spring >= STIFF_SPRING_CLAMP_RATIO × the
# local beam scale (12 EI/le³, 4 EI/le, or GJ/le at the root element). Springs near 1× that
# scale are physical; only extreme ratios (≈1e6–1e9× and above) ill-condition the pencil,
# as in the kw=ks sweep past ~1e10 Hz before the asymptotic ~1.368 Hz plateau.
STIFF_SPRING_CLAMP_RATIO = 1e8

import numpy as np
from scipy.linalg import cholesky, eigh, solve_triangular

from common import wing_runtime
from common.mode_labeling import count_interior_sign_changes, relabel_modes_by_shape
from common.thesis_data import (
    ACTUATOR_MASS_POINT,
    WING_GEOMETRY,
    WING_SECTIONS,
    WingSection,
)


def _resolve_fe_kwargs(
    *,
    sections: Sequence[WingSection] | None,
    span_b: float | None,
    chord_c: float | None,
    actuator_mass: float | None,
    actuator_x: float | None,
    actuator_y: float | None,
) -> tuple[Sequence[WingSection], float, float, float, float, float]:
    geom = wing_runtime.geometry_or_default()
    act = wing_runtime.actuator_or_default()
    sec = wing_runtime.sections_or_default() if sections is None else sections
    return (
        sec,
        float(span_b if span_b is not None else geom["span_b"]),
        float(chord_c if chord_c is not None else geom["chord_c"]),
        float(actuator_mass if actuator_mass is not None else act["mass_kg"]),
        float(actuator_x if actuator_x is not None else act["x_m"]),
        float(actuator_y if actuator_y is not None else act["y_m"]),
    )


def validate_beam_mesh_nodes(
    n_elements: int,
    *,
    sections: Sequence[WingSection] | None = None,
    span_b: float | None = None,
    actuator_y: float | None = None,
    point_mass_ys: Sequence[float] | None = None,
) -> np.ndarray:
    """Return y_nodes if section boundaries and concentrated mass y are mesh nodes."""
    sec, b, _c, _m, _x, ay = _resolve_fe_kwargs(
        sections=sections,
        span_b=span_b,
        chord_c=None,
        actuator_mass=None,
        actuator_x=None,
        actuator_y=actuator_y,
    )
    pys = list(point_mass_ys or ())
    for pm in wing_runtime.point_masses_or_default():
        pys.append(pm.y_m)
    n_sec = len(sec)
    if n_elements < n_sec or n_elements % n_sec != 0:
        raise ValueError(
            f"n_elements must be a positive multiple of the section count ({n_sec}) "
            "so every section boundary is a mesh node"
        )
    y_nodes = np.linspace(0.0, b, n_elements + 1)
    for s in sec:
        if not np.any(np.isclose(y_nodes, s.y_start, atol=1e-12)):
            raise ValueError(f"Section boundary y={s.y_start} is not a mesh node")
        if not np.any(np.isclose(y_nodes, s.y_end, atol=1e-12)):
            raise ValueError(f"Section boundary y={s.y_end} is not a mesh node")
    if actuator_y is not None and ay > 0.0 and not np.any(np.isclose(y_nodes, ay, atol=1e-12)):
        raise ValueError(f"Actuator y={ay} is not a mesh node")
    for y in pys:
        if y > 0.0 and not np.any(np.isclose(y_nodes, y, atol=1e-12)):
            raise ValueError(f"Point mass y={y} is not a mesh node")
    return y_nodes

MassFormulation = Literal["consistent", "lumped"]


@dataclass(frozen=True)
class BeamFEMode:
    """Single eigenmode of the 1-D beam finite-element model."""

    mode_index: int              # 1-based ascending frequency index
    frequency_hz: float
    omega_rad_s: float
    w: np.ndarray                # bending deflection at flexural axis, shape (n_nodes,)
    dw_dy: np.ndarray            # bending slope dw/dy, shape (n_nodes,)
    theta: np.ndarray            # twist angle (rad), shape (n_nodes,)
    se_bending_fraction: float   # U_b / (U_b + U_t)
    ke_bending_fraction: float   # T_bb / (T_bb + T_tt) (diagonal KE parts)
    dominant_type: str           # "bending" or "torsion"
    character: str               # "bending", "torsion", or "coupled"
    mode_label: str              # e.g. "1st torsion", "1st bending", ...
    w_interior_nodes: int        # sign changes of w(y) for y > 0
    theta_interior_nodes: int    # sign changes of theta(y) for y > 0


@dataclass(frozen=True)
class BeamFEResult:
    """Complete result from the 1-D beam FE eigensolver."""

    n_elements: int
    mass_formulation: MassFormulation
    y_nodes: np.ndarray
    modes: tuple[BeamFEMode, ...]

    @property
    def frequencies_hz(self) -> np.ndarray:
        return np.array([m.frequency_hz for m in self.modes], dtype=float)

    def mode_by_label(self, label: str) -> BeamFEMode:
        for mode in self.modes:
            if mode.mode_label == label:
                return mode
        raise KeyError(f"Mode label {label!r} not found in {[m.mode_label for m in self.modes]}")


def _hermite_shape_functions(xi: float, length: float) -> np.ndarray:
    """Hermite cubic shape functions for [w1, w1', w2, w2'] at xi in [0, 1]."""
    return np.array(
        [
            1.0 - 3.0 * xi**2 + 2.0 * xi**3,
            length * (xi - 2.0 * xi**2 + xi**3),
            3.0 * xi**2 - 2.0 * xi**3,
            length * (-(xi**2) + xi**3),
        ],
        dtype=float,
    )


def _linear_shape_functions(xi: float) -> np.ndarray:
    """Linear shape functions for [theta1, theta2] at xi in [0, 1]."""
    return np.array([1.0 - xi, xi], dtype=float)


def _section_for_midpoint(y_mid: float, sections: Sequence[WingSection]) -> WingSection:
    for sec in sections:
        if sec.y_start - 1e-12 <= y_mid <= sec.y_end + 1e-12:
            return sec
    raise ValueError(f"Element midpoint y={y_mid} does not lie in any section")


def _element_stiffness(length: float, ei: float, gj: float) -> tuple[np.ndarray, np.ndarray]:
    """Return 6x6 bending and torsion element stiffness matrices for [w1,w1',th1,w2,w2',th2]."""
    b_idx = [0, 1, 3, 4]
    t_idx = [2, 5]
    L = length

    kb = (ei / L**3) * np.array(
        [
            [12.0, 6.0 * L, -12.0, 6.0 * L],
            [6.0 * L, 4.0 * L**2, -6.0 * L, 2.0 * L**2],
            [-12.0, -6.0 * L, 12.0, -6.0 * L],
            [6.0 * L, 2.0 * L**2, -6.0 * L, 4.0 * L**2],
        ],
        dtype=float,
    )
    kt = (gj / L) * np.array([[1.0, -1.0], [-1.0, 1.0]], dtype=float)

    ke_b = np.zeros((6, 6), dtype=float)
    ke_t = np.zeros((6, 6), dtype=float)
    ke_b[np.ix_(b_idx, b_idx)] = kb
    ke_t[np.ix_(t_idx, t_idx)] = kt
    return ke_b, ke_t


def _element_mass(
    length: float,
    m_per_len: float,
    s_per_len: float,
    i_theta_per_len: float,
    mass_formulation: MassFormulation,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return 6x6 bending, torsion, and coupling mass matrices for one element."""
    b_idx = [0, 1, 3, 4]
    t_idx = [2, 5]
    L = length

    me_b = np.zeros((6, 6), dtype=float)
    me_t = np.zeros((6, 6), dtype=float)
    me_c = np.zeros((6, 6), dtype=float)

    if mass_formulation == "consistent":
        mb = (m_per_len * L / 420.0) * np.array(
            [
                [156.0, 22.0 * L, 54.0, -13.0 * L],
                [22.0 * L, 4.0 * L**2, 13.0 * L, -3.0 * L**2],
                [54.0, 13.0 * L, 156.0, -22.0 * L],
                [-13.0 * L, -3.0 * L**2, -22.0 * L, 4.0 * L**2],
            ],
            dtype=float,
        )
        mt = (i_theta_per_len * L / 6.0) * np.array([[2.0, 1.0], [1.0, 2.0]], dtype=float)
        # Exact integral int_0^L N_b(y) N_t(y)^T dy
        mbt = (s_per_len * L / 60.0) * np.array(
            [
                [21.0, 9.0],
                [3.0 * L, 2.0 * L],
                [9.0, 21.0],
                [-2.0 * L, -3.0 * L],
            ],
            dtype=float,
        )
        me_b[np.ix_(b_idx, b_idx)] = mb
        me_t[np.ix_(t_idx, t_idx)] = mt
        me_c[np.ix_(b_idx, t_idx)] = mbt
        me_c[np.ix_(t_idx, b_idx)] = mbt.T
    elif mass_formulation == "lumped":
        # Half-element translational mass, torsional inertia, and static-moment
        # coupling lumped at each end node (zero rotary bending inertia on w').
        for wi, ti in ((0, 2), (3, 5)):
            me_b[wi, wi] = 0.5 * m_per_len * L
            me_t[ti, ti] = 0.5 * i_theta_per_len * L
            me_c[wi, ti] = 0.5 * s_per_len * L
            me_c[ti, wi] = 0.5 * s_per_len * L
    else:
        raise ValueError(f"Unknown mass_formulation: {mass_formulation!r}")

    return me_b, me_t, me_c


def assemble_beam_fe(
    n_elements: int = 96,
    sections: Sequence[WingSection] | None = None,
    span_b: float | None = None,
    chord_c: float | None = None,
    actuator_mass: float | None = None,
    actuator_x: float | None = None,
    actuator_y: float | None = None,
    mass_formulation: MassFormulation = "consistent",
) -> dict[str, np.ndarray]:
    """Assemble global K, K_b, K_t, M, M_b, M_t, M_c for the wing beam."""
    sections, span_b, chord_c, actuator_mass, actuator_x, actuator_y = _resolve_fe_kwargs(
        sections=sections,
        span_b=span_b,
        chord_c=chord_c,
        actuator_mass=actuator_mass,
        actuator_x=actuator_x,
        actuator_y=actuator_y,
    )
    y_nodes = validate_beam_mesh_nodes(
        n_elements,
        sections=sections,
        span_b=span_b,
        actuator_y=actuator_y,
    )
    n_elements = len(y_nodes) - 1

    ndof = 3 * (n_elements + 1)
    K_b = np.zeros((ndof, ndof), dtype=float)
    K_t = np.zeros((ndof, ndof), dtype=float)
    M_b = np.zeros((ndof, ndof), dtype=float)
    M_t = np.zeros((ndof, ndof), dtype=float)
    M_c = np.zeros((ndof, ndof), dtype=float)

    for e in range(n_elements):
        y0, y1 = float(y_nodes[e]), float(y_nodes[e + 1])
        L = y1 - y0
        sec = _section_for_midpoint(0.5 * (y0 + y1), sections)

        m_len = sec.rho_a * chord_c
        s_len = sec.rho_a * (0.5 * chord_c**2 - chord_c * sec.xf)
        i_theta_len = sec.rho_a * (
            (chord_c**3) / 3.0 - (chord_c**2) * sec.xf + chord_c * (sec.xf**2)
        )

        ke_b, ke_t = _element_stiffness(L, sec.ei, sec.gj)
        me_b, me_t, me_c = _element_mass(L, m_len, s_len, i_theta_len, mass_formulation)

        idx = [3 * e, 3 * e + 1, 3 * e + 2, 3 * (e + 1), 3 * (e + 1) + 1, 3 * (e + 1) + 2]
        K_b[np.ix_(idx, idx)] += ke_b
        K_t[np.ix_(idx, idx)] += ke_t
        M_b[np.ix_(idx, idx)] += me_b
        M_t[np.ix_(idx, idx)] += me_t
        M_c[np.ix_(idx, idx)] += me_c

    def _add_concentrated_mass(mass: float, x_m: float, y_m: float) -> None:
        if mass <= 0.0:
            return
        sec_a = _section_for_midpoint(y_m, sections)
        d_a = x_m - sec_a.xf
        node_idx = int(np.argmin(np.abs(y_nodes - y_m)))
        if abs(y_nodes[node_idx] - y_m) < 1e-12:
            wi, ti = 3 * node_idx, 3 * node_idx + 2
            M_b[wi, wi] += mass
            M_t[ti, ti] += mass * (d_a**2)
            M_c[wi, ti] += mass * d_a
            M_c[ti, wi] += mass * d_a
        else:
            e = int(np.searchsorted(y_nodes, y_m, side="right") - 1)
            e = max(0, min(e, n_elements - 1))
            y0, y1 = float(y_nodes[e]), float(y_nodes[e + 1])
            L = y1 - y0
            xi = (y_m - y0) / L
            idx = [3 * e, 3 * e + 1, 3 * e + 2, 3 * (e + 1), 3 * (e + 1) + 1, 3 * (e + 1) + 2]
            if mass_formulation == "consistent":
                nb = _hermite_shape_functions(xi, L)
                nt = _linear_shape_functions(xi)
                b_dofs = [idx[0], idx[1], idx[3], idx[4]]
                t_dofs = [idx[2], idx[5]]
                M_b[np.ix_(b_dofs, b_dofs)] += mass * np.outer(nb, nb)
                M_t[np.ix_(t_dofs, t_dofs)] += mass * (d_a**2) * np.outer(nt, nt)
                c_block = mass * d_a * np.outer(nb, nt)
                M_c[np.ix_(b_dofs, t_dofs)] += c_block
                M_c[np.ix_(t_dofs, b_dofs)] += c_block.T
            else:
                for n_local, weight in ((e, 1.0 - xi), (e + 1, xi)):
                    wi, ti = 3 * n_local, 3 * n_local + 2
                    M_b[wi, wi] += weight * mass
                    M_t[ti, ti] += weight * mass * (d_a**2)
                    M_c[wi, ti] += weight * mass * d_a
                    M_c[ti, wi] += weight * mass * d_a

    _add_concentrated_mass(actuator_mass, actuator_x, actuator_y)
    for pm in wing_runtime.point_masses_or_default():
        _add_concentrated_mass(pm.mass_kg, pm.x_m, pm.y_m)

    K = 0.5 * ((K_b + K_t) + (K_b + K_t).T)
    M = 0.5 * ((M_b + M_t + M_c) + (M_b + M_t + M_c).T)
    return {
        "y_nodes": y_nodes,
        "K": K,
        "K_b": K_b,
        "K_t": K_t,
        "M": M,
        "M_b": M_b,
        "M_t": M_t,
        "M_c": M_c,
    }


def _mode_vectors_svd(
    K: np.ndarray,
    M: np.ndarray,
    evals: np.ndarray,
    n_modes: int,
) -> np.ndarray:
    """Approximate eigenvectors when scipy eigh(K,M) eigenvalues disagree with eigvals_only."""
    n = K.shape[0]
    vecs = np.zeros((n, n_modes), dtype=float)
    for k in range(n_modes):
        lam = float(evals[k])
        _, _, vh = np.linalg.svd(K - lam * M, full_matrices=False)
        v = vh[-1].astype(float, copy=False)
        m_norm = float(v @ M @ v)
        if m_norm > 0.0:
            v /= math.sqrt(m_norm)
        vecs[:, k] = v
    return vecs


def _eigenvalue_scale(evals: np.ndarray, K: np.ndarray, M: np.ndarray) -> float:
    """Reference scale for negative-λ thresholds (not ‖K‖, which grows with stiff springs)."""
    positive = evals[evals > 0.0]
    if positive.size:
        return float(np.min(positive))
    diag_ratio = np.diag(K) / np.maximum(np.diag(M), 1e-30)
    positive_diag = diag_ratio[diag_ratio > 0.0]
    if positive_diag.size:
        return float(np.min(positive_diag))
    raise ValueError("Cannot set eigenvalue noise floor: no positive λ or diag(K)/diag(M)")


def _root_spring_reference_stiffness(
    y_nodes: np.ndarray,
    sections: Sequence[WingSection],
) -> tuple[float, float, float]:
    """Cantilever root stiffness scales for w, w', θ (N/m, N·m/rad, N·m/rad)."""
    le = float(y_nodes[1] - y_nodes[0])
    if le <= 0.0:
        raise ValueError("non-positive root element length")
    ei = float(sections[0].ei)
    gj = float(sections[0].gj)
    k_w = 12.0 * ei / (le**3)
    k_slope = 4.0 * ei / le
    k_theta = gj / le
    return k_w, k_slope, k_theta


def _filter_physical_eigenvalues(
    evals: np.ndarray,
    *,
    K: np.ndarray,
    M: np.ndarray,
) -> np.ndarray:
    """Return ascending physical λ, discarding ill-conditioned GEP spurious negatives."""
    evals = np.asarray(evals, dtype=float)
    if evals.size == 0:
        return evals
    scale = _eigenvalue_scale(evals, K, M)
    noise_floor = -1e-10 * scale
    indefinite_floor = -1e-6 * scale
    large_negative = evals[evals < indefinite_floor]
    keep = evals >= noise_floor
    if large_negative.size and np.any(keep):
        warnings.warn(
            f"Beam FE generalized eigenvalues {large_negative} below indefinite floor "
            f"{indefinite_floor:.6g} (scale {scale:.6g}); discarding as spurious GEP modes",
            UserWarning,
            stacklevel=3,
        )
    if large_negative.size and not np.any(keep):
        raise ValueError(
            f"Beam FE generalized eigenvalues {large_negative} below indefinite floor "
            f"{indefinite_floor:.6g} (scale {scale:.6g}); check boundary springs or section data"
        )
    near_zero = evals[(evals >= indefinite_floor) & (evals < 0.0)]
    for lam in near_zero:
        warnings.warn(
            f"Beam FE generalized eigenvalue {lam:.6g} below zero (noise floor "
            f"{noise_floor:.6g}); treating as zero",
            stacklevel=3,
        )
    physical = evals[evals >= noise_floor]
    physical = np.sort(physical)
    physical = np.maximum(physical, 0.0)
    if physical.size == 0:
        raise ValueError("No physical eigenvalues after filtering; check boundary springs or section data")
    return physical


def _diagonal_equilibrate(
    K: np.ndarray,
    M: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Symmetric diagonal scaling K' = D K D, M' = D M D (D = diag(s)); λ unchanged, v = D v'."""
    d_k = np.maximum(np.abs(np.diag(K)), 1e-30)
    d_m = np.maximum(np.abs(np.diag(M)), 1e-30)
    s = 1.0 / np.sqrt(np.maximum(d_k, d_m))
    D = np.diag(s)
    Ks = 0.5 * (D @ K @ D + (D @ K @ D).T)
    Ms = 0.5 * (D @ M @ D + (D @ M @ D).T)
    return Ks, Ms, s


def _m_orthogonalize(v: np.ndarray, M: np.ndarray, prior: Sequence[np.ndarray]) -> np.ndarray:
    out = np.asarray(v, dtype=float).copy()
    for p in prior:
        pp = np.asarray(p, dtype=float)
        denom = float(pp @ M @ pp)
        if denom > 0.0:
            out -= pp * (float(out @ M @ pp) / denom)
    m_norm = float(out @ M @ out)
    if m_norm > 0.0:
        out /= math.sqrt(m_norm)
    return out


_GEP_SHIFT_SCAN_HZ: tuple[float, ...] = (
    0.5,
    1.0,
    1.37,
    2.0,
    5.0,
    10.0,
    15.0,
    20.0,
    25.0,
    30.0,
    35.0,
    36.5,
    40.0,
    45.0,
    50.0,
    56.0,
    60.0,
    65.0,
    70.0,
    75.0,
    80.0,
    90.0,
    100.0,
    120.0,
    135.0,
    150.0,
    180.0,
    200.0,
)


def _lambda_to_hz(lam: float) -> float:
    return math.sqrt(max(float(lam), 0.0)) / (2.0 * math.pi)


def _unique_gep_candidates(
    candidates: Sequence[tuple[float, np.ndarray]],
    *,
    sep_hz: float = 0.02,
) -> list[tuple[float, np.ndarray]]:
    """Drop duplicate modes (same frequency band after refinement)."""
    out: list[tuple[float, np.ndarray]] = []
    for lam, v in sorted(candidates, key=lambda item: item[0]):
        f_hz = _lambda_to_hz(lam)
        if any(abs(_lambda_to_hz(existing[0]) - f_hz) < sep_hz for existing in out):
            continue
        out.append((float(lam), np.asarray(v, dtype=float)))
    return out


def _refine_gep_mode_inverse_iteration(
    K: np.ndarray,
    M: np.ndarray,
    v: np.ndarray,
    *,
    sigma: float | None = None,
    max_iter: int = 48,
) -> tuple[float, np.ndarray]:
    """Shifted inverse iteration + Rayleigh quotient; stabilizes stiff root-spring pencils."""
    vec = np.asarray(v, dtype=float).copy()
    lam_rq = float(vec @ K @ vec) / max(float(vec @ M @ vec), 1e-30)
    shift = float(sigma) if sigma is not None else lam_rq
    for _ in range(max_iter):
        lam_rq = float(vec @ K @ vec) / max(float(vec @ M @ vec), 1e-30)
        try:
            w = np.linalg.solve(K - shift * M, M @ vec)
        except np.linalg.LinAlgError:
            w = np.linalg.solve(K, M @ vec)
        m_norm = float(w @ M @ w)
        if m_norm <= 0.0:
            break
        vec = w / math.sqrt(m_norm)
        lam_new = float(vec @ K @ vec) / max(float(vec @ M @ vec), 1e-30)
        if abs(lam_new - shift) <= max(1e-12, 1e-10 * abs(lam_new)):
            lam_rq = lam_new
            break
        shift = lam_new
        lam_rq = lam_new
    return lam_rq, vec


def _cholesky_gep_standard_form(
    K: np.ndarray,
    M: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (K_std, evals_raw, vecs_w, L_M, noise_floor) for the reduced pencil."""
    L = cholesky(M, lower=True, check_finite=False)
    n = K.shape[0]
    eye = np.eye(n, dtype=float)
    inv_l = np.empty((n, n), dtype=float)
    for j in range(n):
        inv_l[:, j] = solve_triangular(L, eye[:, j], lower=True, check_finite=False)
    K_std = inv_l @ K @ inv_l.T
    K_std = 0.5 * (K_std + K_std.T)
    evals_raw, vecs_w = eigh(K_std, check_finite=False)
    scale = _eigenvalue_scale(evals_raw, K=K_std, M=eye)
    noise_floor = -1e-10 * scale
    return K_std, evals_raw, vecs_w, L, noise_floor


def _gep_candidates_from_float_eigh(
    K: np.ndarray,
    M: np.ndarray,
    *,
    n_pool: int,
) -> list[tuple[float, np.ndarray]]:
    K = 0.5 * (K + K.T)
    M = 0.5 * (M + M.T)
    _K_std, evals_raw, vecs_w, L, noise_floor = _cholesky_gep_standard_form(K, M)
    order = sorted(
        (j for j in range(len(evals_raw)) if float(evals_raw[j]) >= noise_floor),
        key=lambda j: float(evals_raw[j]),
    )[:n_pool]
    candidates: list[tuple[float, np.ndarray]] = []
    for col in order:
        lam0 = float(evals_raw[col])
        w = vecs_w[:, col]
        v = solve_triangular(L, w, lower=True, trans="T", check_finite=False)
        lam_rq, v = _refine_gep_mode_inverse_iteration(K, M, v, sigma=lam0)
        candidates.append((lam_rq, v))
    return candidates


def _gep_candidates_shift_scan(
    K: np.ndarray,
    M: np.ndarray,
    *,
    shifts_hz: Sequence[float] = _GEP_SHIFT_SCAN_HZ,
    rng: np.random.Generator | None = None,
) -> list[tuple[float, np.ndarray]]:
    K = 0.5 * (K + K.T)
    M = 0.5 * (M + M.T)
    gen = rng or np.random.default_rng(0)
    candidates: list[tuple[float, np.ndarray]] = []
    for shift_hz in shifts_hz:
        sigma = (2.0 * math.pi * float(shift_hz)) ** 2
        for _ in range(2):
            v = gen.standard_normal(K.shape[0])
            m_norm = float(v @ M @ v)
            if m_norm > 0.0:
                v /= math.sqrt(m_norm)
            lam_rq, v = _refine_gep_mode_inverse_iteration(K, M, v, sigma=sigma)
            if _lambda_to_hz(lam_rq) < 0.3:
                continue
            candidates.append((lam_rq, v))
    return candidates


def _generalized_eigh(
    K: np.ndarray,
    M: np.ndarray,
    n_modes: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Solve K v = λ M v; stiff root springs via shifted inverse iteration + Ritz deflation."""
    K = 0.5 * (K + K.T)
    M = 0.5 * (M + M.T)
    n_pool = min(K.shape[0], max(n_modes * 4, n_modes + 8))
    K_std, evals_raw, _vecs_w, _L, _nf = _cholesky_gep_standard_form(K, M)
    float_guesses = _filter_physical_eigenvalues(evals_raw, K=K_std, M=np.eye(K.shape[0]))
    candidates = _gep_candidates_from_float_eigh(K, M, n_pool=n_pool)
    candidates.extend(_gep_candidates_shift_scan(K, M))
    merged = _unique_gep_candidates(candidates)
    if len(merged) < n_modes:
        warnings.warn(
            f"Beam FE GEP: only {len(merged)} distinct modes found (requested {n_modes}); "
            "stiff root springs may ill-condition the pencil",
            UserWarning,
            stacklevel=3,
        )
    selected = merged[:n_modes]
    for k, (lam_rq, _v) in enumerate(selected):
        if k < len(float_guesses):
            lam0 = float(float_guesses[k])
            if abs(lam_rq - lam0) > max(1e-10, 1e-4 * abs(lam_rq)):
                warnings.warn(
                    f"Beam FE GEP mode {k + 1}: float eigh λ={lam0:.6g} vs refined "
                    f"λ={lam_rq:.6g} (rel {abs(lam_rq - lam0) / max(abs(lam_rq), 1e-30):.3e}); "
                    "float spectrum mis-ordered — using shift-and-invert refinement",
                    UserWarning,
                    stacklevel=3,
                )
    refined_vecs: list[np.ndarray] = []
    refined: list[float] = []
    for lam_rq, v in selected:
        v = _m_orthogonalize(v, M, refined_vecs)
        lam_rq, v = _refine_gep_mode_inverse_iteration(K, M, v, sigma=lam_rq)
        refined_vecs.append(v)
        refined.append(lam_rq)
    order = np.argsort(refined)
    evals_out = np.asarray([refined[i] for i in order], dtype=float)
    vecs_out = np.column_stack([refined_vecs[i] for i in order])
    return evals_out, vecs_out


def _solve_clamped_system(
    assembled: dict[str, np.ndarray],
    mass_formulation: MassFormulation,
    n_modes: int,
) -> BeamFEResult:
    """Apply root BCs at y = 0, solve eigenproblem, and classify modes."""
    y_nodes = assembled["y_nodes"]
    n_elements = len(y_nodes) - 1
    ndof = 3 * len(y_nodes)

    K = assembled["K"].copy()
    K_b = assembled["K_b"]
    K_t = assembled["K_t"]
    M = assembled["M"]
    M_b = assembled["M_b"]
    M_t = assembled["M_t"]

    springs = wing_runtime.root_springs_or_default()
    clamped = wing_runtime.boundary_type() == "clamped"
    if not clamped and springs is None:
        raise ValueError("root_springs boundary requires spring stiffness values")

    # Root DOFs per node: 0 = w (bending translation), 1 = w' (slope), 2 = theta (torsion).
    use_full_system_springs = not clamped and springs is not None
    root_spring_clamp: set[int] = set()
    if clamped:
        free = np.arange(3, ndof)
    elif use_full_system_springs:
        sections = wing_runtime.sections_or_default()
        k_w_ref, k_slope_ref, k_theta_ref = _root_spring_reference_stiffness(y_nodes, sections)
        for dof, k_spring, name, k_ref in (
            (0, float(springs.k_bending_transverse_nm), "bending_transverse", k_w_ref),
            (1, float(springs.k_bending_slope_nm_rad), "bending_slope", k_slope_ref),
            (2, float(springs.k_torsion_nm_rad), "torsion", k_theta_ref),
        ):
            k_lim = max(float(k_ref), 1e-30)
            if k_spring >= STIFF_SPRING_CLAMP_RATIO * k_lim:
                root_spring_clamp.add(dof)
                logger.warning(
                    "Root spring k_%s=%.6g exceeds %.0g× beam scale %.6g; treating DOF %d as clamped",
                    name,
                    k_spring,
                    STIFF_SPRING_CLAMP_RATIO,
                    k_ref,
                    dof,
                )
            else:
                K[dof, dof] += k_spring
        if root_spring_clamp == {0, 1, 2}:
            free = np.arange(3, ndof)
            use_full_system_springs = False
        elif root_spring_clamp:
            free = np.array(
                [i for i in range(ndof) if i >= 3 or i not in root_spring_clamp],
                dtype=int,
            )
            use_full_system_springs = False
            logger.warning(
                "Root spring(s) clamped at DOFs %s; solving reduced cantilever (%d free DOFs)",
                sorted(root_spring_clamp),
                len(free),
            )
        else:
            free = np.arange(0, ndof)
    else:  # pragma: no cover
        free = np.arange(3, ndof)

    K_f = K[np.ix_(free, free)]
    M_f = M[np.ix_(free, free)]

    if use_full_system_springs and mass_formulation != "consistent":
        raise ValueError("root_springs require consistent mass formulation on the full system")
    if mass_formulation == "lumped":
        # Guyan static condensation of massless bending-slope DOFs (w')
        keep = np.array([i for i in range(len(free)) if (free[i] % 3) != 1], dtype=int)
        drop = np.array([i for i in range(len(free)) if (free[i] % 3) == 1], dtype=int)
        K_kk = K_f[np.ix_(keep, keep)]
        K_kd = K_f[np.ix_(keep, drop)]
        K_dd = K_f[np.ix_(drop, drop)]
        # Static relation: u_drop = -K_dd^{-1} K_kd^T u_keep
        T_dk = -np.linalg.solve(K_dd, K_kd.T)
        K_red = 0.5 * ((K_kk + K_kd @ T_dk) + (K_kk + K_kd @ T_dk).T)
        M_red = 0.5 * (M_f[np.ix_(keep, keep)] + M_f[np.ix_(keep, keep)].T)
        evals, vecs_keep = eigh(K_red, M_red)
        n_avail = min(n_modes, len(evals))
        full_vecs = np.zeros((ndof, n_avail), dtype=float)
        for k in range(n_avail):
            vk = vecs_keep[:, k]
            vd = T_dk @ vk
            v_free = np.zeros(len(free), dtype=float)
            v_free[keep] = vk
            v_free[drop] = vd
            full_vecs[free, k] = v_free
    else:
        if use_full_system_springs:
            evals, vecs_free = _generalized_eigh(K, M, n_modes)
            n_avail = min(n_modes, len(evals))
            full_vecs = np.zeros((ndof, n_avail), dtype=float)
            full_vecs[:, :n_avail] = vecs_free[:, :n_avail]
        else:
            evals, vecs_free = _generalized_eigh(K_f, M_f, n_modes)
            n_avail = min(n_modes, len(evals))
            full_vecs = np.zeros((ndof, n_avail), dtype=float)
            full_vecs[free, :] = vecs_free[:, :n_avail]

    ordinals = {
        1: "1st",
        2: "2nd",
        3: "3rd",
        4: "4th",
        5: "5th",
        6: "6th",
        7: "7th",
        8: "8th",
        9: "9th",
        10: "10th",
    }
    counts = {"bending": 0, "torsion": 0}
    modes: list[BeamFEMode] = []

    for k in range(n_avail):
        lam = float(evals[k])
        if lam < 0.0:
            raise ValueError(f"Negative eigenvalue in beam FE: {lam}")
        omega = math.sqrt(lam)
        freq_hz = omega / (2.0 * math.pi)
        v = full_vecs[:, k].copy()

        # Deterministic sign convention using tip deflection or twist
        w = v[0::3]
        dw_dy = v[1::3]
        theta = v[2::3]

        u_b = float(v @ K_b @ v)
        u_t = float(v @ K_t @ v)
        se_frac = u_b / (u_b + u_t)

        t_bb = float(v @ M_b @ v)
        t_tt = float(v @ M_t @ v)
        ke_frac = t_bb / (t_bb + t_tt)

        # Normalize sign: positive tip value of dominant field
        dom_field = w if se_frac >= 0.5 else theta
        if dom_field[-1] < 0.0 or (dom_field[-1] == 0.0 and dom_field[np.argmax(np.abs(dom_field))] < 0.0):
            v = -v
            w, dw_dy, theta = v[0::3], v[1::3], v[2::3]

        dominant = "bending" if ke_frac >= 0.5 else "torsion"
        if ke_frac >= 0.70:
            character = "bending"
        elif ke_frac <= 0.30:
            character = "torsion"
        else:
            character = "coupled"

        counts[dominant] += 1
        ord_str = ordinals.get(counts[dominant], f"{counts[dominant]}th")
        label = f"{ord_str} {dominant}"

        modes.append(
            BeamFEMode(
                mode_index=k + 1,
                frequency_hz=freq_hz,
                omega_rad_s=omega,
                w=w.copy(),
                dw_dy=dw_dy.copy(),
                theta=theta.copy(),
                se_bending_fraction=se_frac,
                ke_bending_fraction=ke_frac,
                dominant_type=dominant,
                character=character,
                mode_label=label,
                w_interior_nodes=count_interior_sign_changes(w),
                theta_interior_nodes=count_interior_sign_changes(theta),
            )
        )

    modes = relabel_modes_by_shape(modes)
    return BeamFEResult(
        n_elements=n_elements,
        mass_formulation=mass_formulation,
        y_nodes=y_nodes,
        modes=modes,
    )


def solve_beam_fe(
    n_elements: int = 96,
    mass_formulation: MassFormulation = "consistent",
    n_modes: int = 10,
    sections: Sequence[WingSection] | None = None,
    span_b: float | None = None,
    chord_c: float | None = None,
    actuator_mass: float | None = None,
    actuator_x: float | None = None,
    actuator_y: float | None = None,
) -> BeamFEResult:
    """Solve the piecewise beam cantilever FE modal problem for the active wing."""
    assembled = assemble_beam_fe(
        n_elements=n_elements,
        sections=sections,
        span_b=span_b,
        chord_c=chord_c,
        actuator_mass=actuator_mass,
        actuator_x=actuator_x,
        actuator_y=actuator_y,
        mass_formulation=mass_formulation,
    )
    return _solve_clamped_system(assembled, mass_formulation=mass_formulation, n_modes=n_modes)


def solve_uniform_beam_fe(
    length: float,
    ei: float,
    gj: float,
    mass_per_length: float,
    i_theta_per_length: float,
    n_elements: int = 96,
    mass_formulation: MassFormulation = "consistent",
    n_modes: int = 30,
) -> BeamFEResult:
    """Solve an uncoupled (S = 0) uniform cantilever beam using the same FE core.

    Constructs a virtual uniform section with xf = c/2 so static moment S = 0,
    and chooses c and rhoA so that rhoA*c = mass_per_length and
    rhoA*c^3/12 = i_theta_per_length.
    """
    chord_c = math.sqrt(12.0 * i_theta_per_length / mass_per_length)
    rho_a = mass_per_length / chord_c
    xf = 0.5 * chord_c  # S = rho_a * c * (c/2 - xf) = 0

    L3 = length / 3.0
    uniform_sections = (
        WingSection("inner", 0.0, L3, ei, gj, xf, rho_a),
        WingSection("middle", L3, 2.0 * L3, ei, gj, xf, rho_a),
        WingSection("outer", 2.0 * L3, length, ei, gj, xf, rho_a),
    )
    assembled = assemble_beam_fe(
        n_elements=n_elements,
        sections=uniform_sections,
        span_b=length,
        chord_c=chord_c,
        actuator_mass=0.0,
        mass_formulation=mass_formulation,
    )
    return _solve_clamped_system(assembled, mass_formulation=mass_formulation, n_modes=n_modes)
