"""4-mode Rayleigh-Ritz structural model matching thesis Eq. 4-7 (p.7-8, p.23-24).

Assumed displacement field (thesis Eq. 4, p.7):
    z(x, y, t) = (y/b)^2 q_b1 + (y/b)^3 q_b2
                 + (y/b)(x - x_f) q_t1 + (y/b)^2 (x - x_f) q_t2
    theta(y, t) = (y/b) q_t1 + (y/b)^2 q_t2

where x_f is piecewise constant across the three spanwise sections (inner,
middle, outer). Both the rebuilt matrices from App. B parameters (p.23) and the
thesis-printed 4-digit matrices (p.24) are solved and classified by modal energy.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

import numpy as np
from scipy.linalg import eigh

from common import wing_runtime
from common.thesis_data import (
    ACTUATOR_MASS_POINT,
    PRINTED_MATRICES,
    WING_GEOMETRY,
    WING_SECTIONS,
    WingSection,
)


def _rr_inputs(
    sections: Sequence[WingSection] | None,
    span_b: float | None,
    chord_c: float | None,
    actuator_mass: float | None,
    actuator_x: float | None,
    actuator_y: float | None,
) -> tuple[Sequence[WingSection], float, float, float, float, float]:
    geom = wing_runtime.geometry_or_default()
    act = wing_runtime.actuator_or_default()
    return (
        wing_runtime.sections_or_default() if sections is None else sections,
        float(span_b if span_b is not None else geom["span_b"]),
        float(chord_c if chord_c is not None else geom["chord_c"]),
        float(actuator_mass if actuator_mass is not None else act["mass_kg"]),
        float(actuator_x if actuator_x is not None else act["x_m"]),
        float(actuator_y if actuator_y is not None else act["y_m"]),
    )


@dataclass(frozen=True)
class RayleighRitzMode:
    """Single eigenmode of the 4-DOF Rayleigh-Ritz system."""

    mode_index: int              # 1-based ascending frequency index
    frequency_hz: float
    omega_rad_s: float
    eigenvector: np.ndarray      # mass-normalized generalized coords [qb1, qb2, qt1, qt2]
    se_bending_fraction: float   # U_b / (U_b + U_t)
    ke_bending_fraction: float   # T_bb / (T_bb + T_tt) (diagonal KE parts)
    dominant_type: str           # "bending" or "torsion"
    character: str               # "bending", "torsion", or "coupled"
    mode_label: str              # e.g. "1st torsion", "1st bending", ...


@dataclass(frozen=True)
class RayleighRitzResult:
    """Complete result from solving a 4-DOF Rayleigh-Ritz structural model."""

    source: str
    M: np.ndarray
    K: np.ndarray
    modes: tuple[RayleighRitzMode, ...]

    @property
    def frequencies_hz(self) -> np.ndarray:
        return np.array([m.frequency_hz for m in self.modes], dtype=float)

    def mode_by_label(self, label: str) -> RayleighRitzMode:
        for mode in self.modes:
            if mode.mode_label == label:
                return mode
        raise KeyError(f"Mode label {label!r} not found in {[m.mode_label for m in self.modes]}")

    def evaluate_mode_shape(
        self,
        mode_index_1based: int,
        y_grid: np.ndarray,
        span_b: float = WING_GEOMETRY["span_b"],
    ) -> tuple[np.ndarray, np.ndarray]:
        """Evaluate bending displacement w(y) and twist theta(y) on y_grid."""
        v = self.modes[mode_index_1based - 1].eigenvector
        xi = np.asarray(y_grid, dtype=float) / span_b
        w = (xi**2) * v[0] + (xi**3) * v[1]
        theta = xi * v[2] + (xi**2) * v[3]
        return w, theta


def _int_y_pow(power: int, y0: float, y1: float, span_b: float) -> float:
    """Exact integral of (y / b)^power dy from y0 to y1."""
    return (span_b / (power + 1)) * ((y1 / span_b) ** (power + 1) - (y0 / span_b) ** (power + 1))


def build_rayleigh_ritz_matrices(
    sections: Sequence[WingSection] | None = None,
    span_b: float | None = None,
    chord_c: float | None = None,
    actuator_mass: float | None = None,
    actuator_x: float | None = None,
    actuator_y: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Build exact 4x4 Rayleigh-Ritz mass M and stiffness K (thesis Eq. 4-7)."""
    sections, span_b, chord_c, actuator_mass, actuator_x, actuator_y = _rr_inputs(
        sections, span_b, chord_c, actuator_mass, actuator_x, actuator_y
    )
    K = np.zeros((4, 4), dtype=float)
    M = np.zeros((4, 4), dtype=float)

    # Powers for phi = [(y/b)^2, (y/b)^3, (y/b)(x-xf), (y/b)^2 (x-xf)]
    y_powers = (2, 3, 1, 2)
    x_powers = (0, 0, 1, 1)

    actuator_xf = None
    for sec in sections:
        y0, y1 = sec.y_start, sec.y_end
        if y0 <= actuator_y <= y1 and actuator_xf is None:
            actuator_xf = sec.xf

        # Bending stiffness: psi_b1'' = 2/b^2, psi_b2'' = (6/b^2)*(y/b)
        K[0, 0] += sec.ei * (4.0 / span_b**4) * _int_y_pow(0, y0, y1, span_b)
        k01 = sec.ei * (12.0 / span_b**4) * _int_y_pow(1, y0, y1, span_b)
        K[0, 1] += k01
        K[1, 0] += k01
        K[1, 1] += sec.ei * (36.0 / span_b**4) * _int_y_pow(2, y0, y1, span_b)

        # Torsion stiffness: psi_t1' = 1/b, psi_t2' = (2/b)*(y/b)
        K[2, 2] += sec.gj * (1.0 / span_b**2) * _int_y_pow(0, y0, y1, span_b)
        k23 = sec.gj * (2.0 / span_b**2) * _int_y_pow(1, y0, y1, span_b)
        K[2, 3] += k23
        K[3, 2] += k23
        K[3, 3] += sec.gj * (4.0 / span_b**2) * _int_y_pow(2, y0, y1, span_b)

        # Chordwise integrals of (x - xf)^k over [0, c]
        i0 = chord_c
        i1 = 0.5 * chord_c**2 - chord_c * sec.xf
        i2 = (chord_c**3) / 3.0 - (chord_c**2) * sec.xf + chord_c * (sec.xf**2)
        chord_ints = (i0, i1, i2)

        for i in range(4):
            for j in range(4):
                M[i, j] += (
                    sec.rho_a
                    * chord_ints[x_powers[i] + x_powers[j]]
                    * _int_y_pow(y_powers[i] + y_powers[j], y0, y1, span_b)
                )

    def _add_pm(mass: float, x_m: float, y_m: float) -> None:
        if mass <= 0.0:
            return
        xf_loc = None
        for sec in sections:
            if sec.y_start <= y_m <= sec.y_end:
                xf_loc = sec.xf
                break
        if xf_loc is None:
            raise ValueError(f"Point mass y={y_m} does not fall within any section")
        xi_a = y_m / span_b
        d_a = x_m - xf_loc
        phi_a = np.array([xi_a**2, xi_a**3, xi_a * d_a, (xi_a**2) * d_a], dtype=float)
        nonlocal M
        M += mass * np.outer(phi_a, phi_a)

    if actuator_mass > 0.0:
        if actuator_xf is None:
            raise ValueError(f"Actuator y={actuator_y} does not fall within any section")
        _add_pm(actuator_mass, actuator_x, actuator_y)

    for pm in wing_runtime.point_masses_or_default():
        _add_pm(pm.mass_kg, pm.x_m, pm.y_m)

    # Enforce exact symmetry against floating-point noise
    M = 0.5 * (M + M.T)
    K = 0.5 * (K + K.T)
    return M, K


