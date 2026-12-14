#!/usr/bin/env python3
"""Kepler repro lines: perturb2 springs, p_ei11 (n_modes 10/12), q_tip_nm40 table."""

from __future__ import annotations

import math
import sys
from pathlib import Path

from scipy.linalg import eigh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "02-analytical" / "src"))
sys.path.insert(0, str(ROOT / "01-structure" / "src"))

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.stages.section_properties import run_section_properties
from afs_wing.schema.boundary import RootSpringBoundary
from afs_wing.schema.wing import PointMass, WingConfig
from analytical.rayleigh_ritz import solve_rayleigh_ritz_rebuilt
from common import wing_runtime
from pipeline.modal_pipeline import _build_comparison_rows, _write_comparison_md
from structure.beam_fe import assemble_beam_fe, solve_beam_fe
from structure.mystran_model import MystranResult

THESIS = ROOT / "wings" / "thesis.yaml"
_SEC = Path("/tmp/afs-wing-kepler-repro")


def _activate(cfg: WingConfig) -> None:
    wing_runtime.clear()
    sec = run_section_properties(cfg, {}, _SEC)
    wing_runtime.activate_from_config(cfg, sec.strips)


def _scaled_cfg(
    *,
    ei_factor: float = 1.0,
    gj_factor: float = 1.0,
    n_modes: int = 10,
    point_masses: list | None = None,
    boundary: object | None = None,
) -> WingConfig:
    cfg = load_wing_config(THESIS)
    spars = []
    for sp in cfg.spars:
        sec = sp.section.model_copy(
            update={
                "ei_nm2": sp.section.ei_nm2 * ei_factor,
                "gj_nm2_rad": sp.section.gj_nm2_rad * gj_factor,
            }
        )
        spars.append(sp.model_copy(update={"section": sec}))
    updates: dict = {
        "spars": spars,
        "analysis": cfg.analysis.model_copy(update={"n_modes": n_modes, "run_mystran": False}),
    }
    if point_masses is not None:
        updates["point_masses"] = point_masses
    if boundary is not None:
        updates["boundary"] = boundary
    return cfg.model_copy(update=updates)


def _kepler_true_first5(kw: float, ks: float, kt: float) -> list[float]:
    assembled = assemble_beam_fe(n_elements=96)
    k = assembled["K"].copy()
    k[0, 0] += kw
    k[1, 1] += ks
    k[2, 2] += kt
    m = assembled["M"]
    ev = eigh(k, m, eigvals_only=True)
    out: list[float] = []
    for i in range(5):
        lam = max(0.0, float(ev[i]))
        out.append(math.sqrt(lam) / (2.0 * math.pi))
    return out


def _reported_first5() -> list[float]:
    return [
        float(m.frequency_hz)
        for m in solve_beam_fe(n_elements=96, n_modes=5, mass_formulation="consistent").modes
    ]


def spring_block() -> None:
    print("=== perturb2.py spring block ===")
    cases = [
        (100.0, 100.0, 100.0),
        (1e8, 1e8, 0.5),
        (1e12, 1e12, 1.0),
    ]
    for kw, ks, kt in cases:
        _activate(
            _scaled_cfg(
                n_modes=5,
                boundary=RootSpringBoundary(
                    type="root_springs",
                    k_bending_transverse_nm=kw,
                    k_bending_slope_nm_rad=ks,
                    k_torsion_nm_rad=kt,
                ),
            )
        )
        true = _kepler_true_first5(kw, ks, kt)
        reported = _reported_first5()
        print(f"({kw:g},{ks:g},{kt:g}) true first5: {[round(x, 3) for x in true]}")
        print(f"({kw:g},{ks:g},{kt:g}) reported:     {[round(x, 3) for x in reported]}")
        wing_runtime.clear()


def _print_p_ei11(n_modes: int) -> None:
    tag = f"p_ei11 n_modes={n_modes}"
    cfg = _scaled_cfg(ei_factor=1.1, gj_factor=1.0, n_modes=n_modes)
    _activate(cfg)
    fe = solve_beam_fe(n_elements=96, mass_formulation="consistent", n_modes=n_modes)
    rr = solve_rayleigh_ritz_rebuilt()
    assert rr is not None
    lines = [f"=== {tag} ==="]
    for m in fe.modes[: min(8, len(fe.modes))]:
        lines.append(
            f"  FE #{m.mode_index} {m.mode_label}: {m.frequency_hz:.3f} Hz "
            f"(w_nodes={m.w_interior_nodes}, th_nodes={m.theta_interior_nodes})"
        )
    for m in rr.modes:
        lines.append(f"  RR #{m.mode_index} {m.mode_label}: {m.frequency_hz:.3f} Hz")
    m2 = fe.mode_by_label("2nd bending")
    lines.append(f"  paired 2nd bending FE: {m2.frequency_hz:.3f} Hz")
    lines.append(
        f"  paired 2nd bending RR: {rr.mode_by_label('2nd bending').frequency_hz:.3f} Hz"
    )
    print("\n".join(lines))
    wing_runtime.clear()


def q_tip_nm40_table() -> None:
    cfg = _scaled_cfg(
        n_modes=40,
        point_masses=[PointMass(mass_kg=1.0, x_m=0.25, y_m=1.5, label="tip")],
    )
    _activate(cfg)
    rr = solve_rayleigh_ritz_rebuilt()
    assert rr is not None
    fe = solve_beam_fe(n_elements=96, mass_formulation="consistent", n_modes=40)
    fe_l = solve_beam_fe(n_elements=96, mass_formulation="lumped", n_modes=40)
    mys = MystranResult(
        available=False,
        status="not_run",
        reason="kepler-repro (run_mystran disabled)",
        deck_path="",
        f06_path=None,
        n_elements=96,
        y_nodes=fe.y_nodes,
        modes=(),
        root_max_disp=None,
    )
    rows = _build_comparison_rows(None, None, fe, fe_l, mys)
    rr_1b = rr.mode_by_label("1st bending")
    fe_1b = fe.mode_by_label("1st bending")
    lines = [
        "=== q_tip_nm40 (pipeline skips RR comparison rows when point_masses set) ===",
        f"RR 1st bending (mass in M): {rr_1b.frequency_hz:.2f} Hz; "
        f"FE 1st bending: {fe_1b.frequency_hz:.2f} Hz",
        "| Mode | RR baseline (Hz) | Beam FE converged (Hz) | MYSTRAN (Hz) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for r in rows:
        rr_hz = "—" if r["rr_rebuilt_hz"] is None else f"{r['rr_rebuilt_hz']:.2f}"
        fe_hz = f"{r['beam_fe_hz']:.2f}"
        mys_hz = "not run" if r["mystran_hz"] is None else f"{r['mystran_hz']:.2f}"
        lines.append(f"| {r['mode_description']} | {rr_hz} | {fe_hz} | {mys_hz} |")
    print("\n".join(lines))
    wing_runtime.clear()


def main() -> None:
    spring_block()
    _print_p_ei11(10)
    _print_p_ei11(12)
    q_tip_nm40_table()


if __name__ == "__main__":
    main()