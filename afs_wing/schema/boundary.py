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
    k_transverse_nm: float = Field(
        ...,
        gt=0.0,
        description="Root translational spring along beam bending DOF (N/m).",
    )
    k_rotation_nm_rad: float = Field(
        ...,
        gt=0.0,
        description="Root rotational spring about the torsion/bending axis (N·m/rad).",
    )


RootBoundary = Annotated[
    ClampedRootBoundary | RootSpringBoundary,
    Field(discriminator="type"),
]