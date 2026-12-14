"""Central repository of thesis inputs and targets with page references.

Source: Pablo A. Andalaft Tarodo, "Active Flutter Suppression of a Cantilever
Wing", AENGM0032 Research Project 2016-2017, Department of Aerospace
Engineering, University of Bristol (supervisor: Prof. Jonathan E. Cooper).

Page references correspond to the thesis PDF page numbers ("thesis p.N").
Thesis-reported outputs are rough, plausible reference values (comparison
columns only, NOT ground truth); the structural baseline uses Appendix B inputs
(referred to in reports as the RR baseline) and
never tuned to match thesis numbers.
"""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class WingSection:
    """Spanwise wing section structural properties (thesis p.8 Eq.6, p.23 App. B)."""

    name: str
    y_start: float  # m
    y_end: float    # m
    ei: float       # N m^2 (bending stiffness)
    gj: float       # N m^2/rad (torsional stiffness)
    xf: float       # m (flexural axis from leading edge)
    rho_a: float    # kg/m^2 (area density over full chord 0..c)
    page_ref: str = "thesis p.23 (App. B)"


# ---------------------------------------------------------------------------
# Wing geometry and structural inputs (thesis p.10-11, p.23)
# ---------------------------------------------------------------------------

WING_GEOMETRY = {
    "span_b": 1.5,            # m (semi-span), thesis p.10, p.23
    "chord_c": 0.50,          # m, thesis p.10, p.23
    "airfoil": "NACA 0020",   # thesis p.10
    "wind_tunnel_ft": "5x7",  # thesis p.10 (no tunnel effects modelled)
    "x_ac": 0.125,            # m (aerodynamic centre from LE), thesis p.23
    "ysr": 0.50,              # m (control surface root), thesis p.11, p.23
    "yst": 1.00,              # m (control surface tip), thesis p.11, p.23
    "xs": 0.35,               # m (control surface LE from wing LE), thesis p.11, p.23
    "g_chord_fraction": 0.30, # control surface chord fraction (30%), thesis p.11, p.23
    "page_ref": "thesis p.10-11, p.23",
}

WING_SECTIONS: tuple[WingSection, ...] = (
    WingSection(
        name="inner",
        y_start=0.0,
        y_end=0.5,
        ei=4245.0,
        gj=79.5,
        xf=0.149,
        rho_a=0.256,
    ),
    WingSection(
        name="middle",
        y_start=0.5,
        y_end=1.0,
        ei=4870.0,
        gj=116.8,
        xf=0.184,
        rho_a=0.716,
    ),
    WingSection(
        name="outer",
        y_start=1.0,
        y_end=1.5,
        ei=4473.0,
        gj=103.9,
        xf=0.171,
        rho_a=0.270,
    ),
)

ACTUATOR_MASS_POINT = {
    "mass_kg": 0.38,     # kg, thesis p.23 (Table 4 p.12 lists 0.380 kg incl. stacks)
    "x_m": 0.30,         # m from LE, thesis p.23
    "y_m": 0.75,         # m from root (middle section), thesis p.23
    "section": "middle", # middle section xf = 0.184 m
    "page_ref": "thesis p.12, p.23",
}


# ---------------------------------------------------------------------------
# Printed Rayleigh-Ritz matrices (thesis p.24, 4 significant digits)
# ---------------------------------------------------------------------------

PRINTED_MATRICES = {
    "M": [
        [0.0687, 0.0481, 0.0101, 0.0066],
        [0.0481, 0.0363, 0.0066, 0.0046],
        [0.0101, 0.0066, 0.0032, 0.0021],
        [0.0066, 0.0046, 0.0021, 0.0015],
    ],
    # Printed as 1e4 * [[.5368, .8142, 0, 0], [.8142, 1.624, 0, 0],
    #                   [0, 0, .0067, .0070], [0, 0, .0070, .0095]]
    "K_struct": [
        [5368.0, 8142.0, 0.0, 0.0],
        [8142.0, 16240.0, 0.0, 0.0],
        [0.0, 0.0, 67.0, 70.0],
        [0.0, 0.0, 70.0, 95.0],
    ],
    "K_aero_coeff": [
        [0.0, 0.0, 0.0982, 0.0673],
        [0.0, 0.0, 0.0673, 0.0491],
        [0.0, 0.0, 0.0078, 0.0049],
        [0.0, 0.0, 0.0049, 0.0033],
    ],
    "C_aero_coeff": [
        [0.0673, 0.0491, 0.0, 0.0],
        [0.0491, 0.0374, 0.0, 0.0],
        [-0.0049, -0.0033, 0.0041, 0.0032],
        [-0.0033, -0.0024, 0.0032, 0.0026],
    ],
    "g_ctrl_U1": [-0.0581, -0.0304, -0.0089, -0.0045],
    "h_gust_U1": [-0.1924, -0.1203, -0.0172, -0.0096],
    "page_ref": "thesis p.24",
}