def _classify_rr_modes(M: np.ndarray, K: np.ndarray, evals: np.ndarray, evecs: np.ndarray) -> tuple[RayleighRitzMode, ...]:
    """Classify each 4-DOF RR mode by bending vs torsion energy."""
    order_counts = {"bending": 0, "torsion": 0}
    ordinals = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}
    modes: list[RayleighRitzMode] = []

    for idx in range(len(evals)):
        lam = float(evals[idx])
        if lam < 0.0:
            raise ValueError(f"Negative eigenvalue encountered: {lam}")
        omega = math.sqrt(lam)
        freq_hz = omega / (2.0 * math.pi)
        v = evecs[:, idx].copy()
        # Deterministic sign convention: make largest-magnitude entry positive
        max_idx = int(np.argmax(np.abs(v)))
        if v[max_idx] < 0.0:
            v = -v

        # Exact strain energy split (K is block-diagonal)
        u_b = float(v[:2] @ K[:2, :2] @ v[:2])
        u_t = float(v[2:] @ K[2:, 2:] @ v[2:])
        se_frac = u_b / (u_b + u_t)

        # Non-negative diagonal kinetic energy shares
        t_bb = float(v[:2] @ M[:2, :2] @ v[:2])
        t_tt = float(v[2:] @ M[2:, 2:] @ v[2:])
        ke_frac = t_bb / (t_bb + t_tt)

        dominant = "bending" if se_frac >= 0.5 else "torsion"
        if se_frac >= 0.70:
            character = "bending"
        elif se_frac <= 0.30:
            character = "torsion"
        else:
            character = "coupled"

        modes.append(
            RayleighRitzMode(
                mode_index=idx + 1,
                frequency_hz=freq_hz,
                omega_rad_s=omega,
                eigenvector=v,
                se_bending_fraction=se_frac,
                ke_bending_fraction=ke_frac,
                dominant_type=dominant,
                character=character,
                mode_label="",
            )
        )
    import dataclasses

    bending = sorted([m for m in modes if m.dominant_type == "bending"], key=lambda m: m.frequency_hz)
    torsion = sorted([m for m in modes if m.dominant_type == "torsion"], key=lambda m: m.frequency_hz)
    label_by_id: dict[int, str] = {}
    for i, m in enumerate(bending, start=1):
        label_by_id[id(m)] = f"{ordinals.get(i, f'{i}th')} bending"
    for i, m in enumerate(torsion, start=1):
        label_by_id[id(m)] = f"{ordinals.get(i, f'{i}th')} torsion"
    return tuple(
        dataclasses.replace(m, mode_label=label_by_id.get(id(m), f"mode_{m.mode_index}")) for m in modes
    )


