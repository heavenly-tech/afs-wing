"""CLI runner for Stage 01: computes all modal results, tables, and figures.

Usage:
    python -m structmodal.run
    python 01-structure-modal/run.py
"""

from __future__ import annotations

import csv
from typing import Literal
import json
import logging
import os
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from common import wing_runtime
from common.json_dump import dumps_artifact
from common.mode_labeling import (
    MAC_PAIR_MIN,
    PairedModeSlot,
    best_mac_rr_mode,
    coupled_character_label,
    dominant_kind_candidates,
    select_paired_mode_labels,
    select_paired_mode_slots,
    _slot_ordinal,
)
from common.output_paths import analytical_output_paths
from common.thesis_data import (
    PRINTED_MATRICES,
    STAGE03_FLUTTER_TARGETS,
    THESIS_FE_MODEL_SUMMARY,
    THESIS_MODAL_TABLE5,
    WING_GEOMETRY,
    WING_SECTIONS,
)
from analytical.analytical import uniform_cantilever_bending_hz, uniform_cantilever_torsion_hz
from structure.beam_fe import BeamFEResult, solve_beam_fe, solve_uniform_beam_fe
from structure.mystran_model import MystranResult, run_mystran_modal
from analytical.rayleigh_ritz import (
    RayleighRitzMode,
    RayleighRitzResult,
    compare_matrices,
    compute_implied_rho_a_scaling_diagnostic,
    compute_m11_breakdown,
    compute_m33_breakdown,
    solve_rayleigh_ritz_printed,
    solve_rayleigh_ritz_rebuilt,
)

STAGE_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = STAGE_DIR.parent


def _paths():
    return analytical_output_paths()
THESIS_REFERENCE_LABEL = (
    "thesis reference (comparison only; from common/thesis_data.py; "
    "never a solver input or model output)"
)

# Convergence sweep element counts (multiples of 3 so section boundaries at
# 0.5 and 1.0 m are exact mesh nodes; N >= 6 also places a node at yA = 0.75 m).
# N = 96 is the chosen production mesh; N = 192 is the finest reference mesh.
# Coarsest count: multiple of section count (3) and places thesis actuator y on a mesh node.
CONVERGENCE_MESHES = (6, 12, 24, 48, 96, 192)
CHOSEN_N_ELEMENTS = 96

# The 4 physical mode types compared across models (ascending frequency on this wing:
# 1st torsion < 1st bending < 2nd torsion < 2nd bending; thesis Table 5, p.13, lists
# the same eigenvalues with often-swapped "possible ..." wording).
def _paired_mode_specs(fe_res: BeamFEResult) -> tuple[tuple[str, str | None], ...]:
    slots = select_paired_mode_slots(fe_res.modes)
    if not slots:
        raise RuntimeError("no comparison slots resolved for paired modes")
    return tuple((s.slot, _mode_label_for_slot(fe_res, s)) for s in slots)


def _comparison_mode_cell(slot: PairedModeSlot) -> str:
    if slot.status == "identified":
        return slot.slot
    if slot.coupled_display:
        return f"{slot.slot}: {slot.coupled_display}"
    return f"{slot.slot}: coupled"


def _pct_diff(value: float | None, ref: float | None) -> float | None:
    if value is None or ref is None or ref == 0.0:
        return None
    return 100.0 * (value - ref) / ref


def _run_uniform_analytical_validation(n_elements: int) -> dict:
    """Validate beam_fe (S = 0, uniform properties) against closed-form formulas."""
    geom = wing_runtime.geometry_or_default()
    sections = wing_runtime.sections_or_default()
    L = geom["span_b"]
    sec = sections[0]
    c = geom["chord_c"]
    ei = sec.ei
    gj = sec.gj
    m_len = sec.rho_a * c
    # Uniform rectangle about mid-chord (xf = c/2 => S = 0)
    i_theta_len = sec.rho_a * (c**3) / 12.0

    ana_b = uniform_cantilever_bending_hz(L, ei, m_len, n_modes=3)
    ana_t = uniform_cantilever_torsion_hz(L, gj, i_theta_len, n_modes=3)
    fe_res = solve_uniform_beam_fe(
        length=L,
        ei=ei,
        gj=gj,
        mass_per_length=m_len,
        i_theta_per_length=i_theta_len,
        n_elements=n_elements,
        mass_formulation="consistent",
        n_modes=30,
    )

    fe_b = np.array([m.frequency_hz for m in fe_res.modes if m.dominant_type == "bending"][:3])
    fe_t = np.array([m.frequency_hz for m in fe_res.modes if m.dominant_type == "torsion"][:3])
    if len(fe_b) < 3 or len(fe_t) < 3:
        raise RuntimeError(
            f"Expected at least 3 bending and 3 torsion modes in uniform validation; "
            f"got {len(fe_b)} bending and {len(fe_t)} torsion"
        )

    b_rows = []
    for k in range(3):
        err_pct = float(100.0 * (fe_b[k] - ana_b[k]) / ana_b[k])
        b_rows.append(
            {
                "mode": f"{k + 1}",
                "analytical_hz": float(ana_b[k]),
                "beam_fe_hz": float(fe_b[k]),
                "rel_error_pct": err_pct,
            }
        )

    t_rows = []
    for k in range(3):
        err_pct = float(100.0 * (fe_t[k] - ana_t[k]) / ana_t[k])
        t_rows.append(
            {
                "mode": f"{k + 1}",
                "analytical_hz": float(ana_t[k]),
                "beam_fe_hz": float(fe_t[k]),
                "rel_error_pct": err_pct,
            }
        )

    return {
        "n_elements": n_elements,
        "parameters": {
            "length_m": L,
            "ei_nm2": ei,
            "gj_nm2_rad": gj,
            "mass_per_length_kg_m": m_len,
            "i_theta_per_length_kg_m": i_theta_len,
        },
        "bending": b_rows,
        "torsion": t_rows,
        "max_abs_error_pct_bending": float(max(abs(r["rel_error_pct"]) for r in b_rows)),
        "max_abs_error_pct_torsion": float(max(abs(r["rel_error_pct"]) for r in t_rows)),
        "max_abs_error_pct_all": float(
            max(abs(r["rel_error_pct"]) for r in b_rows + t_rows)
        ),
    }


