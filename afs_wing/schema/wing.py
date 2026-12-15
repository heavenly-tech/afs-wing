"""Wing configuration schema (pydantic v2, SI units in field names / descriptions)."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from afs_wing.schema.boundary import RootBoundary

PLACEHOLDER = "REPLACE_ME"


class Meta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, description="Wing preset identifier (used for build/ output folder).")
    description: str = Field(..., min_length=1)
    author: str = Field(..., min_length=1)

    @field_validator("name", "description", "author")
    @classmethod
    def _no_placeholder(cls, v: str) -> str:
        if PLACEHOLDER in v or not v.strip():
            raise ValueError("must be filled with a real value (not REPLACE_ME or blank)")
        return v.strip()


class TwistStation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    y_m: float = Field(..., ge=0.0, description="Spanwise station from root (m).")
    twist_deg: float = Field(..., description="Geometric twist at station (deg).")


class Planform(BaseModel):
    model_config = ConfigDict(extra="forbid")

    span_m: float = Field(..., gt=0.0, description="Semi-span from root to tip (m).")
    root_chord_m: float = Field(..., gt=0.0)
    tip_chord_m: float = Field(..., gt=0.0)
    sweep_deg: float = Field(..., description="Leading-edge sweep angle (deg).")
    dihedral_deg: float = Field(..., description="Dihedral angle (deg).")
    twist_distribution: list[TwistStation] = Field(
        ...,
        min_length=1,
        description="At least root and tip twist stations (m, deg).",
    )


class AirfoilStation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    y_m: float = Field(..., ge=0.0)
    naca_code: str | None = Field(default=None, description='e.g. "0020" for NACA 0020')
    coordinate_file: str | None = Field(
        default=None,
        description="Path to airfoil coordinate file (Selig format), relative to wing YAML.",
    )

    @model_validator(mode="after")
    def _one_of_naca_or_file(self) -> AirfoilStation:
        if (self.naca_code is None) == (self.coordinate_file is None):
            raise ValueError("exactly one of naca_code or coordinate_file must be set")
        if self.naca_code is not None and PLACEHOLDER in self.naca_code:
            raise ValueError("naca_code must be filled")
        if self.coordinate_file is not None and PLACEHOLDER in self.coordinate_file:
            raise ValueError("coordinate_file must be filled")
        return self


class Material(BaseModel):
    model_config = ConfigDict(extra="forbid")

    E_pa: float = Field(..., gt=0.0, description="Young's modulus (Pa).")
    rho_kg_m3: float = Field(..., gt=0.0, description="Density (kg/m³).")
    nu: float | None = Field(default=None, gt=0.0, lt=0.5)
    G_pa: float | None = Field(default=None, gt=0.0, description="Shear modulus (Pa); optional if nu given.")
    yield_strength_pa: float | None = Field(default=None, gt=0.0)
    ultimate_strength_pa: float | None = Field(default=None, gt=0.0)

    @model_validator(mode="after")
    def _g_or_nu(self) -> Material:
        if self.G_pa is None and self.nu is None:
            raise ValueError("material must provide G_pa or nu")
        return self


class PrescribedBeamSectionDims(BaseModel):
    """Lumped beam properties for a span segment (legacy / reference presets)."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["prescribed_beam_section"] = "prescribed_beam_section"
    ei_nm2: float = Field(..., gt=0.0, description="Bending stiffness EI (N·m²).")
    gj_nm2_rad: float = Field(..., gt=0.0, description="Torsional stiffness GJ (N·m²/rad).")
    flexural_axis_x_m: float = Field(
        ...,
        ge=0.0,
        description="Flexural axis x from leading edge (m).",
    )
    rho_a_kg_m2: float = Field(
        ...,
        gt=0.0,
        description="Mass per unit span integrated over chord (kg/m).",
    )


SparSectionDims = PrescribedBeamSectionDims