def solve_rayleigh_ritz(M: np.ndarray, K: np.ndarray, source: str) -> RayleighRitzResult:
    """Solve generalized eigenproblem K v = omega^2 M v for a 4x4 RR system."""
    evals, evecs = eigh(K, M)
    modes = _classify_rr_modes(M, K, evals, evecs)
    return RayleighRitzResult(source=source, M=M.copy(), K=K.copy(), modes=modes)


def solve_rayleigh_ritz_rebuilt() -> RayleighRitzResult:
    """Build M and K from thesis App. B parameters (p.23) and solve."""
    if wing_runtime.boundary_type() != "clamped":
        raise NotImplementedError(
            "Rayleigh–Ritz uses clamped-root shape functions; root_springs are not yet supported in RR"
        )
    M, K = build_rayleigh_ritz_matrices()
    return solve_rayleigh_ritz(M, K, source="rebuilt_from_app_b")


def solve_rayleigh_ritz_printed() -> RayleighRitzResult:
    """Solve the generalized eigenproblem using the thesis-printed M and K (p.24)."""
    M = np.array(PRINTED_MATRICES["M"], dtype=float)
    K = np.array(PRINTED_MATRICES["K_struct"], dtype=float)
    return solve_rayleigh_ritz(M, K, source="printed_p24")


def compute_m11_breakdown(
    sections: Sequence[WingSection] = WING_SECTIONS,
    span_b: float = WING_GEOMETRY["span_b"],
    chord_c: float = WING_GEOMETRY["chord_c"],
    actuator_mass: float = ACTUATOR_MASS_POINT["mass_kg"],
    actuator_y: float = ACTUATOR_MASS_POINT["y_m"],
    printed_m11: float | None = None,
) -> dict:
    """Return term-by-term breakdown of M11 and implied distributed-mass scaling.

    Evaluates:
        M11 = c * sum_sections(rhoA_s * integral_{y0}^{y1} (y/b)^4 dy)
              + mA * (yA/b)^4

    Also computes the uniform scaling factor on the distributed (non-actuator)
    mass that would reproduce the thesis-printed M11 (p.24). That implied factor
    is strictly a diagnostic quantity and is never used in the baseline model.
    """
    if printed_m11 is None:
        printed_m11 = float(PRINTED_MATRICES["M"][0][0])

    section_rows: list[dict] = []
    distributed_subtotal = 0.0
    for sec in sections:
        int_y4 = _int_y_pow(4, sec.y_start, sec.y_end, span_b)
        contrib = chord_c * sec.rho_a * int_y4
        distributed_subtotal += contrib
        section_rows.append(
            {
                "name": sec.name,
                "y_start_m": float(sec.y_start),
                "y_end_m": float(sec.y_end),
                "rho_a_kg_m2": float(sec.rho_a),
                "integral_y_over_b_pow4_m": float(int_y4),
                "contribution": float(contrib),
            }
        )

    xi_a = actuator_y / span_b
    xi_a_pow4 = xi_a**4
    actuator_contrib = float(actuator_mass * xi_a_pow4)
    total_rebuilt = float(distributed_subtotal + actuator_contrib)

    for row in section_rows:
        row["share_of_total_pct"] = float(100.0 * row["contribution"] / total_rebuilt)

    implied_factor = float((printed_m11 - actuator_contrib) / distributed_subtotal)

    return {
        "formula": "M11 = c * sum_sections(rhoA_s * integral((y/b)^4 dy)) + mA * (yA/b)^4",
        "chord_c_m": float(chord_c),
        "span_b_m": float(span_b),
        "sections": section_rows,
        "distributed_subtotal": float(distributed_subtotal),
        "distributed_share_of_total_pct": float(100.0 * distributed_subtotal / total_rebuilt),
        "actuator": {
            "mass_kg": float(actuator_mass),
            "y_m": float(actuator_y),
            "y_over_b": float(xi_a),
            "y_over_b_pow4": float(xi_a_pow4),
            "contribution": actuator_contrib,
            "share_of_total_pct": float(100.0 * actuator_contrib / total_rebuilt),
        },
        "total_rebuilt": total_rebuilt,
        "printed_p24": float(printed_m11),
        "diff_rebuilt_minus_printed": float(total_rebuilt - printed_m11),
        "rel_diff_rebuilt_vs_printed_pct": float(100.0 * (total_rebuilt - printed_m11) / printed_m11),
        "implied_distributed_mass_factor": {
            "label": "implied by the printed matrix, diagnostic only, not used",
            "factor": implied_factor,
            "pct_change_vs_app_b": float(100.0 * (implied_factor - 1.0)),
        },
    }