def _run_mesh_convergence() -> dict:
    """Run beam_fe (consistent) mesh refinement study across CONVERGENCE_MESHES."""
    if not wing_runtime.full_mesh_convergence_study():
        n_chosen = wing_runtime.chosen_beam_n_elements()
        n_modes_conv = wing_runtime.chosen_n_modes()
        res = solve_beam_fe(n_elements=n_chosen, mass_formulation="consistent", n_modes=n_modes_conv)
        slots = select_paired_mode_slots(res.modes)
        paired = {
            s.slot: float(res.mode_by_label(s.mode_label).frequency_hz)
            for s in slots
            if s.status == "identified" and s.mode_label
        }
        return {
            "meshes": [n_chosen],
            "chosen_n_elements": n_chosen,
            "finest_n_elements": n_chosen,
            "records": [
                {
                    "n_elements": n_chosen,
                    "elements_per_section": n_chosen // wing_runtime.beam_mesh_divisor(),
                    "first_4_ascending_hz": [float(m.frequency_hz) for m in res.modes[:4]],
                    "paired_hz": paired,
                    "rel_diff_vs_finest_pct": {k: 0.0 for k in paired},
                }
            ],
            "monotonic_first_4_ascending": [True] * 4,
            "all_first_4_ascending_monotonic": True,
            "monotonic_decreasing": {k: True for k in paired},
            "monotonic_decreasing_from_n6": {k: True for k in paired},
            "all_monotonic": True,
            "all_monotonic_from_n6": True,
            "chosen_vs_finest_pct": {k: 0.0 for k in paired},
            "max_chosen_vs_finest_pct": 0.0,
        }
    records = []
    n_modes_conv = max(wing_runtime.chosen_n_modes(), 10)
    paired_specs: tuple[tuple[str, str], ...] | None = None
    for n_el in CONVERGENCE_MESHES:
        res = solve_beam_fe(n_elements=n_el, mass_formulation="consistent", n_modes=n_modes_conv)
        if paired_specs is None:
            paired_specs = _paired_mode_specs(res)
        slots_here = select_paired_mode_slots(res.modes)
        paired = {
            s.slot: float(res.mode_by_label(s.mode_label).frequency_hz)
            for s in slots_here
            if s.status == "identified" and s.mode_label
        }
        records.append(
            {
                "n_elements": n_el,
                "elements_per_section": n_el // wing_runtime.beam_mesh_divisor(),
                "first_4_ascending_hz": [float(m.frequency_hz) for m in res.modes[:4]],
                "paired_hz": paired,
            }
        )

    finest = records[-1]
    n_chosen = wing_runtime.chosen_beam_n_elements()
    chosen = next(r for r in records if r["n_elements"] == n_chosen)

    # Check relative change of each mesh vs finest mesh
    paired_labels = tuple(finest["paired_hz"].keys())
    for rec in records:
        rec["rel_diff_vs_finest_pct"] = {
            label: float(100.0 * (rec["paired_hz"][label] - finest["paired_hz"][label]) / finest["paired_hz"][label])
            for label in paired_labels
            if label in rec["paired_hz"]
        }

    # Monotonicity checks:
    # 1) First 4 ascending eigenvalues (Rayleigh-Ritz nesting guarantees lambda_k(N1) >= lambda_k(N2)
    #    for every nested refinement N = 3..192).
    # 2) Paired physical modes (1B, 1T, 2B, 2T): at N = 3 only 3 torsion DOFs exist, so 2nd bending
    #    appears as mode 5 before modes 4T/5T enter at N >= 6 (where yA = 0.75 m is also an exact node).
    monotonic_first_4_ascending = [
        all(
            records[i]["first_4_ascending_hz"][k] >= records[i + 1]["first_4_ascending_hz"][k] - 1e-9
            for i in range(len(records) - 1)
        )
        for k in range(4)
    ]
    monotonic_all = {}
    monotonic_from_n6 = {}
    records_from_n6 = [r for r in records if r["n_elements"] >= 6]
    for label in paired_labels:
        seq = [r["paired_hz"][label] for r in records if label in r["paired_hz"]]
        if len(seq) < 2:
            monotonic_all[label] = True
        else:
            monotonic_all[label] = all(seq[i] >= seq[i + 1] - 1e-9 for i in range(len(seq) - 1))
        seq6 = [r["paired_hz"][label] for r in records_from_n6 if label in r["paired_hz"]]
        monotonic_from_n6[label] = len(seq6) < 2 or all(
            seq6[i] >= seq6[i + 1] - 1e-9 for i in range(len(seq6) - 1)
        )

    rel_vals = chosen["rel_diff_vs_finest_pct"].values()
    max_chosen_vs_finest = max((abs(v) for v in rel_vals), default=0.0)

    return {
        "meshes": list(CONVERGENCE_MESHES),
        "chosen_n_elements": n_chosen,
        "finest_n_elements": CONVERGENCE_MESHES[-1],
        "records": records,
        "monotonic_first_4_ascending": monotonic_first_4_ascending,
        "all_first_4_ascending_monotonic": all(monotonic_first_4_ascending),
        "monotonic_decreasing": monotonic_all,
        "monotonic_decreasing_from_n6": monotonic_from_n6,
        "all_monotonic": all(monotonic_all.values()),
        "all_monotonic_from_n6": all(monotonic_from_n6.values()),
        "chosen_vs_finest_pct": chosen["rel_diff_vs_finest_pct"],
        "max_chosen_vs_finest_pct": float(max_chosen_vs_finest),
    }


def _resolve_rr_mode(
    rr_rebuilt: RayleighRitzResult,
    fe_consistent: BeamFEResult,
    label: str,
) -> tuple[object, float]:
    """Pair RR to the FE row *label*: same mode_label when present, else best MAC.

    Label pairing preserves the RR upper-bound property on the thesis baseline; MAC-only
    pairing swaps 1st bending/torsion when RR nodal-line labels agree with FE but 1-D shape
    MAC is misleading. MAC remains the fallback when the label is absent (perturbations).
    """
    y_grid = np.asarray(fe_consistent.y_nodes, dtype=float)
    span_b = float(wing_runtime.geometry_or_default()["span_b"])
    m_fe = fe_consistent.mode_by_label(label)
    try:
        m_rr = rr_rebuilt.mode_by_label(label)
    except KeyError:
        m_rr, mac = best_mac_rr_mode(
            m_fe, rr_rebuilt.modes, y_grid=y_grid, span_b=span_b, label=label
        )
        if m_rr is None:
            raise KeyError(f"No RR mode matched FE label {label!r}")
        if mac < MAC_PAIR_MIN:
            raise ValueError(
                f"RR/FE MAC fallback for {label!r} is {mac:.4f} < {MAC_PAIR_MIN}; "
                "refusing silent mis-pair"
            )
        return m_rr, mac
    _, mac = best_mac_rr_mode(m_fe, (m_rr,), y_grid=y_grid, span_b=span_b, label=label)
    return m_rr, mac


_COMPARISON_SLOT_RR_INDEX: dict[str, int] = {
    "1st torsion": 1,
    "1st bending": 2,
    "2nd torsion": 3,
    "2nd bending": 4,
}


def _rr_printed_mode_for_comparison_slot(
    rr_printed: RayleighRitzResult | None,
    comparison_slot: str,
) -> RayleighRitzMode | None:
    """RR printed modes are keyed by ascending frequency index (1..4), not FE shape labels."""
    if rr_printed is None:
        return None
    idx = _COMPARISON_SLOT_RR_INDEX.get(comparison_slot)
    if idx is None or len(rr_printed.modes) < idx:
        return None
    return rr_printed.modes[idx - 1]


