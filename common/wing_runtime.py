"""Optional active wing preset for pipeline-driven modal analysis."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from common.thesis_data import (
    ACTUATOR_MASS_POINT,
    WING_GEOMETRY,
    WING_SECTIONS,
    WingSection,
)

if TYPE_CHECKING:
    from afs_wing.pipeline.outputs import SectionStripOutput
    from afs_wing.schema.wing import WingConfig


@dataclass(frozen=True)
class ActiveWing:
    sections: tuple[WingSection, ...]
    span_b: float
    chord_c: float
    actuator_mass_kg: float
    actuator_x_m: float
    actuator_y_m: float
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


def activate_from_config(config: WingConfig, strips: list[SectionStripOutput]) -> ActiveWing:
    global _active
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
    _active = ActiveWing(
        sections=sections,
        span_b=config.planform.span_m,
        chord_c=config.planform.root_chord_m,
        actuator_mass_kg=config.actuator.mass_kg,
        actuator_x_m=config.actuator.x_m,
        actuator_y_m=config.actuator.y_m,
        beam_n_elements=config.analysis.beam_n_elements,
        n_modes=config.analysis.n_modes,
        run_mystran=config.analysis.run_mystran,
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
    return {
        "span_b": a.span_b,
        "chord_c": a.chord_c,
        "airfoil": a.airfoil,
        "wind_tunnel_ft": WING_GEOMETRY.get("wind_tunnel_ft", ""),
        "x_ac": WING_GEOMETRY["x_ac"],
        "ysr": a.control_surface["ysr"],
        "yst": a.control_surface["yst"],
        "xs": a.control_surface["xs"],
        "g_chord_fraction": a.control_surface["g_chord_fraction"],
        "page_ref": "wing configuration",
    }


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


def chosen_beam_n_elements() -> int:
    a = get()
    return a.beam_n_elements if a else 96


def beam_mesh_divisor() -> int:
    n = len(sections_or_default())
    return max(n, 1)