def compute_m33_breakdown(
    sections: Sequence[WingSection] = WING_SECTIONS,
    span_b: float = WING_GEOMETRY["span_b"],
    chord_c: float = WING_GEOMETRY["chord_c"],
    actuator_mass: float = ACTUATOR_MASS_POINT["mass_kg"],
    actuator_x: float = ACTUATOR_MASS_POINT["x_m"],
    actuator_y: float = ACTUATOR_MASS_POINT["y_m"],
    printed_m33: float | None = None,
) -> dict:
    """Return term-by-term breakdown of M33 and implied distributed-mass scaling.

    Evaluates:
        M33 = sum_sections(rhoA_s * integral_0^c (x - xf_s)^2 dx
                           * integral_{y0}^{y1} (y/b)^2 dy)
              + mA * (yA/b)^2 * (xA - xf_mid)^2

    Also computes the uniform scaling factor on the distributed (non-actuator)
    mass that would reproduce the thesis-printed M33 (p.24). That implied factor
    is strictly a diagnostic quantity and is never used in the baseline model.
    """
    if printed_m33 is None:
        printed_m33 = float(PRINTED_MATRICES["M"][2][2])

    section_rows: list[dict] = []
    distributed_subtotal = 0.0
    actuator_xf = None
    for sec in sections:
        if sec.y_start <= actuator_y <= sec.y_end and actuator_xf is None:
            actuator_xf = sec.xf
        i2 = (chord_c**3) / 3.0 - (chord_c**2) * sec.xf + chord_c * (sec.xf**2)
        int_y2 = _int_y_pow(2, sec.y_start, sec.y_end, span_b)
        contrib = sec.rho_a * i2 * int_y2
        distributed_subtotal += contrib
        section_rows.append(
            {
                "name": sec.name,
                "y_start_m": float(sec.y_start),
                "y_end_m": float(sec.y_end),
                "xf_m": float(sec.xf),
                "rho_a_kg_m2": float(sec.rho_a),
                "chord_i2_m3": float(i2),
                "integral_y_over_b_pow2_m": float(int_y2),
                "contribution": float(contrib),
            }
        )

    if actuator_xf is None:
        raise ValueError(f"Actuator y={actuator_y} does not fall within any section")

    xi_a = actuator_y / span_b
    d_a = actuator_x - actuator_xf
    actuator_contrib = float(actuator_mass * (xi_a**2) * (d_a**2))
    total_rebuilt = float(distributed_subtotal + actuator_contrib)

    for row in section_rows:
        row["share_of_total_pct"] = float(100.0 * row["contribution"] / total_rebuilt)

    implied_factor = float((printed_m33 - actuator_contrib) / distributed_subtotal)

    return {
        "formula": (
            "M33 = sum_sections(rhoA_s * integral_0^c (x - xf_s)^2 dx * "
            "integral((y/b)^2 dy)) + mA * (yA/b)^2 * (xA - xf_mid)^2"
        ),
        "chord_c_m": float(chord_c),
        "span_b_m": float(span_b),
        "sections": section_rows,
        "distributed_subtotal": float(distributed_subtotal),
        "distributed_share_of_total_pct": float(100.0 * distributed_subtotal / total_rebuilt),
        "actuator": {
            "mass_kg": float(actuator_mass),
            "x_m": float(actuator_x),
            "y_m": float(actuator_y),
            "xf_section_m": float(actuator_xf),
            "x_minus_xf_m": float(d_a),
            "y_over_b": float(xi_a),
            "contribution": actuator_contrib,
            "share_of_total_pct": float(100.0 * actuator_contrib / total_rebuilt),
        },
        "total_rebuilt": total_rebuilt,
        "printed_p24": float(printed_m33),
        "diff_rebuilt_minus_printed": float(total_rebuilt - printed_m33),
        "rel_diff_rebuilt_vs_printed_pct": float(100.0 * (total_rebuilt - printed_m33) / printed_m33),
        "implied_distributed_mass_factor": {
            "label": "implied by the printed matrix, diagnostic only, not used",
            "factor": implied_factor,
            "pct_change_vs_app_b": float(100.0 * (implied_factor - 1.0)),
        },
    }


