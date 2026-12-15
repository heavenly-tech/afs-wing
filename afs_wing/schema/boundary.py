"""Root boundary condition models (discriminated union)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field


class ClampedRootBoundary(BaseModel):
    """Cantilever: w = w' = theta = 0 at y = 0."""

    type: Literal["clamped"] = "clamped"


class RootSpringBoundary(BaseModel):
    """Finite root stiffness (e.g. tunnel mount compliance)."""

    type: Literal["root_springs"] = "root_springs"
    k_bending_transverse_nm: float = Field(
        ...,
        gt=0.0,
        description="Root translational spring along bending DOF w (N/m).",
    )
    k_bending_slope_nm_rad: float = Field(
        ...,
        gt=0.0,
        description="Root rotational spring on bending slope w' (N·m/rad).",
    )
    k_torsion_nm_rad: float = Field(
        ...,
        gt=0.0,
        description="Root rotational spring on torsion DOF theta (N·m/rad).",
    )


RootBoundary = Annotated[
    ClampedRootBoundary | RootSpringBoundary,
    Field(discriminator="type"),
]