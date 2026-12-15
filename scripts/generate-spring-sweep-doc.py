#!/usr/bin/env python3
"""Regenerate the root-spring sweep table in docs/REPRODUCIBILITY.md."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STRUCT = ROOT / "01-structure" / "src"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(STRUCT))

from afs_wing.loaders import load_wing_config  # noqa: E402
from afs_wing.pipeline.stages.section_properties import run_section_properties  # noqa: E402
from afs_wing.schema.boundary import RootSpringBoundary  # noqa: E402
from common import wing_runtime  # noqa: E402
from structure.beam_fe import solve_beam_fe  # noqa: E402
from structure.beam_fe import assemble_beam_fe  # noqa: E402
from structure.independent_spring_reference import (  # noqa: E402
    RefSection,
    k_w_reference_from_sections,
    reference_first_mode_hz_unclamped,
    spring_sweep_ratios,
)

BEGIN = "<!-- spring-sweep-begin -->"
END = "<!-- spring-sweep-end -->"
DOC = ROOT / "docs" / "REPRODUCIBILITY.md"
N_REF = 12
N_PROD = 96
_SEC = ROOT / ".cache" / "spring-sweep-sections"


def _activate(kw: float, ks: float, kt: float) -> None:
    cfg = load_wing_config(ROOT / "wings" / "thesis.yaml")
    cfg = cfg.model_copy(
        update={
            "boundary": RootSpringBoundary(
                type="root_springs",
                k_bending_transverse_nm=kw,
                k_bending_slope_nm_rad=ks,
                k_torsion_nm_rad=kt,
            )
        }
    )
    wing_runtime.clear()
    _SEC.mkdir(parents=True, exist_ok=True)
    sec = run_section_properties(cfg, {}, _SEC)
    wing_runtime.activate_from_config(cfg, sec.strips)


def _ratio_label(ratio: float) -> str:
    if ratio == 10**7.9:
        return "`10^7.9` (~`7.94×10^7`)"
    return f"`{ratio:g}`"


def _ref_sections() -> tuple[RefSection, ...]:
    cfg = load_wing_config(ROOT / "wings" / "thesis.yaml")
    sec = run_section_properties(cfg, {}, _SEC)
    return tuple(
        RefSection(
            s.y_start_m,
            s.y_end_m,
            s.ei_nm2,
            s.gj_nm2_rad,
            s.flexural_axis_x_m,
            s.rho_a_kg_m2,
        )
        for s in sec.strips
    )


def main() -> None:
    import numpy as np

    ref_sections = _ref_sections()
    y12 = np.linspace(0.0, 1.5, N_REF + 1)
    k_w = k_w_reference_from_sections(y12, ref_sections)
    lines = [
        "| `k / k_w,ref` | Independent mpmath @ n=12 (Hz) | `beam_fe` @ n=12 (Hz) | `beam_fe` @ n=96 (Hz) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for ratio in spring_sweep_ratios():
        k = ratio * k_w
        ref_hz = reference_first_mode_hz_unclamped(
            n_elements=N_REF, kw=k, ks=k, kt_spring=1.0, sections=ref_sections
        )
        _activate(k, k, 1.0)
        prod12 = float(solve_beam_fe(n_elements=N_REF, n_modes=3).modes[0].frequency_hz)
        prod96 = float(solve_beam_fe(n_elements=N_PROD, n_modes=3).modes[0].frequency_hz)
        wing_runtime.clear()
        lines.append(
            f"| {_ratio_label(ratio)} | {ref_hz:.6f} | {prod12:.6f} | {prod96:.6f} |"
        )

    block = "\n".join(lines) + "\n"
    text = DOC.read_text(encoding="utf-8")
    if BEGIN not in text or END not in text:
        raise SystemExit(f"missing {BEGIN} / {END} markers in {DOC}")
    pre, rest = text.split(BEGIN, 1)
    _old, post = rest.split(END, 1)
    DOC.write_text(pre + BEGIN + "\n" + block + END + post, encoding="utf-8")
    print(f"Updated spring sweep table in {DOC}")


if __name__ == "__main__":
    os.environ.setdefault("PYTHONPATH", str(ROOT))
    main()