# ---------------------------------------------------------------------------
# Stage 01: Natural frequencies and FE model metadata (thesis p.11-13)
# ---------------------------------------------------------------------------

THESIS_MODAL_TABLE5 = {
    "fe_nastran": {
        "1st_bending": {
            "hz": 21.1,
            "thesis_label": "1st bending",
            "comment": "",
            "page_ref": "thesis p.13 (Table 5)",
        },
        "2nd_bending": {
            "hz": 104.9,
            "thesis_label": "2nd bending",
            "comment": "",
            "page_ref": "thesis p.13 (Table 5)",
        },
        "1st_torsion": {
            "hz": 246.7,
            "thesis_label": "'1st' torsion",
            "comment": "torsion poorly captured (LE spar / TE motion)",
            "page_ref": "thesis p.13 (Table 5)",
        },
        "2nd_torsion": {
            "hz": 250.1,
            "thesis_label": "'2nd' torsion",
            "comment": "",
            "page_ref": "thesis p.13 (Table 5)",
        },
    },
    # Ordered by ascending frequency (modes 1..4 of the 4-DOF RR model).
    # Note: thesis Table 5 lists them from highest to lowest and marks the mode
    # descriptions as "possible ...". Eigenvector energy analysis in Stage 01
    # checks the actual bending/torsion character of each mode.
    "analytical_rr_ascending": [
        {
            "rr_index": 1,
            "thesis_table_order": "4th listed",
            "hz": 16.9,
            "thesis_comment": "possible 1st bending",
            "page_ref": "thesis p.13 (Table 5)",
        },
        {
            "rr_index": 2,
            "thesis_table_order": "3rd listed",
            "hz": 49.7,
            "thesis_comment": "possible 1st torsion",
            "page_ref": "thesis p.13 (Table 5)",
        },
        {
            "rr_index": 3,
            "thesis_table_order": "2nd listed",
            "hz": 79.2,
            "thesis_comment": "possible 2nd bending",
            "page_ref": "thesis p.13 (Table 5)",
        },
        {
            "rr_index": 4,
            "thesis_table_order": "1st listed",
            "hz": 386.5,
            "thesis_comment": "possible 2nd torsion",
            "page_ref": "thesis p.13 (Table 5)",
        },
    ],
}

THESIS_FE_MODEL_SUMMARY = {
    "solver": "MSC Nastran/Patran SOL 103",
    "total_elements": 2892,
    "element_breakdown": {
        "skin_0.05mm": 2130,
        "inner_le_spar_0.6mm": 60,
        "middle_le_spar_0.5mm": 60,
        "outer_le_spar_0.5mm": 60,
        "inner_te_spar_0.2mm": 60,
        "middle_te_spar_0.5mm": 60,
        "outer_te_spar_0.4mm": 60,
        "ribs_0.5mm": 400,
        "actuator_point_mass_0.19kg": 2,
    },
    "materials": {
        "aluminium": {"E_gpa": 70.0, "nu": 0.30, "rho_kg_m3": 2800.0},
        "polyester": {"E_gpa": 2.0, "nu": 0.38, "rho_kg_m3": 1400.0},
    },
    "missing_details": (
        "Spar chordwise positions, rib count and spacing, and material "
        "assignment per component are not given in the thesis."
    ),
    "page_ref": "thesis p.11-12 (Tables 1-2)",
}


# ---------------------------------------------------------------------------
# Stage 02: Quasi-steady strip aerodynamics (thesis p.8, p.23)
# ---------------------------------------------------------------------------