def _build_comparison_rows(
    rr_rebuilt: RayleighRitzResult | None,
    rr_printed: RayleighRitzResult | None,
    fe_consistent: BeamFEResult,
    fe_lumped: BeamFEResult,
    mystran_res: MystranResult,
) -> list[dict]:
    """Pair dominant bending/torsion modes across methods (shape-based labels)."""
    table5_ref = wing_runtime.include_thesis_table5_reference()
    thesis_ana_by_rr_idx = (
        {row["rr_index"]: row for row in THESIS_MODAL_TABLE5["analytical_rr_ascending"]}
        if table5_ref
        else {}
    )
    rows: list[dict] = []
    for slot in select_paired_mode_slots(fe_consistent.modes):
        mac_rr: float | None = None
        label = slot.mode_label if slot.status == "identified" else _mode_label_for_slot(fe_consistent, slot)
        if label is None:
            rows.append(
                {
                    "mode_description": _comparison_mode_cell(slot),
                    "comparison_slot": slot.slot,
                    "pairing_status": slot.status,
                    "pairing_reason": slot.reason,
                    "coupled_display": slot.coupled_display,
                    "rr_rebuilt_hz": None,
                    "rr_rebuilt_mode_index": None,
                    "rr_rebuilt_se_bending_pct": None,
                    "rr_printed_hz": None,
                    "rr_printed_mode_index": None,
                    "rr_printed_se_bending_pct": None,
                    "beam_fe_hz": None,
                    "beam_fe_mode_index": None,
                    "beam_fe_lumped_hz": None,
                    "beam_fe_ke_bending_pct": None,
                    "beam_fe_se_bending_pct": None,
                    "mystran_hz": None,
                    "mystran_mode_index": None,
                    "thesis_analytical_hz": None,
                    "thesis_analytical_comment": "",
                    "diff_rr_printed_vs_thesis_ana_pct": None,
                    "diff_rr_rebuilt_vs_thesis_ana_pct": None,
                    "diff_mystran_vs_beam_fe_lumped_pct": None,
                    "diff_mystran_vs_beam_fe_consistent_pct": None,
                    "rr_rebuilt_ge_beam_fe": None,
                }
            )
            continue

        if rr_rebuilt is None:
            m_rr_reb = None
        else:
            try:
                m_rr_reb, mac_rr = _resolve_rr_mode(rr_rebuilt, fe_consistent, label)
            except (KeyError, ValueError):
                m_rr_reb = None
                mac_rr = None
        m_rr_prt = _rr_printed_mode_for_comparison_slot(rr_printed, slot.slot)
        m_fe_con = fe_consistent.mode_by_label(label)
        m_fe_lmp = fe_lumped.mode_by_label(label)

        if mystran_res.status == "ok":
            try:
                m_mys = mystran_res.mode_by_label(label)
                mys_hz = float(m_mys.frequency_hz)
                mys_mode_idx = int(m_mys.mode_index)
            except KeyError:
                mys_hz = None
                mys_mode_idx = None
        else:
            mys_hz = None
            mys_mode_idx = None

        rr_slot_idx = _COMPARISON_SLOT_RR_INDEX.get(slot.slot)
        t_ana = thesis_ana_by_rr_idx.get(rr_slot_idx) if rr_slot_idx is not None else None

        row = {
                "mode_description": _comparison_mode_cell(slot),
                "rr_rebuilt_hz": float(m_rr_reb.frequency_hz) if m_rr_reb else None,
                "rr_rebuilt_mode_index": int(m_rr_reb.mode_index) if m_rr_reb else None,
                "rr_rebuilt_se_bending_pct": float(100.0 * m_rr_reb.se_bending_fraction)
                if m_rr_reb
                else None,
                "rr_printed_hz": float(m_rr_prt.frequency_hz) if m_rr_prt else None,
                "rr_printed_mode_index": int(m_rr_prt.mode_index) if m_rr_prt else None,
                "rr_printed_se_bending_pct": float(100.0 * m_rr_prt.se_bending_fraction) if m_rr_prt else None,
                "beam_fe_hz": float(m_fe_con.frequency_hz),
                "beam_fe_mode_index": int(m_fe_con.mode_index),
                "beam_fe_lumped_hz": float(m_fe_lmp.frequency_hz),
                "beam_fe_ke_bending_pct": float(100.0 * m_fe_con.ke_bending_fraction),
                "beam_fe_se_bending_pct": float(100.0 * m_fe_con.se_bending_fraction),
                "mystran_hz": mys_hz,
                "mystran_mode_index": mys_mode_idx,
                "thesis_analytical_hz": float(t_ana["hz"]) if t_ana else None,
                "thesis_analytical_comment": t_ana["thesis_comment"] if t_ana else "",
                "diff_rr_printed_vs_thesis_ana_pct": _pct_diff(m_rr_prt.frequency_hz, t_ana["hz"])
                if m_rr_prt and t_ana
                else None,
                "diff_rr_rebuilt_vs_thesis_ana_pct": _pct_diff(m_rr_reb.frequency_hz, t_ana["hz"])
                if m_rr_reb and t_ana
                else None,
                "diff_mystran_vs_beam_fe_lumped_pct": _pct_diff(mys_hz, m_fe_lmp.frequency_hz),
                "diff_mystran_vs_beam_fe_consistent_pct": _pct_diff(mys_hz, m_fe_con.frequency_hz),
                "rr_rebuilt_ge_beam_fe": bool(m_rr_reb.frequency_hz >= m_fe_con.frequency_hz)
                if m_rr_reb
                else None,
        }
        if m_rr_reb is not None:
            row["rr_fe_mac"] = mac_rr
            row["rr_rebuilt_mode_label"] = m_rr_reb.mode_label
        row["comparison_slot"] = slot.slot
        row["pairing_status"] = slot.status
        row["pairing_reason"] = slot.reason
        row["coupled_display"] = slot.coupled_display
        rows.append(row)
    return rows


COMPARISON_CSV_COLUMNS = (
    "mode",
    "rr_baseline_hz",
    "beam_fe_converged_hz",
    "mystran_hz",
    "thesis_analytical_hz",
    "thesis_analytical_comment",
    "pct_diff_rr_baseline_vs_thesis_analytical",
    "rr_printed_diagnostic_hz",
    "pct_diff_rr_printed_vs_thesis_analytical",
)

COMPARISON_MD_HEADERS = (
    "Mode",
    "RR baseline (Hz)",
    "Beam FE converged (Hz)",
    "MYSTRAN (Hz)",
    "Thesis analytical ref (Hz, p.13)",
    "% diff RR baseline vs thesis analytical",
    "RR printed matrices (diagnostic, Hz)",
    "% diff RR printed vs thesis analytical",
)


def _comparison_includes_thesis(rows: list[dict]) -> bool:
    return bool(rows and rows[0].get("thesis_analytical_hz") is not None)