def compute_implied_rho_a_scaling_diagnostic(
    m11_breakdown: dict | None = None,
    m33_breakdown: dict | None = None,
) -> dict:
    """Compare implied uniform distributed-mass scaling factors from M11 and M33.

    Strictly diagnostic (implied by the thesis-printed matrix on p.24, not used).
    If the two implied factors disagree, the thesis mass-matrix discrepancy
    cannot be explained by a single uniform scaling of rhoA across all sections.
    """
    m11 = m11_breakdown if m11_breakdown is not None else compute_m11_breakdown()
    m33 = m33_breakdown if m33_breakdown is not None else compute_m33_breakdown()

    f11 = float(m11["implied_distributed_mass_factor"]["factor"])
    f33 = float(m33["implied_distributed_mass_factor"]["factor"])
    abs_diff = abs(f11 - f33)
    uniform_consistent = abs_diff < 0.01

    return {
        "label": "implied by the printed matrix, diagnostic only, not used",
        "m11_implied_factor": f11,
        "m11_implied_pct_change": float(m11["implied_distributed_mass_factor"]["pct_change_vs_app_b"]),
        "m33_implied_factor": f33,
        "m33_implied_pct_change": float(m33["implied_distributed_mass_factor"]["pct_change_vs_app_b"]),
        "abs_factor_difference": float(abs_diff),
        "consistent_with_uniform_rho_a_scaling": bool(uniform_consistent),
        "note": (
            "The implied uniform distributed-mass scaling factors required to reproduce "
            f"the thesis-printed M11 ({f11:.4f}) and M33 ({f33:.4f}) disagree substantially "
            f"(|delta| = {abs_diff:.4f}). Therefore the thesis mass discrepancy was not a "
            "simple uniform scaling of rhoA across sections (diagnostic only, not used)."
            if not uniform_consistent
            else "Implied M11 and M33 distributed-mass scaling factors agree within 0.01."
        ),
    }


def compare_matrices(rebuilt: np.ndarray, printed: np.ndarray, scale: float = 1.0, decimals: int = 4) -> dict:
    """Compare a rebuilt 4x4 matrix against the thesis-printed matrix (p.24).

    Computes both unrounded differences and differences after rounding
    rebuilt/scale to `decimals` decimal places (matching MATLAB's `format short`
    output in thesis p.24).
    """
    nonzero = printed != 0.0
    abs_diff = np.abs(rebuilt - printed)
    rel_diff = np.zeros_like(rebuilt)
    rel_diff[nonzero] = abs_diff[nonzero] / np.abs(printed[nonzero])

    rounded_scaled = np.round(rebuilt / scale, decimals)
    printed_scaled = printed / scale
    rounded_abs_diff = np.abs(rounded_scaled - printed_scaled) * scale
    rounded_rel_diff = np.zeros_like(rebuilt)
    rounded_rel_diff[nonzero] = np.abs(rounded_scaled[nonzero] - printed_scaled[nonzero]) / np.abs(printed_scaled[nonzero])

    return {
        "max_abs_diff": float(np.max(abs_diff)),
        "max_rel_diff_nonzero": float(np.max(rel_diff[nonzero])),
        "max_rel_diff_rounded": float(np.max(rounded_rel_diff[nonzero])),
        "exact_match_after_rounding": bool(np.allclose(rounded_scaled, printed_scaled, rtol=0.0, atol=1e-12)),
        "rel_diff_matrix": rel_diff.tolist(),
    }
