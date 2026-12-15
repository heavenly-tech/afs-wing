"""Optional active wing preset for pipeline-driven modal analysis."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from common.thesis_data import (
    ACTUATOR_MASS_POINT,
    WING_GEOMETRY,
    WING_SECTIONS,
    WingSection,
)

if TYPE_CHECKING:
    from afs_wing.pipeline.outputs import SectionStripOutput
    from afs_wing.schema.boundary import RootBoundary
    from afs_wing.schema.wing import PointMass, WingConfig


@dataclass(frozen=True)
class RuntimePointMass:
    mass_kg: float
    x_m: float
    y_m: float
    label: str


@dataclass(frozen=True)
class RuntimeRootSprings:
    k_bending_transverse_nm: float
    k_bending_slope_nm_rad: float
    k_torsion_nm_rad: float


@dataclass(frozen=True)
class ActiveWing:
    preset_name: str
    include_thesis_table5_reference: bool
    include_thesis_fe_model_summary: bool
    emit_rr_printed_matrix_diagnostics: bool
    full_mesh_convergence_study: bool
    ke_dominant_mode_labeling: bool
    sections: tuple[WingSection, ...]
    span_b: float
    chord_c: float
    actuator_mass_kg: float
    actuator_x_m: float
    actuator_y_m: float
    point_masses: tuple[RuntimePointMass, ...]
    boundary_type: Literal["clamped", "root_springs"]
    root_springs: RuntimeRootSprings | None
    beam_n_elements: int
    n_modes: int
    run_mystran: bool
    airfoil: str
    control_surface: dict


_active: ActiveWing | None = None


def get() -> ActiveWing | None:
    return _active


def clear() -> None:
    global _active
    _active = None


def include_thesis_table5_reference() -> bool:
    a = get()
    return bool(a and a.include_thesis_table5_reference)


def include_thesis_fe_model_summary() -> bool:
    a = get()
    return bool(a and a.include_thesis_fe_model_summary)


def emit_rr_printed_matrix_diagnostics() -> bool:
    a = get()
    return bool(a and a.emit_rr_printed_matrix_diagnostics)


def full_mesh_convergence_study() -> bool:
    a = get()
    return bool(a and a.full_mesh_convergence_study)


def ke_dominant_mode_labeling() -> bool:
    a = get()
    return True if a is None else a.ke_dominant_mode_labeling


def assert_supported_config(config: WingConfig) -> None:
    """Fail fast on validated YAML fields the 1-D pipeline does not consume yet."""
    from afs_wing.schema.boundary import RootSpringBoundary

    pf = config.planform
    if abs(pf.sweep_deg) > 1e-12 or abs(pf.dihedral_deg) > 1e-12:
        raise NotImplementedError("planform sweep_deg and dihedral_deg are not yet supported by the beam pipeline")
    twist_vals = [st.twist_deg for st in pf.twist_distribution]
    if any(abs(t) > 1e-12 for t in twist_vals):
        raise NotImplementedError("planform twist_distribution is not yet supported by the beam pipeline")
    if abs(pf.tip_chord_m - pf.root_chord_m) > 1e-12:
        raise NotImplementedError("planform taper (root_chord != tip_chord) is not yet supported")
    if len(config.airfoil) != 1:
        raise NotImplementedError("only a single airfoil station is supported until spanwise lofting exists")
    if config.ribs:
        raise NotImplementedError("ribs are validated but not yet used by section_properties")
    if config.skin.thickness_m > 0:
        raise NotImplementedError("skin thickness > 0 is not yet used (prescribed_beam_section spars only)")
    unused_mats = set(config.materials) - {sp.material_ref for sp in config.spars}
    if unused_mats:
        raise NotImplementedError(
            f"materials {sorted(unused_mats)!r} are not referenced by spars; geometric material use is not implemented"
        )
    for pm in config.point_masses:
        if pm.inertia is not None:
            i = pm.inertia
            if any(
                v != 0.0
                for v in (i.ixx_kg_m2, i.iyy_kg_m2, i.izz_kg_m2, i.ixy_kg_m2, i.ixz_kg_m2, i.iyz_kg_m2)
            ):
                raise NotImplementedError(
                    "point_mass inertia6 is not yet supported (omit the inertia field entirely)"
                )
    if isinstance(config.boundary, RootSpringBoundary):
        pass  # beam FE implements; RR/MYSTRAN may raise at solve time


def activate_from_config(config: WingConfig, strips: list[SectionStripOutput]) -> ActiveWing:
    global _active
    assert_supported_config(config)
    sections = tuple(
        WingSection(
            name=s.name,
            y_start=s.y_start_m,
            y_end=s.y_end_m,
            ei=s.ei_nm2,
            gj=s.gj_nm2_rad,
            xf=s.flexural_axis_x_m,
            rho_a=s.rho_a_kg_m2,
            page_ref="wing configuration",
        )
        for s in strips
    )
    af = config.airfoil[0].naca_code or "coordinates"
    naca = f"NACA {af}" if config.airfoil[0].naca_code else "profile file"
    cs = config.control_surface
    point_masses = tuple(
        RuntimePointMass(mass_kg=pm.mass_kg, x_m=pm.x_m, y_m=pm.y_m, label=pm.label)
        for pm in config.point_masses
    )
    springs: RuntimeRootSprings | None = None
    btype: Literal["clamped", "root_springs"] = "clamped"
    from afs_wing.schema.boundary import RootSpringBoundary

    if isinstance(config.boundary, RootSpringBoundary):
        btype = "root_springs"
        springs = RuntimeRootSprings(
            k_bending_transverse_nm=config.boundary.k_bending_transverse_nm,
            k_bending_slope_nm_rad=config.boundary.k_bending_slope_nm_rad,
            k_torsion_nm_rad=config.boundary.k_torsion_nm_rad,
        )
    ann = config.analysis
    _active = ActiveWing(
        preset_name=config.meta.name,
        include_thesis_table5_reference=ann.include_thesis_table5_reference,
        include_thesis_fe_model_summary=ann.include_thesis_fe_model_summary,
        emit_rr_printed_matrix_diagnostics=ann.emit_rr_printed_matrix_diagnostics,
        full_mesh_convergence_study=ann.full_mesh_convergence_study,
        ke_dominant_mode_labeling=ann.ke_dominant_mode_labeling,
        sections=sections,
        span_b=config.planform.span_m,
        chord_c=config.planform.root_chord_m,
        actuator_mass_kg=config.actuator.mass_kg,
        actuator_x_m=config.actuator.x_m,
        actuator_y_m=config.actuator.y_m,
        point_masses=point_masses,
        boundary_type=btype,
        root_springs=springs,
        beam_n_elements=ann.beam_n_elements,
        n_modes=ann.n_modes,
        run_mystran=ann.run_mystran,
        airfoil=naca,
        control_surface={
            "ysr": cs.y_start_m,
            "yst": cs.y_end_m,
            "xs": cs.hinge_x_over_c * config.planform.root_chord_m,
            "g_chord_fraction": cs.chord_fraction,
        },
    )
    return _active


def sections_or_default() -> tuple[WingSection, ...]:
    a = get()
    return a.sections if a else WING_SECTIONS


def geometry_or_default() -> dict:
    a = get()
    if not a:
        return WING_GEOMETRY
    geo: dict = {
        "span_b": a.span_b,
        "chord_c": a.chord_c,
        "airfoil": a.airfoil,
        "ysr": a.control_surface["ysr"],
        "yst": a.control_surface["yst"],
        "xs": a.control_surface["xs"],
        "g_chord_fraction": a.control_surface["g_chord_fraction"],
        "page_ref": "wing configuration",
    }
    if a.include_thesis_fe_model_summary:
        geo["wind_tunnel_ft"] = WING_GEOMETRY.get("wind_tunnel_ft", "")
        geo["x_ac"] = WING_GEOMETRY["x_ac"]
    return geo


def actuator_or_default() -> dict:
    a = get()
    if not a:
        return ACTUATOR_MASS_POINT
    return {
        "mass_kg": a.actuator_mass_kg,
        "x_m": a.actuator_x_m,
        "y_m": a.actuator_y_m,
        "section": "from_config",
        "page_ref": "wing configuration",
    }


def point_masses_or_default() -> tuple[RuntimePointMass, ...]:
    a = get()
    return a.point_masses if a else ()


def boundary_type() -> str:
    a = get()
    return a.boundary_type if a else "clamped"


def root_springs_or_default() -> RuntimeRootSprings | None:
    a = get()
    return a.root_springs if a else None


def chosen_beam_n_elements() -> int:
    a = get()
    return a.beam_n_elements if a else 96


def chosen_n_modes() -> int:
    a = get()
    return a.n_modes if a else 10


def beam_mesh_divisor() -> int:
    n = len(sections_or_default())
    return max(n, 1)