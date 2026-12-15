"""Pydantic output models for pipeline stages."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StageStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "not_implemented", "skipped"]
    message: str = ""


class GeometryOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    semi_span_m: float
    root_chord_m: float
    tip_chord_m: float
    reference_area_m2: float = Field(description="Trapezoidal wing reference area (both sides, m²).")


class SectionStripOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    y_start_m: float
    y_end_m: float
    flexural_axis_x_m: float
    ei_nm2: float
    gj_nm2_rad: float
    rho_a_kg_m2: float


class SectionPropertiesOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "not_implemented"]
    strips: list[SectionStripOutput] = Field(default_factory=list)
    message: str = ""


class StructureModalOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "not_implemented", "failed"]
    results_dir: str | None = None
    message: str = ""
    summary_keys: list[str] = Field(default_factory=list)


class StubStageOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["not_implemented"] = "not_implemented"
    message: str = "Stage not implemented in this release."
    payload: dict[str, Any] = Field(default_factory=dict)