def _write_comparison_csv(rows: list[dict], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        if _comparison_includes_thesis(rows):
            fieldnames = COMPARISON_CSV_COLUMNS
        else:
            fieldnames = ("mode", "rr_baseline_hz", "beam_fe_converged_hz", "mystran_hz")
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            mode_cell = r["mode_description"]
            if r.get("pairing_status") == "not_identifiable" and r.get("comparison_slot"):
                mode_cell = r.get("mode_description") or f"{r['comparison_slot']}: coupled"
            if _comparison_includes_thesis(rows):
                writer.writerow(
                    {
                        "mode": mode_cell,
                        "rr_baseline_hz": r["rr_rebuilt_hz"],
                        "beam_fe_converged_hz": r["beam_fe_hz"],
                        "mystran_hz": r["mystran_hz"],
                        "thesis_analytical_hz": r["thesis_analytical_hz"],
                        "thesis_analytical_comment": r["thesis_analytical_comment"],
                        "pct_diff_rr_baseline_vs_thesis_analytical": r["diff_rr_rebuilt_vs_thesis_ana_pct"],
                        "rr_printed_diagnostic_hz": r["rr_printed_hz"],
                        "pct_diff_rr_printed_vs_thesis_analytical": r["diff_rr_printed_vs_thesis_ana_pct"],
                    }
                )
            else:
                writer.writerow(
                    {
                        "mode": mode_cell,
                        "rr_baseline_hz": r["rr_rebuilt_hz"],
                        "beam_fe_converged_hz": r["beam_fe_hz"],
                        "mystran_hz": r["mystran_hz"],
                    }
                )


def _fmt_md(val: float | None, digits: int = 2, signed_pct: bool = False) -> str:
    if val is None:
        return "not run"
    if signed_pct:
        return f"{val:+.{digits}f}%"
    return f"{val:.{digits}f}"


def _write_comparison_md(rows: list[dict], path: Path) -> None:
    legacy = _comparison_includes_thesis(rows)
    if legacy:
        headers = list(COMPARISON_MD_HEADERS)
        aligns = ["---", "---:", "---:", "---:", "---", "---:", "---:", "---:"]
    else:
        headers = ("Mode", "RR baseline (Hz)", "Beam FE converged (Hz)", "MYSTRAN (Hz)")
        aligns = ["---", "---:", "---:", "---:"]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(aligns) + " |",
    ]
    for r in rows:
        mode_cell = r["mode_description"]
        if r.get("pairing_status") == "not_identifiable" and r.get("comparison_slot"):
                mode_cell = r.get("mode_description") or f"{r['comparison_slot']}: coupled"
        if legacy:
            t_ana_cell = "—"
            if r.get("thesis_analytical_hz") is not None:
                t_ana_cell = (
                    f"{r['thesis_analytical_hz']:.1f} — thesis Table 5 caption: "
                    f"\"{r['thesis_analytical_comment']}\" (not energy-based mode ID)"
                )
            vals = [
                mode_cell,
                _fmt_md(r["rr_rebuilt_hz"], 2),
                _fmt_md(r["beam_fe_hz"], 2),
                _fmt_md(r["mystran_hz"], 2),
                t_ana_cell,
                _fmt_md(r["diff_rr_rebuilt_vs_thesis_ana_pct"], 1, signed_pct=True),
                _fmt_md(r["rr_printed_hz"], 2),
                _fmt_md(r["diff_rr_printed_vs_thesis_ana_pct"], 1, signed_pct=True),
            ]
        else:
            vals = [
                mode_cell,
                _fmt_md(r["rr_rebuilt_hz"], 2),
                _fmt_md(r["beam_fe_hz"], 2),
                _fmt_md(r["mystran_hz"], 2),
            ]
        lines.append("| " + " | ".join(vals) + " |")
    lines.append("")
    unpaired = [
        r
        for r in rows
        if r.get("pairing_status") == "not_identifiable" and r.get("pairing_reason")
    ]
    if unpaired:
        lines.append("**Unpaired modes (strong coupling):**")
        for r in unpaired:
            lines.append(f"- {r['comparison_slot']}: {r['pairing_reason']}")
        lines.append("")
    if legacy:
        lines.append(_comparison_note(rows))
        lines.extend(_thesis_nastran_reference_md_lines())
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _thesis_nastran_reference_md_lines() -> list[str]:
    """Unpaired thesis MSC Nastran Table 5 values (reference only — do not diff vs beam FE)."""
    fe = THESIS_MODAL_TABLE5["fe_nastran"]
    lines = [
        "",
        "Thesis MSC Nastran FE (Table 5, p.13) — **reference only**; thesis row labels do not "
        "match energy-identified 1-D modes, so these values are **not** paired to the table "
        "above and **no** % difference vs Beam FE is reported.",
        "",
        "| Thesis Table 5 label | Frequency (Hz) | Note |",
        "| --- | ---: | --- |",
    ]
    for key in ("1st_bending", "2nd_bending", "1st_torsion", "2nd_torsion"):
        row = fe[key]
        note = row["comment"] if row["comment"] else "—"
        lines.append(f"| {row['thesis_label']} | {row['hz']:.1f} | {note} |")
    return lines


def _thesis_nastran_reference_payload() -> dict:
    fe = THESIS_MODAL_TABLE5["fe_nastran"]
    return {
        "label": THESIS_REFERENCE_LABEL,
        "pairing_policy": (
            "Do not pair these thesis MSC Nastran Table 5 rows to energy-identified "
            "1-D beam / RR modes; reference column only."
        ),
        "entries": [
            {
                "thesis_label": fe[k]["thesis_label"],
                "frequency_hz": fe[k]["hz"],
                "comment": fe[k]["comment"],
                "page_ref": fe[k]["page_ref"],
            }
            for k in ("1st_bending", "2nd_bending", "1st_torsion", "2nd_torsion")
        ],
    }


def _comparison_note(rows: list[dict]) -> str:
    """Footer note for comparison.md; example Hz values come from the generated rows."""
    identified = [r for r in rows if r.get("pairing_status", "identified") == "identified"]
    if len(identified) < 2:
        return (
            "Note: `RR baseline` (Rayleigh–Ritz rebuilt from Appendix B, p.23) is the structural "
            "baseline, with `Beam FE converged` and `MYSTRAN` as cross-checks."
        )
    r0, r1 = identified[0], identified[1]
    ex = (
        f"(e.g. {r0['thesis_analytical_hz']:.1f} Hz called {r0['thesis_analytical_comment']} "
        f"is paired here with {r0['mode_description']}; "
        f"{r1['thesis_analytical_hz']:.1f} Hz called {r1['thesis_analytical_comment']} "
        f"with {r1['mode_description']})"
    )
    return (
        "Note: `RR baseline` (Rayleigh–Ritz rebuilt from Appendix B, p.23) is the structural "
        "baseline, with `Beam FE converged` and `MYSTRAN` as cross-checks. `RR printed matrices` "
        "(thesis p.24) is a diagnostic check only. Thesis Table 5 (p.13) analytical numbers are rough, "
        "plausible reference values, not ground truth; `% diff = (model - thesis) / thesis * 100`. "
        "Rows follow ascending physical frequency (strain-energy mode ID). Thesis Table 5 "
        "(p.13) lists the same four analytical eigenvalues with tentative \"possible ...\" "
        f"labels that often disagree with energy-based type {ex}. Each thesis "
        "value is matched to the printed-matrix eigenvalue index (parentheses = thesis wording)."
    )


def _mode_label_for_slot(fe_res: BeamFEResult, slot: PairedModeSlot) -> str | None:
    if slot.status == "identified" and slot.mode_label:
        return slot.mode_label
    kind: Literal["bending", "torsion"] = "bending" if "bending" in slot.slot else "torsion"
    cands = dominant_kind_candidates(fe_res.modes, kind)
    ordinal = _slot_ordinal(slot.slot)
    if len(cands) >= ordinal:
        return cands[ordinal - 1].mode_label
    return None


def _write_figure_json(name: str, payload: dict) -> None:
    figure_data = _paths().figure_data_dir
    figure_data.mkdir(parents=True, exist_ok=True)
    out = figure_data / f"{name}.json"
    out.write_text(dumps_artifact(payload), encoding="utf-8")


