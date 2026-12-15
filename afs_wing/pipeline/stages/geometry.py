"""Geometry stage: planform reference quantities."""

from __future__ import annotations

from pathlib import Path

from afs_wing.pipeline.outputs import GeometryOutput
from afs_wing.schema.wing import WingConfig


def run_geometry(config: WingConfig, _upstream: dict[str, Path], out_dir: Path) -> GeometryOutput:
    out_dir.mkdir(parents=True, exist_ok=True)
    b = config.planform.span_m
    c_r = config.planform.root_chord_m
    c_t = config.planform.tip_chord_m
    # Trapezoidal semi-wing area
    area = 0.5 * (c_r + c_t) * b
    out = GeometryOutput(
        semi_span_m=b,
        root_chord_m=c_r,
        tip_chord_m=c_t,
        reference_area_m2=area,
    )
    (out_dir / "geometry.json").write_text(out.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return out