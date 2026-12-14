"""Section properties stage: spanwise beam strips from prescribed spar sections."""

from __future__ import annotations

from pathlib import Path

from afs_wing.pipeline.outputs import SectionPropertiesOutput, SectionStripOutput
from afs_wing.schema.wing import PrescribedBeamSectionDims, WingConfig


def run_section_properties(
    config: WingConfig,
    upstream: dict[str, Path],
    out_dir: Path,
) -> SectionPropertiesOutput:
    out_dir.mkdir(parents=True, exist_ok=True)

    strips: list[SectionStripOutput] = []
    for idx, spar in enumerate(config.spars):
        sec = spar.section
        if not isinstance(sec, PrescribedBeamSectionDims):
            out = SectionPropertiesOutput(
                status="not_implemented",
                message="Only prescribed_beam_section spars are supported in PR 1b.",
            )
            (out_dir / "section_properties.json").write_text(
                out.model_dump_json(indent=2) + "\n", encoding="utf-8"
            )
            return out
        default_names = ("inner", "middle", "outer")
        strip_name = default_names[idx] if idx < len(default_names) else f"spar_{idx}"
        strips.append(
            SectionStripOutput(
                name=strip_name,
                y_start_m=spar.y_start_m,
                y_end_m=spar.y_end_m,
                flexural_axis_x_m=sec.flexural_axis_x_m,
                ei_nm2=sec.ei_nm2,
                gj_nm2_rad=sec.gj_nm2_rad,
                rho_a_kg_m2=sec.rho_a_kg_m2,
            )
        )

    strips_sorted = sorted(strips, key=lambda s: s.y_start_m)
    out = SectionPropertiesOutput(status="ok", strips=strips_sorted)
    (out_dir / "section_properties.json").write_text(out.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return out