class Spar(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x_over_c: float = Field(..., ge=0.0, le=1.0, description="Chordwise spar position x/c.")
    y_start_m: float = Field(..., ge=0.0, description="Spanwise start from root (m).")
    y_end_m: float = Field(..., gt=0.0, description="Spanwise end from root (m).")
    section: SparSectionDims
    material_ref: str = Field(..., min_length=1)

    @field_validator("material_ref")
    @classmethod
    def _mat_ref(cls, v: str) -> str:
        if PLACEHOLDER in v:
            raise ValueError("material_ref must be filled")
        return v


class Rib(BaseModel):
    model_config = ConfigDict(extra="forbid")

    y_m: float = Field(..., ge=0.0, description="Spanwise rib station from root (m).")
    thickness_m: float = Field(..., gt=0.0, description="Rib plate thickness (m).")
    material_ref: str = Field(..., min_length=1)

    @field_validator("material_ref")
    @classmethod
    def _mat_ref(cls, v: str) -> str:
        if PLACEHOLDER in v:
            raise ValueError("material_ref must be filled")
        return v


class Skin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thickness_m: float = Field(..., ge=0.0, description="Skin thickness (m); 0 until lofting is implemented.")
    material_ref: str = Field(..., min_length=1)

    @field_validator("material_ref")
    @classmethod
    def _mat_ref(cls, v: str) -> str:
        if PLACEHOLDER in v:
            raise ValueError("material_ref must be filled")
        return v


class Inertia6(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ixx_kg_m2: float = Field(..., gt=0.0)
    iyy_kg_m2: float = Field(..., gt=0.0)
    izz_kg_m2: float = Field(..., gt=0.0)
    ixy_kg_m2: float = 0.0
    ixz_kg_m2: float = 0.0
    iyz_kg_m2: float = 0.0


class PointMass(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mass_kg: float = Field(..., gt=0.0)
    x_m: float = Field(..., ge=0.0, description="x from leading edge (m).")
    y_m: float = Field(..., ge=0.0, description="Spanwise location from root (m).")
    inertia: Inertia6 | None = None
    label: str = Field(..., min_length=1)

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        if PLACEHOLDER in v:
            raise ValueError("label must be filled")
        return v


class ControlSurface(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hinge_x_over_c: float = Field(..., ge=0.0, le=1.0)
    y_start_m: float = Field(..., ge=0.0)
    y_end_m: float = Field(..., gt=0.0)
    chord_fraction: float = Field(..., gt=0.0, lt=1.0, description="Control surface chord / wing chord.")


class Actuator(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mass_kg: float = Field(..., gt=0.0)
    x_m: float = Field(..., ge=0.0)
    y_m: float = Field(..., ge=0.0)
    stiffness_nm_rad: float | None = Field(
        default=None,
        gt=0.0,
        description="Optional series stiffness at the hinge (N·m/rad).",
    )
    bandwidth_hz: float | None = Field(default=None, gt=0.0)
    max_rate_deg_s: float | None = Field(default=None, gt=0.0)
    max_deflection_deg: float | None = Field(default=None, gt=0.0)


class Flow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rho_kg_m3: float = Field(..., gt=0.0, description="Air density (kg/m³).")
    u_min_m_s: float = Field(..., ge=0.0)
    u_max_m_s: float = Field(..., gt=0.0)
    mach_max: float = Field(..., gt=0.0, description="Maximum Mach number for aero model validity.")


class Analysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    beam_n_elements: int = Field(
        ...,
        ge=3,
        description="1-D beam mesh element count (positive multiple of lumped section count).",
    )
    n_modes: int = Field(..., ge=1, description="Number of structural modes to compute.")
    run_mystran: bool = Field(..., description="Whether to invoke MYSTRAN SOL 103 when available.")
    include_thesis_table5_reference: bool = Field(
        default=False,
        description="Add thesis Table 5 analytical Hz as a labelled reference column in comparison outputs.",
    )
    include_thesis_fe_model_summary: bool = Field(
        default=False,
        description="Embed thesis MSC Nastran FE model metadata (structure summary + Typst report section).",
    )
    emit_rr_printed_matrix_diagnostics: bool = Field(
        default=False,
        description="Run Rayleigh–Ritz solve on thesis p.24 printed matrices (diagnostic only).",
    )
    full_mesh_convergence_study: bool = Field(
        default=False,
        description="Run beam FE mesh refinement sweep (CONVERGENCE_MESHES); off for minimal test wings.",
    )
    ke_dominant_mode_labeling: bool = Field(
        default=True,
        description="Label modes by KE≥70% bending/torsion or coupled_N; when false, use shape-based ordinals.",
    )


class WingConfig(BaseModel):
    """Complete wing preset consumed by the staged pipeline."""

    model_config = ConfigDict(extra="forbid")

    meta: Meta
    planform: Planform
    airfoil: list[AirfoilStation]
    spars: list[Spar]
    ribs: list[Rib]
    skin: Skin
    materials: dict[str, Material]
    point_masses: list[PointMass]
    control_surface: ControlSurface
    actuator: Actuator
    boundary: RootBoundary
    flow: Flow
    analysis: Analysis

    @model_validator(mode="after")
    def _physical_sanity(self) -> WingConfig:
        span = self.planform.span_m
        c_root = self.planform.root_chord_m
        c_tip = self.planform.tip_chord_m

        for st in self.planform.twist_distribution:
            if st.y_m > span:
                raise ValueError(f"twist station y={st.y_m} m exceeds semi-span {span} m")

        for af in self.airfoil:
            if af.y_m > span:
                raise ValueError(f"airfoil station y={af.y_m} m exceeds semi-span")

        for rib in self.ribs:
            if rib.y_m > span:
                raise ValueError(f"rib at y={rib.y_m} m exceeds semi-span")

        if self.control_surface.y_end_m > span:
            raise ValueError("control_surface.y_end_m exceeds semi-span")
        if self.control_surface.y_start_m >= self.control_surface.y_end_m:
            raise ValueError("control_surface span range empty")

        if self.actuator.y_m > span:
            raise ValueError("actuator.y_m exceeds semi-span")
        if self.actuator.x_m > c_root:
            raise ValueError("actuator.x_m beyond root chord (planform check at root)")

        for pm in self.point_masses:
            if pm.y_m > span:
                raise ValueError(f"point_mass {pm.label!r} y exceeds semi-span")
            if pm.x_m > max(c_root, c_tip):
                raise ValueError(f"point_mass {pm.label!r} x beyond chord")

        refs: set[str] = set()
        for name in self.materials:
            if PLACEHOLDER in name:
                raise ValueError("material name must not be REPLACE_ME")
            refs.add(name)
        for sp in self.spars:
            if sp.material_ref not in refs:
                raise ValueError(f"spar material_ref {sp.material_ref!r} not in materials")
            if sp.y_start_m >= sp.y_end_m:
                raise ValueError("spar span range empty")
            if sp.y_end_m > span:
                raise ValueError("spar y_end_m exceeds semi-span")
        for rib in self.ribs:
            if rib.material_ref not in refs:
                raise ValueError(f"rib material_ref {rib.material_ref!r} not in materials")

        if self.skin.material_ref not in refs:
            raise ValueError("skin.material_ref not in materials")

        # At fixed x/c, spar span ranges must not overlap or leave internal gaps.
        by_x: dict[float, list[Spar]] = {}
        for sp in self.spars:
            by_x.setdefault(round(sp.x_over_c, 9), []).append(sp)
        for x_c, group in by_x.items():
            group_sorted = sorted(group, key=lambda s: s.y_start_m)
            for a, b in zip(group_sorted, group_sorted[1:]):
                if a.y_end_m > b.y_start_m + 1e-9:
                    raise ValueError(f"spars overlap at x/c={x_c} over y={b.y_start_m}")
                if b.y_start_m > a.y_end_m + 1e-9:
                    raise ValueError(f"spars gap at x/c={x_c} between y={a.y_end_m} and y={b.y_start_m}")

        if self.flow.u_max_m_s <= self.flow.u_min_m_s:
            raise ValueError("flow.u_max_m_s must exceed u_min_m_s")

        return self

    def chord_at(self, y_m: float) -> float:
        """Linear taper chord at span station."""
        span = self.planform.span_m
        if span <= 0:
            return self.planform.root_chord_m
        eta = min(max(y_m / span, 0.0), 1.0)
        return self.planform.root_chord_m + eta * (self.planform.tip_chord_m - self.planform.root_chord_m)