def _plot_mode_shapes_fe(fe_res: BeamFEResult, out_path: Path) -> None:
    """Plot normalized w(y) and theta(y) for the 4 paired Beam FE modes."""
    fig, axes = plt.subplots(2, 2, figsize=(9.2, 6.2), sharex=True, constrained_layout=True)
    y = fe_res.y_nodes
    c_half = 0.5 * wing_runtime.geometry_or_default()["chord_c"]

    plot_slots = select_paired_mode_slots(fe_res.modes)
    any_plotted = False
    for ax, slot in zip(axes.flat, plot_slots):
        label = _mode_label_for_slot(fe_res, slot)
        if label is None:
            ax.set_visible(False)
            continue
        try:
            m = fe_res.mode_by_label(label)
        except KeyError:
            ax.set_visible(False)
            continue
        any_plotted = True
        panel_title = slot.slot if slot.status == "identified" else f"{slot.slot} ({coupled_character_label(m.ke_bending_fraction)})"
        # Keep relative amplitude meaningful by scaling to peak vertical motion across chord
        tip_scale = max(
            float(np.max(np.abs(m.w))),
            float(np.max(np.abs(c_half * m.theta))),
            1e-12,
        )
        w_rel = m.w / tip_scale
        th_rel = (c_half * m.theta) / tip_scale

        ax.plot(y, w_rel, color="#1f4e79", lw=2.0, label="Bending w(y)")
        ax.plot(y, th_rel, color="#c0392b", lw=1.8, ls="--", label="Twist (c/2) theta(y)")
        ax.axhline(0.0, color="#888888", lw=0.7)
        for xb in (0.5, 1.0):
            ax.axvline(xb, color="#bbbbbb", lw=0.8, ls=":")
        ax.axvline(wing_runtime.actuator_or_default()["y_m"], color="#2e7d32", lw=0.9, ls="-.", alpha=0.8)

        ax.set_title(
            f"{panel_title} — {m.mode_label} (mode {m.mode_index}, {m.frequency_hz:.2f} Hz, "
            f"Ub/U={100*m.se_bending_fraction:.0f}%)",
            fontsize=9.5,
        )
        ax.set_ylim(-1.15, 1.15)
        ax.grid(True, alpha=0.25)
        if slot.slot == "1st torsion":
            ax.legend(loc="lower left", fontsize=8, frameon=True)

    if not any_plotted:
        for ax in axes.flat:
            ax.set_visible(False)

    for ax in axes[1, :]:
        ax.set_xlabel("Spanwise coordinate y (m)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Normalized displacement")

    fig.suptitle(
        f"Beam FE Mode Shapes (N={fe_res.n_elements} elements, consistent mass)\n"
        "Dotted vertical lines: section boundaries (0.5, 1.0 m); dash-dot: actuator (0.75 m)",
        fontsize=10.5,
    )
    series = {}
    for slot in plot_slots:
        label = _mode_label_for_slot(fe_res, slot)
        if label is None:
            continue
        m = fe_res.mode_by_label(label)
        tip_scale = max(
            float(np.max(np.abs(m.w))),
            float(np.max(np.abs(c_half * m.theta))),
            1e-12,
        )
        series[label] = {
            "frequency_hz": float(m.frequency_hz),
            "se_bending_pct": float(100.0 * m.se_bending_fraction),
            "w_normalized": (m.w / tip_scale).tolist(),
            "twist_c_half_normalized": ((c_half * m.theta) / tip_scale).tolist(),
        }
    _write_figure_json(
        "mode_shapes_fe",
        {"y_nodes_m": y.tolist(), "n_elements": fe_res.n_elements, "modes": series},
    )
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def _plot_mode_shapes_rr(
    rr_rebuilt: RayleighRitzResult,
    fe_res: BeamFEResult,
    out_path: Path,
) -> None:
    """Plot the 4 Rayleigh-Ritz rebuilt mode shapes overlaid with converged Beam FE."""
    fig, axes = plt.subplots(2, 2, figsize=(9.2, 6.2), sharex=True, constrained_layout=True)
    y = fe_res.y_nodes
    c_half = 0.5 * wing_runtime.geometry_or_default()["chord_c"]

    plot_slots = select_paired_mode_slots(fe_res.modes)
    for ax, slot in zip(axes.flat, plot_slots):
        label = _mode_label_for_slot(fe_res, slot)
        if label is None:
            ax.set_visible(False)
            continue
        try:
            m_rr = rr_rebuilt.mode_by_label(label)
            m_fe = fe_res.mode_by_label(label)
        except KeyError:
            ax.set_visible(False)
            continue
        w_rr, th_rr = rr_rebuilt.evaluate_mode_shape(m_rr.mode_index, y)

        # Align RR sign to FE dominant field
        dom_rr = w_rr if m_rr.dominant_type == "bending" else th_rr
        dom_fe = m_fe.w if m_fe.dominant_type == "bending" else m_fe.theta
        if float(np.dot(dom_rr, dom_fe)) < 0.0:
            w_rr, th_rr = -w_rr, -th_rr

        rr_scale = max(float(np.max(np.abs(w_rr))), float(np.max(np.abs(c_half * th_rr))), 1e-12)
        fe_scale = max(float(np.max(np.abs(m_fe.w))), float(np.max(np.abs(c_half * m_fe.theta))), 1e-12)

        ax.plot(y, w_rr / rr_scale, color="#1f4e79", lw=2.0, label="RR w(y)")
        ax.plot(y, (c_half * th_rr) / rr_scale, color="#c0392b", lw=1.8, ls="--", label="RR (c/2) theta(y)")
        ax.plot(y, m_fe.w / fe_scale, color="#6baed6", lw=1.3, ls=":", label="FE w(y)")
        ax.plot(y, (c_half * m_fe.theta) / fe_scale, color="#f1948a", lw=1.3, ls="-.", label="FE (c/2) theta(y)")
        ax.axhline(0.0, color="#888888", lw=0.7)

        panel = slot.slot if slot.status == "identified" else f"{slot.slot} ({coupled_character_label(m_fe.ke_bending_fraction)})"
        ax.set_title(
            f"{panel}: RR {m_rr.frequency_hz:.2f} Hz vs FE {m_fe.frequency_hz:.2f} Hz",
            fontsize=9.5,
        )
        ax.set_ylim(-1.15, 1.15)
        ax.grid(True, alpha=0.25)
        if slot.slot == "1st torsion":
            ax.legend(loc="lower left", fontsize=7.5, ncol=2, frameon=True)

    for ax in axes[1, :]:
        ax.set_xlabel("Spanwise coordinate y (m)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Normalized displacement")

    fig.suptitle("Rayleigh-Ritz (4-mode, rebuilt) vs Converged Beam FE Mode Shapes", fontsize=10.5)
    overlay = {}
    for slot in plot_slots:
        label = _mode_label_for_slot(fe_res, slot)
        if label is None:
            continue
        m_rr = rr_rebuilt.mode_by_label(label)
        m_fe = fe_res.mode_by_label(label)
        overlay[slot.slot] = {
            "rr_frequency_hz": float(m_rr.frequency_hz),
            "fe_frequency_hz": float(m_fe.frequency_hz),
        }
    _write_figure_json(
        "mode_shapes_rr",
        {"y_nodes_m": y.tolist(), "pair_frequencies_hz": overlay},
    )
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def _plot_mesh_convergence(conv: dict, out_path: Path) -> None:
    """Plot Beam FE mesh convergence (frequency and relative error vs finest mesh)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 4.0), constrained_layout=True)
    meshes = [r["n_elements"] for r in conv["records"]]
    colors = {
        "1st torsion": "#c0392b",
        "1st bending": "#1f4e79",
        "2nd torsion": "#e67e22",
        "2nd bending": "#2e7d32",
    }
    markers = {
        "1st torsion": "o",
        "1st bending": "s",
        "2nd torsion": "^",
        "2nd bending": "D",
    }

    label_set: set[str] = set()
    for r in conv["records"]:
        label_set.update(r["paired_hz"].keys())
    plot_labels = [lbl for lbl in ("1st torsion", "1st bending", "2nd torsion", "2nd bending") if lbl in label_set]
    if not plot_labels:
        plot_labels = sorted(label_set)

    for label in plot_labels:
        mk = markers.get(label, "o")
        col = colors.get(label, "#333333")
        mesh_pts = [r["n_elements"] for r in conv["records"] if label in r["paired_hz"]]
        freqs = [r["paired_hz"][label] for r in conv["records"] if label in r["paired_hz"]]
        ax1.plot(mesh_pts, freqs, marker=mk, color=col, lw=1.7, label=label)

        err_pts = [
            (r["n_elements"], abs(r["rel_diff_vs_finest_pct"][label]))
            for r in conv["records"][:-1]
            if label in r.get("rel_diff_vs_finest_pct", {})
        ]
        if err_pts:
            mx, errs = zip(*err_pts)
            errs_safe = [max(e, 1e-6) for e in errs]
            ax2.loglog(mx, errs_safe, marker=mk, color=col, lw=1.7, label=label)

    n_plot = wing_runtime.chosen_beam_n_elements()
    ax1.axvline(n_plot, color="#555555", ls="--", lw=1.0, label=f"Chosen N={n_plot}")
    ax1.set_xscale("log", base=2)
    ax1.set_xticks(meshes)
    ax1.set_xticklabels([str(m) for m in meshes])
    ax1.set_xlabel("Total beam elements N")
    ax1.set_ylabel("Natural frequency (Hz)")
    ax1.set_title("Frequency vs Mesh Refinement")
    ax1.grid(True, which="both", alpha=0.25)
    ax1.legend(fontsize=8, loc="best")

    finest_n = conv["finest_n_elements"]
    ax2.axhline(0.1, color="#333333", ls="--", lw=1.0, label="0.1% threshold")
    ax2.axvline(n_plot, color="#555555", ls=":", lw=1.0)
    ax2.set_xticks(meshes[:-1])
    ax2.set_xticklabels([str(m) for m in meshes[:-1]])
    ax2.set_xlabel("Total beam elements N")
    ax2.set_ylabel(f"|f(N) - f({finest_n})| / f({finest_n})  (%)")
    ax2.set_title(f"Relative Change vs Finest Mesh (N={finest_n})")
    ax2.grid(True, which="both", alpha=0.25)
    ax2.legend(fontsize=8, loc="lower left")

    fig.suptitle("Beam FE (Consistent Mass) Mesh Convergence", fontsize=10.5)
    _write_figure_json(
        "mesh_convergence",
        {
            "meshes": meshes,
            "chosen_n_elements": wing_runtime.chosen_beam_n_elements(),
            "records": conv["records"],
        },
    )
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def _plot_method_comparison(rows: list[dict], out_path: Path) -> None:
    """Grouped bar chart comparing natural frequencies across all methods."""
    rows = [r for r in rows if r.get("beam_fe_hz") is not None]
    if not rows:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(figsize=(9.6, 4.5), constrained_layout=True)
        ax.set_axis_off()
        ax.set_title("Modal frequency comparison (no KE-identified paired modes to plot)")
        fig.savefig(out_path, dpi=200)
        plt.close(fig)
        return

    fig, ax = plt.subplots(figsize=(9.6, 4.5), constrained_layout=True)

    labels = [r["mode_description"] for r in rows]
    series: list[tuple[str, list[float], str]] = [
        (f"Beam FE converged (N={wing_runtime.chosen_beam_n_elements()})", [r["beam_fe_hz"] for r in rows], "#2e7d32"),
    ]
    if all(r.get("rr_rebuilt_hz") is not None for r in rows):
        series.insert(
            0,
            ("RR baseline", [float(r["rr_rebuilt_hz"]) for r in rows], "#1f4e79"),
        )
    if all(r["mystran_hz"] is not None for r in rows):
        series.append(("MYSTRAN SOL 103", [r["mystran_hz"] for r in rows], "#8bc34a"))
    if _comparison_includes_thesis(rows):
        th = [r["thesis_analytical_hz"] for r in rows]
        if all(v is not None for v in th):
            series.append(("Thesis analytical ref (p.13)", [float(v) for v in th], "#e67e22"))
        prt = [r["rr_printed_hz"] for r in rows]
        if all(v is not None for v in prt):
            series.append(("RR printed (diagnostic, p.24)", [float(v) for v in prt], "#7f8c8d"))

    x = np.arange(len(labels))
    width = 0.82 / len(series)
    for idx, (name, vals, color) in enumerate(series):
        offset = (idx - 0.5 * (len(series) - 1)) * width
        bars = ax.bar(x + offset, vals, width=width, label=name, color=color, edgecolor="white", lw=0.4)
        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                v + 4.0,
                f"{v:.1f}",
                ha="center",
                va="bottom",
                fontsize=6.5,
                rotation=90,
            )

    ax.set_xticks(x)
    ax.set_xticklabels([lbl.capitalize() for lbl in labels], fontsize=9.5)
    ax.set_ylabel("Natural frequency (Hz)")
    ymax = max(
        v
        for r in rows
        for v in (r["rr_rebuilt_hz"], r["beam_fe_hz"], r.get("mystran_hz") or 0.0)
        if v is not None
    )
    ax.set_ylim(0, ymax * 1.30)
    ax.set_title("Modal Frequency Comparison: RR Baseline vs Cross-Checks and Thesis References")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(ncol=3, fontsize=7.8, loc="upper left", frameon=True)

    _write_figure_json(
        "method_comparison",
        {
            "mode_labels": labels,
            "series": [
                {"name": name, "values_hz": [float(v) for v in vals]}
                for name, vals, _color in series
            ],
        },
    )
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def _analysis_params() -> tuple[int, int, bool]:
    active = wing_runtime.get()
    n_el = wing_runtime.chosen_beam_n_elements()
    n_modes = active.n_modes if active else 10
    run_mys = active.run_mystran if active else True
    return n_el, n_modes, run_mys


def _ensure_default_thesis_runtime(repo_root: Path) -> None:
    """`make results` / run.py: load wings/thesis.yaml when no preset is already active."""
    if wing_runtime.get() is not None:
        return
    from afs_wing.loaders import load_wing_config
    from afs_wing.pipeline.stages.section_properties import run_section_properties

    logger.info(
        "No active wing preset; loading default thesis wing from %s",
        repo_root / "wings" / "thesis.yaml",
    )
    thesis = repo_root / "wings" / "thesis.yaml"
    cfg = load_wing_config(thesis)
    sec_dir = repo_root / ".cache" / "section_props_thesis"
    sec_dir.mkdir(parents=True, exist_ok=True)
    sec = run_section_properties(cfg, {}, sec_dir)
    wing_runtime.activate_from_config(cfg, sec.strips)


def run_all() -> dict:
    """Execute all Stage 01 computations, write JSON/CSV/MD results and PNG figures."""
    paths = _paths()
    _ensure_default_thesis_runtime(paths.repo_root)
    results_dir = paths.results_dir
    figures_dir = paths.figures_dir
    out_dir = paths.out_dir
    results_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)
    n_chosen, n_modes, run_mystran = _analysis_params()
    table5_ref = wing_runtime.include_thesis_table5_reference()
    fe_model_summary = wing_runtime.include_thesis_fe_model_summary()
    rr_printed_diag = wing_runtime.emit_rr_printed_matrix_diagnostics()

    rr_rebuilt = solve_rayleigh_ritz_rebuilt()
    extra_point_masses = wing_runtime.point_masses_or_default()
    if rr_rebuilt is None:
        rr_comparison_skipped_reason = (
            "clamped-root shape functions only (root_springs not supported)."
        )
        rr_for_comparison = None
    elif extra_point_masses:
        rr_comparison_skipped_reason = (
            "point_masses are lumped into the 4-DOF RR mass matrix; "
            "MAC pairing against the full FE spectrum is unreliable (use beam FE / MYSTRAN)."
        )
        rr_for_comparison = None
    else:
        rr_comparison_skipped_reason = None
        rr_for_comparison = rr_rebuilt
    rr_printed = solve_rayleigh_ritz_printed() if rr_printed_diag and rr_rebuilt is not None else None
    if rr_printed_diag and rr_printed is not None and rr_rebuilt is not None:
        k_cmp = compare_matrices(rr_rebuilt.K, rr_printed.K, scale=1.0e4, decimals=4)
        m_cmp = compare_matrices(rr_rebuilt.M, rr_printed.M, scale=1.0, decimals=4)
        m11_breakdown = compute_m11_breakdown()
        m33_breakdown = compute_m33_breakdown()
        rho_a_scaling_diag = compute_implied_rho_a_scaling_diagnostic(
            m11_breakdown=m11_breakdown,
            m33_breakdown=m33_breakdown,
        )
    else:
        k_cmp = m_cmp = {}
        m11_breakdown = m33_breakdown = rho_a_scaling_diag = None

    fe_consistent = solve_beam_fe(n_elements=n_chosen, mass_formulation="consistent", n_modes=n_modes)
    if wing_runtime.boundary_type() == "root_springs":
        # Full-system spring BCs are only implemented with consistent mass.
        fe_lumped = fe_consistent
    else:
        fe_lumped = solve_beam_fe(n_elements=n_chosen, mass_formulation="lumped", n_modes=n_modes)
    if run_mystran:
        mystran_res = run_mystran_modal(work_dir=out_dir, n_elements=n_chosen, n_modes=n_modes)
    else:
        mystran_res = MystranResult(
            available=False,
            status="not_run",
            reason="run_mystran disabled in wing configuration",
            deck_path=str(out_dir / "wing_sol103.dat"),
            f06_path=None,
            n_elements=n_chosen,
            y_nodes=np.array([]),
            modes=(),
            root_max_disp=None,
        )

    uniform_val = _run_uniform_analytical_validation(n_elements=n_chosen)
    convergence = _run_mesh_convergence()
    comparison_rows = _build_comparison_rows(
        rr_rebuilt=rr_for_comparison,
        rr_printed=rr_printed,
        fe_consistent=fe_consistent,
        fe_lumped=fe_lumped,
        mystran_res=mystran_res,
    )

    # Full spectrum for Beam FE (consistent & lumped) and MYSTRAN (first 8 modes)
    spectrum_rows = []
    spectrum_n = min(8, len(fe_consistent.modes))
    for k in range(spectrum_n):
        m_c = fe_consistent.modes[k]
        m_l = fe_lumped.modes[k]
        mys_f = float(mystran_res.modes[k].frequency_hz) if mystran_res.status == "ok" and k < len(mystran_res.modes) else None
        spectrum_rows.append(
            {
                "mode_index": k + 1,
                "mode_label": m_c.mode_label,
                "character": m_c.character,
                "se_bending_pct": float(100.0 * m_c.se_bending_fraction),
                "ke_bending_pct": float(100.0 * m_c.ke_bending_fraction),
                "beam_fe_consistent_hz": float(m_c.frequency_hz),
                "beam_fe_lumped_hz": float(m_l.frequency_hz),
                "mystran_hz": mys_f,
                "mystran_vs_fe_lumped_pct": _pct_diff(mys_f, m_l.frequency_hz),
                "mystran_vs_fe_consistent_pct": _pct_diff(mys_f, m_c.frequency_hz),
            }
        )

    mystran_max_vs_lumped = (
        float(max(abs(r["mystran_vs_fe_lumped_pct"]) for r in spectrum_rows if r["mystran_vs_fe_lumped_pct"] is not None))
        if mystran_res.status == "ok"
        else None
    )
    mystran_max_vs_consistent_paired = (
        float(max(abs(r["diff_mystran_vs_beam_fe_consistent_pct"]) for r in comparison_rows if r["diff_mystran_vs_beam_fe_consistent_pct"] is not None))
        if mystran_res.status == "ok"
        else None
    )

    validation = {
        "uniform_beam_vs_analytical": uniform_val,
        "mesh_convergence": {
            "chosen_n_elements": n_chosen,
            "finest_n_elements": CONVERGENCE_MESHES[-1],
            "all_first_4_ascending_monotonic": convergence["all_first_4_ascending_monotonic"],
            "all_monotonic": convergence["all_monotonic"],
            "all_monotonic_from_n6": convergence["all_monotonic_from_n6"],
            "chosen_vs_finest_pct": convergence["chosen_vs_finest_pct"],
            "max_chosen_vs_finest_pct": convergence["max_chosen_vs_finest_pct"],
        },
        "rayleigh_ritz_matrices": (
            {
                "K_rebuilt_vs_printed": k_cmp,
                "M_rebuilt_vs_printed": m_cmp,
                "M_rebuilt_spd": bool(np.all(np.linalg.eigvalsh(rr_rebuilt.M) > 0.0)),
                "M_printed_spd": bool(np.all(np.linalg.eigvalsh(rr_printed.M) > 0.0)),
                "M11_rebuilt": float(rr_rebuilt.M[0, 0]),
                "M11_printed": float(rr_printed.M[0, 0]),
                "M33_rebuilt": float(rr_rebuilt.M[2, 2]),
                "M33_printed": float(rr_printed.M[2, 2]),
                "m11_breakdown": m11_breakdown,
                "m33_breakdown": m33_breakdown,
                "implied_rho_a_scaling_diagnostic": rho_a_scaling_diag,
            }
            if rr_printed_diag and rr_printed is not None
            else (
                {"M_rebuilt_spd": bool(np.all(np.linalg.eigvalsh(rr_rebuilt.M) > 0.0))}
                if rr_rebuilt is not None
                else {"skipped_reason": rr_comparison_skipped_reason}
            )
        ),
        "cross_method": {
            "mystran_status": mystran_res.status,
            "mystran_reason": mystran_res.reason,
            "mystran_root_max_disp": mystran_res.root_max_disp,
            "mystran_max_diff_vs_fe_lumped_pct": mystran_max_vs_lumped,
            "mystran_max_diff_vs_fe_consistent_paired_pct": mystran_max_vs_consistent_paired,
            "rr_upper_bound_all_paired": all(
                r["rr_rebuilt_ge_beam_fe"] for r in comparison_rows if r["rr_rebuilt_ge_beam_fe"] is not None
            )
            if rr_rebuilt is not None
            else None,
        },
    }

    summary = {
        "inputs": {
            "geometry": wing_runtime.geometry_or_default(),
            "sections": [
                {
                    "name": s.name,
                    "y_start": s.y_start,
                    "y_end": s.y_end,
                    "ei": s.ei,
                    "gj": s.gj,
                    "xf": s.xf,
                    "rho_a": s.rho_a,
                    "page_ref": s.page_ref,
                }
                for s in wing_runtime.sections_or_default()
            ],
            "actuator": wing_runtime.actuator_or_default(),
            **({"thesis_fe_model": THESIS_FE_MODEL_SUMMARY} if fe_model_summary else {}),
        },
        "rayleigh_ritz": {
            **(
                {"comparison_skipped_reason": rr_comparison_skipped_reason}
                if rr_comparison_skipped_reason
                else {}
            ),
            **(
                {
                    "rebuilt": {
                        "M": rr_rebuilt.M.tolist(),
                        "K": rr_rebuilt.K.tolist(),
                        "modes": [
                            {
                                "mode_index": m.mode_index,
                                "mode_label": m.mode_label,
                                "dominant_type": m.dominant_type,
                                "character": m.character,
                                "frequency_hz": float(m.frequency_hz),
                                "se_bending_pct": float(100.0 * m.se_bending_fraction),
                                "ke_bending_pct": float(100.0 * m.ke_bending_fraction),
                                "eigenvector": m.eigenvector.tolist(),
                            }
                            for m in rr_rebuilt.modes
                        ],
                    },
                }
                if rr_rebuilt is not None
                else {"rebuilt": None}
            ),
            **(
                {
                    "printed": {
                        "M": rr_printed.M.tolist(),
                        "K": rr_printed.K.tolist(),
                        "modes": [
                            {
                                "mode_index": m.mode_index,
                                "mode_label": m.mode_label,
                                "dominant_type": m.dominant_type,
                                "character": m.character,
                                "frequency_hz": float(m.frequency_hz),
                                "se_bending_pct": float(100.0 * m.se_bending_fraction),
                                "ke_bending_pct": float(100.0 * m.ke_bending_fraction),
                                "eigenvector": m.eigenvector.tolist(),
                            }
                            for m in rr_printed.modes
                        ],
                    },
                    "K_printed_raw_page_ref": PRINTED_MATRICES["page_ref"],
                }
                if rr_printed_diag and rr_printed is not None
                else {}
            ),
        },
        "beam_fe": {
            "chosen_n_elements": n_chosen,
            "spectrum_first_8": spectrum_rows,
        },
        "mystran": {
            "available": mystran_res.available,
            "status": mystran_res.status,
            "reason": mystran_res.reason,
            "n_elements": mystran_res.n_elements,
            "root_max_disp": mystran_res.root_max_disp,
        },
        "comparison_table": comparison_rows,
        "validation": validation,
        "convergence": convergence,
        **(
            {
                "thesis_reference": {
                    "label": THESIS_REFERENCE_LABEL,
                    "modal_table5": THESIS_MODAL_TABLE5,
                    "flutter": STAGE03_FLUTTER_TARGETS,
                },
                "assumptions": [
                    "Spanwise section boundaries are taken as 0-0.5 m (inner), 0.5-1.0 m (middle), and 1.0-1.5 m (outer) per thesis Eq. 6 (p.8).",
                    "Sectional mass density rhoA is distributed uniformly over chord x in [0, c], with the control surface modelled massless (thesis p.8).",
                    "Actuator mass mA = 0.38 kg is treated as a rigid point mass at (xA, yA) = (0.30, 0.75) m referenced to the middle-section flexural axis xf_m = 0.184 m (thesis p.23).",
                    "Consistent with thesis Eq. 4-7, the bending deflection w(y) is treated as continuous along the local flexural axis despite the piecewise step in xf between sections (0.149 -> 0.184 -> 0.171 m).",
                    "Euler-Bernoulli bending (zero transverse shear) and St-Venant uniform torsion (no warping restraint) are used in both beam_fe and the MYSTRAN CBAR deck.",
                    "In MYSTRAN SOL 103, DOFs 1, 2, and 6 (in-plane chordwise translation, axial translation, and in-plane rotation) are constrained on all grids so the 3-D CBAR model matches the 1-D bending-torsion formulation with lumped CONM2 mass.",
                ],
            }
            if table5_ref
            else {"assumptions": []}
        ),
    }

    results_dir.joinpath("summary.json").write_text(dumps_artifact(summary), encoding="utf-8")
    results_dir.joinpath("convergence.json").write_text(dumps_artifact(convergence), encoding="utf-8")
    results_dir.joinpath("validation.json").write_text(dumps_artifact(validation), encoding="utf-8")
    _write_comparison_csv(comparison_rows, results_dir / "comparison.csv")
    _write_comparison_md(comparison_rows, results_dir / "comparison.md")
    if table5_ref:
        results_dir.joinpath("thesis_nastran_reference.json").write_text(
            json.dumps(_thesis_nastran_reference_payload(), indent=2) + "\n",
            encoding="utf-8",
        )

    _plot_mode_shapes_fe(fe_consistent, figures_dir / "mode_shapes_fe.png")
    if rr_printed_diag and rr_printed is not None and rr_rebuilt is not None:
        _plot_mode_shapes_rr(rr_rebuilt, fe_consistent, figures_dir / "mode_shapes_rr.png")
    _plot_mesh_convergence(convergence, figures_dir / "mesh_convergence.png")
    _plot_method_comparison(comparison_rows, figures_dir / "method_comparison.png")

    if (
        fe_model_summary
        and not os.environ.get("AFS_WING_VERIFY_ROOT")
        and not os.environ.get("AFS_WING_BUILD_STAGE_ROOT")
    ):
        docs_assets = paths.repo_root / "docs" / "assets"
        docs_assets.mkdir(parents=True, exist_ok=True)
        shutil.copy2(figures_dir / "mode_shapes_fe.png", docs_assets / "mode_shapes_fe.png")

    return summary


def main() -> None:
    summary = run_all()
    results_dir = _paths().results_dir
    print(f"Stage 01 complete. Results written to {results_dir}")
    print(f"MYSTRAN status: {summary['mystran']['status']}")
    if os.environ.get("AFS_WING_REQUIRE_MYSTRAN") == "1" and summary["mystran"]["status"] != "ok":
        raise SystemExit(
            f"MYSTRAN required but status={summary['mystran']['status']!r}: "
            f"{summary['mystran'].get('reason')}"
        )
    print((results_dir / "comparison.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