STAGE02_AERO_TARGETS = {
    "model_type": "Quasi-steady strip theory with elliptical lift-curve slope",
    "a_max_rad_inv": 2.0 * math.pi,
    "a_max_expr": "2 * pi",
    "a1_formula": "a1(y) = a_max * sqrt(1 - (y / b)^2)",
    "b1_formula": "b1(y) = e * a1(y), with e = xf / c - 0.25",
    "a2_formula": "a2(y) = (a1(y) / pi) * (arccos(1 - 2*g) + 2*sqrt(g*(1 - g)))",
    "b2_formula": "b2(y) = -(a1(y) / pi) * (1 - g) * sqrt(g*(1 - g))",
    "rho_kg_m3": 1.225,
    "m_thetadot": -1.2,
    "g_chord_fraction": 0.30,
    "u_min_ms": 0.0,
    "u_step_ms": 0.5,
    "u_max_ms": 100.0,
    "page_ref": "thesis p.8 (Eq.9-10), p.23",
}


# ---------------------------------------------------------------------------
# Stage 03: Flutter targets (thesis p.1, p.10, p.14-17)
# ---------------------------------------------------------------------------

STAGE03_FLUTTER_TARGETS = {
    "open_loop_flutter_speed_ms": 67.8,
    "open_loop_flutter_speed_ref": "thesis p.1, p.10",
    "open_loop_flutter_freq_hz": 30.3,
    "open_loop_flutter_period_s": 0.033,
    "open_loop_flutter_freq_ref": "thesis p.17",
    "closed_loop_flutter_free_min_ms": 0.0,
    "closed_loop_flutter_free_max_ms": 100.0,
    "closed_loop_ref": "thesis p.1, p.14-15 (Fig. 8-9)",
    "flow_regime": "Incompressible (M < 0.3)",
    "eigenvalue_solver_thesis": "MATLAB polyeig (Eq.2)",
}


# ---------------------------------------------------------------------------
# Stage 04: Control targets (thesis p.1, p.9-10, p.16-17, p.19-20)
# ---------------------------------------------------------------------------

STAGE04_CONTROL_TARGETS = {
    "state_dim_n": 8,
    "input_dim_m": 2,
    "inputs": ["delta (control surface deflection)", "wg (vertical gust velocity)"],
    "lqr_q": "I (8x8 identity)",
    "lqr_r": "scalar (1x1) scaled by factor; gain recomputed at each airspeed U",
    "ssm_gust_type": "1-cos vertical gust",
    "ssm_gust_duration_s": 1.0,
    "ssm_gust_amplitude_ms": 5.0,
    "ssm_speed_percent_flutter": 125.0,
    "ssm_r_scale_min_rate": 1000.0,
    "ssm_min_control_rate_deg_s": 18.2,
    "ssm_ref": "thesis p.1, p.16 (Fig. 10)",
    "asm_vg_duration_s": 0.25,
    "asm_vg_amplitude_ms": 1.0,
    "asm_lg_duration_s": 0.5,
    "asm_lg_amplitude_ms": 10.0,
    "asm_speed_below_flutter_ms": 2.8,
    "asm_ref": "thesis p.1, p.16-17 (Fig. 11-12)",
    "asm_caveat": "Open-loop ASM simulation showed numerical instability (thesis p.17)",
    "observability_note": (
        "Controllability shown by simulation only; observability not assessed "
        "(thesis p.16); LQG recommended for future work (thesis p.1, p.19-20)."
    ),
    "page_ref": "thesis p.1, p.9-10, p.16-17, p.19-20",
}


# ---------------------------------------------------------------------------
# Stage 05: Actuator targets (thesis p.5, p.11-12)
# ---------------------------------------------------------------------------

STAGE05_ACTUATOR_TARGETS = {
    "type": "Piezoelectric stack trailing-edge actuator",
    "gamma_max_deg": 0.5,        # +/- 0.5 deg, thesis p.11 Table 3
    "a_t_max_mm": 0.5,           # +/- 0.5 mm, thesis p.11 Table 3
    "delta_max_deg": 20.0,       # +/- 20 deg (set arbitrarily), thesis p.11 Table 3
    "b_t_mm": 1.737,             # mm (reported as derived from delta_max), thesis p.11 Table 3
    "g_chord_fraction": 0.30,    # 30%, thesis p.11 Table 3
    "kinematics_formula": "delta = arctan(a_t / b_t)",
    "kinematics_ref": "thesis p.5",
    "stack_mass_kg": 0.033,      # kg each, thesis p.12 Table 4
    "actuator_total_mass_kg": 0.380,  # kg incl. stacks, thesis p.12 Table 4
    "missing_data": (
        "No stack voltage, blocked force, stiffness, or bandwidth data are "
        "reported in the thesis."
    ),
    "page_ref": "thesis p.5, p.11-12 (Tables 3-4)",
}
