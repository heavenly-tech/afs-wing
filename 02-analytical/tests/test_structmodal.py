"""Tests for Stage 1 modal baseline (02-analytical pipeline + 01-structure FE)."""

from __future__ import annotations

import csv
import shutil
from pathlib import Path

import numpy as np
import pytest

from common.thesis_data import PRINTED_MATRICES, WING_GEOMETRY, WING_SECTIONS
from analytical.analytical import (
    uniform_cantilever_bending_hz,
    uniform_cantilever_torsion_hz,
)
from structure.beam_fe import (
    assemble_beam_fe,
    solve_beam_fe,
    solve_uniform_beam_fe,
)
from structure.mystran_model import run_mystran_modal, write_mystran_deck
from analytical.rayleigh_ritz import (
    build_rayleigh_ritz_matrices,
    compare_matrices,
    compute_implied_rho_a_scaling_diagnostic,
    compute_m11_breakdown,
    compute_m33_breakdown,
    solve_rayleigh_ritz,
    solve_rayleigh_ritz_printed,
    solve_rayleigh_ritz_rebuilt,
)
PAIRED_MODE_SPECS = (
    ("1st torsion", "1st_torsion"),
    ("1st bending", "1st_bending"),
    ("2nd torsion", "2nd_torsion"),
    ("2nd bending", "2nd_bending"),
)

from common.mode_labeling import select_paired_mode_slots
from pipeline.modal_pipeline import (
    CHOSEN_N_ELEMENTS,
    COMPARISON_CSV_COLUMNS,
    COMPARISON_MD_HEADERS,
    CONVERGENCE_MESHES,
    _build_comparison_rows,
    _mode_label_for_slot,
    _write_comparison_csv,
    _write_comparison_md,
)


def _paired_mode_labels(fe_res) -> list[tuple[str, str]]:
    """Comparison slot → strict KE mode_label (None if unresolved)."""
    return [
        (s.slot, lbl)
        for s in select_paired_mode_slots(fe_res.modes)
        if (lbl := _mode_label_for_slot(fe_res, s))
    ]


def test_uniform_beam_fe_matches_analytical_within_0p1_pct() -> None:
    """Uncoupled uniform beam FE matches closed-form bending & torsion within 0.1%."""
    L = WING_GEOMETRY["span_b"]
    c = WING_GEOMETRY["chord_c"]
    sec = WING_SECTIONS[0]
    ei = sec.ei
    gj = sec.gj
    m_len = sec.rho_a * c
    i_theta_len = sec.rho_a * (c**3) / 12.0

    ana_b = uniform_cantilever_bending_hz(L, ei, m_len, n_modes=3)
    ana_t = uniform_cantilever_torsion_hz(L, gj, i_theta_len, n_modes=3)

    fe_res = solve_uniform_beam_fe(
        length=L,
        ei=ei,
        gj=gj,
        mass_per_length=m_len,
        i_theta_per_length=i_theta_len,
        n_elements=CHOSEN_N_ELEMENTS,
        mass_formulation="consistent",
        n_modes=30,
    )

    fe_b = np.array([m.frequency_hz for m in fe_res.modes if m.dominant_type == "bending"][:3])
    fe_t = np.array([m.frequency_hz for m in fe_res.modes if m.dominant_type == "torsion"][:3])

    assert len(fe_b) == 3
    assert len(fe_t) == 3

    rel_err_b_pct = 100.0 * np.abs(fe_b - ana_b) / ana_b
    rel_err_t_pct = 100.0 * np.abs(fe_t - ana_t) / ana_t

    assert np.all(rel_err_b_pct < 0.1), f"Bending errors (%): {rel_err_b_pct}"
    assert np.all(rel_err_t_pct < 0.1), f"Torsion errors (%): {rel_err_t_pct}"


def test_beam_fe_mesh_convergence_monotonic_and_converged() -> None:
    """Mesh refinement is monotonic and chosen mesh changes < 0.1% vs finest mesh."""
    results = {
        n_el: solve_beam_fe(n_elements=n_el, mass_formulation="consistent", n_modes=10)
        for n_el in CONVERGENCE_MESHES
    }

    # First 4 ascending eigenvalues must decrease monotonically across all nested meshes
    for mode_idx in range(4):
        seq = [results[n].modes[mode_idx].frequency_hz for n in CONVERGENCE_MESHES]
        for a, b in zip(seq[:-1], seq[1:]):
            assert a >= b - 1e-9, f"Mode {mode_idx + 1} non-monotonic: {seq}"

    # All 4 paired physical modes decrease monotonically for N >= 6 (yA on node, torsion spectrum resolved)
    meshes_from_6 = [n for n in CONVERGENCE_MESHES if n >= 6]
    ref_fe = results[meshes_from_6[0]]
    for slot, label in _paired_mode_labels(ref_fe):
        seq = [
            results[n].mode_by_label(label).frequency_hz
            for n in meshes_from_6
            if label in {m.mode_label for m in results[n].modes}
        ]
        for a, b in zip(seq[:-1], seq[1:]):
            assert a >= b - 1e-9, f"{slot} non-monotonic for N>=6: {seq}"

    # Chosen mesh vs finest mesh < 0.1% for every paired mode
    finest = results[CONVERGENCE_MESHES[-1]]
    chosen = results[CHOSEN_N_ELEMENTS]
    for slot, label in _paired_mode_labels(finest):
        f_finest = finest.mode_by_label(label).frequency_hz
        f_chosen = chosen.mode_by_label(label).frequency_hz
        rel_pct = 100.0 * abs(f_chosen - f_finest) / f_finest
        assert rel_pct < 0.1, f"{slot}: chosen N={CHOSEN_N_ELEMENTS} differs by {rel_pct:.4f}% vs finest"


def test_rayleigh_ritz_k_matches_printed_within_rounding() -> None:
    """Rebuilt K matches thesis-printed K (p.24) to 4-decimal MATLAB scaling."""
    M_rebuilt, K_rebuilt = build_rayleigh_ritz_matrices()
    K_printed = np.array(PRINTED_MATRICES["K_struct"], dtype=float)
    M_printed = np.array(PRINTED_MATRICES["M"], dtype=float)

    k_cmp = compare_matrices(K_rebuilt, K_printed, scale=1.0e4, decimals=4)
    assert k_cmp["exact_match_after_rounding"] is True
    assert k_cmp["max_rel_diff_rounded"] < 1e-3

    # Verify the documented M discrepancy (thesis p.17-18 rhoA caveat)
    m11 = compute_m11_breakdown()
    m33 = compute_m33_breakdown()
    assert M_rebuilt[0, 0] == pytest.approx(m11["total_rebuilt"], rel=1e-12)
    assert M_printed[0, 0] == pytest.approx(m11["printed_p24"], rel=1e-12)
    assert M_rebuilt[2, 2] == pytest.approx(m33["total_rebuilt"], rel=1e-12)
    assert M_printed[2, 2] == pytest.approx(m33["printed_p24"], rel=1e-12)


# Frozen regression snapshots from an accepted pipeline run (solver code outputs, not thesis).
_RR_REBUILT_HZ_SNAPSHOT = np.array(
    [15.382108149585333, 43.58523315478388, 80.07668618704335, 347.1604207537768]
)
_RR_PRINTED_HZ_SNAPSHOT = np.array(
    [17.167765408284005, 48.61317242339886, 81.9815398684995, 322.1889848133128]
)
_M11_REBUILT_PIN = 0.07277592592592592
_M33_REBUILT_PIN = 0.003806885351851851


def test_rayleigh_ritz_printed_and_rebuilt_frequencies_snapshot() -> None:
    """Printed vs rebuilt RR spectra (computed); regression pins are code outputs, not thesis."""
    rr_printed = solve_rayleigh_ritz_printed()
    rr_rebuilt = solve_rayleigh_ritz_rebuilt()

    f_prt = rr_printed.frequencies_hz
    f_reb = rr_rebuilt.frequencies_hz

    M_rebuilt, K_rebuilt = build_rayleigh_ritz_matrices()
    f_rebuilt_direct = solve_rayleigh_ritz(M_rebuilt, K_rebuilt, source="rebuilt_test").frequencies_hz
    assert f_reb == pytest.approx(f_rebuilt_direct, rel=1e-12)

    M_printed = np.array(PRINTED_MATRICES["M"], dtype=float)
    K_printed = np.array(PRINTED_MATRICES["K_struct"], dtype=float)
    f_printed_direct = solve_rayleigh_ritz(M_printed, K_printed, source="printed_test").frequencies_hz
    assert f_prt == pytest.approx(f_printed_direct, rel=1e-12)

    assert f_reb == pytest.approx(_RR_REBUILT_HZ_SNAPSHOT, rel=1e-6)
    assert f_prt == pytest.approx(_RR_PRINTED_HZ_SNAPSHOT, rel=1e-6)

    m11 = compute_m11_breakdown()
    m33 = compute_m33_breakdown()
    assert M_rebuilt[0, 0] == pytest.approx(m11["total_rebuilt"], rel=1e-12)
    assert M_rebuilt[2, 2] == pytest.approx(m33["total_rebuilt"], rel=1e-12)
    assert m11["total_rebuilt"] == pytest.approx(_M11_REBUILT_PIN, rel=1e-6)
    assert m33["total_rebuilt"] == pytest.approx(_M33_REBUILT_PIN, rel=1e-6)
    assert len(f_prt) == 4 and len(f_reb) == 4
    assert np.all(np.diff(f_prt) > 0.0)
    assert np.all(np.diff(f_reb) > 0.0)
    assert not np.allclose(f_prt, f_reb, rtol=0.01)

    # Verify Rayleigh-Ritz upper-bound property vs converged consistent Beam FE
    fe_res = solve_beam_fe(n_elements=CHOSEN_N_ELEMENTS, mass_formulation="consistent", n_modes=10)
    for slot, label in _paired_mode_labels(fe_res):
        f_rr = rr_rebuilt.mode_by_label(label).frequency_hz
        f_fe = fe_res.mode_by_label(label).frequency_hz
        assert f_rr >= f_fe, f"RR upper bound violated for {slot}: {f_rr} < {f_fe}"


def test_mass_matrices_symmetric_positive_definite() -> None:
    """Rebuilt RR, printed RR, and Beam FE free-DOF mass matrices are SPD."""
    M_rebuilt, _ = build_rayleigh_ritz_matrices()
    M_printed = np.array(PRINTED_MATRICES["M"], dtype=float)
    assembled = assemble_beam_fe(n_elements=24, mass_formulation="consistent")
    M_fe_free = assembled["M"][3:, 3:]

    for name, mat in (("M_rebuilt", M_rebuilt), ("M_printed", M_printed), ("M_fe_free", M_fe_free)):
        assert np.allclose(mat, mat.T, atol=1e-14), f"{name} is not symmetric"
        eigs = np.linalg.eigvalsh(mat)
        assert np.all(eigs > 0.0), f"{name} is not positive definite: min eig={eigs.min()}"


def test_clamped_root_boundary_conditions() -> None:
    """All mode shapes vanish at the clamped root y = 0."""
    for formulation in ("consistent", "lumped"):
        fe_res = solve_beam_fe(n_elements=24, mass_formulation=formulation, n_modes=6)
        assert fe_res.y_nodes[0] == 0.0
        for mode in fe_res.modes:
            assert mode.w[0] == 0.0
            assert mode.dw_dy[0] == 0.0
            assert mode.theta[0] == 0.0

    rr_res = solve_rayleigh_ritz_rebuilt()
    y_root = np.array([0.0])
    for mode in rr_res.modes:
        w0, th0 = rr_res.evaluate_mode_shape(mode.mode_index, y_root)
        assert w0[0] == 0.0
        assert th0[0] == 0.0


def test_mystran_deck_writer(tmp_path: Path) -> None:
    """pyNastran BDF deck writer creates a valid SOL 103 input deck without solver."""
    deck_path, y_nodes = write_mystran_deck(tmp_path / "test_wing.dat", n_elements=24, n_modes=6)
    assert deck_path.exists()
    assert len(y_nodes) == 25
    text = deck_path.read_text(encoding="utf-8")
    assert "SOL 103" in text
    assert "CBAR" in text
    assert "CONM2" in text
    assert "EIGRL" in text
    assert "SPC1" in text


@pytest.mark.skipif(shutil.which("mystran") is None, reason="mystran binary not found on PATH")
def test_mystran_matches_beam_fe_lumped_within_2_pct(tmp_path: Path) -> None:
    """MYSTRAN SOL 103 frequencies agree with lumped Beam FE within 2%."""
    n_el = CHOSEN_N_ELEMENTS
    mys_res = run_mystran_modal(work_dir=tmp_path, n_elements=n_el, n_modes=10)
    fe_lump = solve_beam_fe(n_elements=n_el, mass_formulation="lumped", n_modes=10)

    assert mys_res.status == "ok", f"MYSTRAN failed: {mys_res.reason}"
    assert mys_res.root_max_disp == pytest.approx(0.0, abs=1e-12)
    assert len(mys_res.modes) >= 7

    for slot, label in _paired_mode_labels(fe_lump):
        f_mys = mys_res.mode_by_label(label).frequency_hz
        f_fe = fe_lump.mode_by_label(label).frequency_hz
        rel_pct = 100.0 * abs(f_mys - f_fe) / f_fe
        assert rel_pct < 2.0, f"{slot}: MYSTRAN {f_mys:.3f} Hz vs FE lumped {f_fe:.3f} Hz ({rel_pct:.3f}%)"


def test_m11_and_m33_breakdown_and_implied_scaling_diagnostic() -> None:
    """Term-by-term M11/M33 breakdown sums to M_rebuilt and shows non-uniform implied scaling."""
    M_rebuilt, _ = build_rayleigh_ritz_matrices()
    m11 = compute_m11_breakdown()
    m33 = compute_m33_breakdown()
    diag = compute_implied_rho_a_scaling_diagnostic(m11, m33)

    # Term-by-term sums reproduce M_rebuilt diagonal entries to machine precision
    sec_sum_11 = sum(s["contribution"] for s in m11["sections"])
    assert sec_sum_11 == pytest.approx(m11["distributed_subtotal"], rel=1e-12)
    assert m11["distributed_subtotal"] + m11["actuator"]["contribution"] == pytest.approx(
        M_rebuilt[0, 0], rel=1e-12
    )
    assert m11["total_rebuilt"] == pytest.approx(M_rebuilt[0, 0], rel=1e-12)
    assert len(m11["sections"]) == 3

    sec_sum_33 = sum(s["contribution"] for s in m33["sections"])
    assert sec_sum_33 == pytest.approx(m33["distributed_subtotal"], rel=1e-12)
    assert m33["distributed_subtotal"] + m33["actuator"]["contribution"] == pytest.approx(
        M_rebuilt[2, 2], rel=1e-12
    )
    assert m33["total_rebuilt"] == pytest.approx(M_rebuilt[2, 2], rel=1e-12)

    # Implied distributed-mass scaling reproduces printed diagonal when applied to non-actuator part
    f11 = m11["implied_distributed_mass_factor"]["factor"]
    f33 = m33["implied_distributed_mass_factor"]["factor"]
    assert f11 * m11["distributed_subtotal"] + m11["actuator"]["contribution"] == pytest.approx(
        PRINTED_MATRICES["M"][0][0], rel=1e-12
    )
    assert f33 * m33["distributed_subtotal"] + m33["actuator"]["contribution"] == pytest.approx(
        PRINTED_MATRICES["M"][2][2], rel=1e-12
    )
    assert "diagnostic only, not used" in m11["implied_distributed_mass_factor"]["label"]
    assert "diagnostic only, not used" in m33["implied_distributed_mass_factor"]["label"]
    assert "diagnostic only, not used" in diag["label"]

    # Implied M11 and M33 factors disagree substantially -> not a simple uniform rhoA scaling
    assert diag["consistent_with_uniform_rho_a_scaling"] is False
    assert diag["abs_factor_difference"] > 0.1


def test_comparison_table_columns_and_pct_diff_convention(tmp_path: Path) -> None:
    """Comparison CSV and MD place baseline first with exact column order and % diff formula."""
    rr_rebuilt = solve_rayleigh_ritz_rebuilt()
    rr_printed = solve_rayleigh_ritz_printed()
    fe_con = solve_beam_fe(n_elements=CHOSEN_N_ELEMENTS, mass_formulation="consistent", n_modes=10)
    fe_lmp = solve_beam_fe(n_elements=CHOSEN_N_ELEMENTS, mass_formulation="lumped", n_modes=10)

    from structure.mystran_model import MystranResult

    dummy_mys = MystranResult(
        available=False,
        status="not_run",
        reason="test",
        n_elements=CHOSEN_N_ELEMENTS,
        y_nodes=fe_con.y_nodes,
        deck_path=None,
        f06_path=None,
        modes=(),
        root_max_disp=None,
    )
    rows = _build_comparison_rows(rr_rebuilt, rr_printed, fe_con, fe_lmp, dummy_mys)

    # Check % diff = (model - thesis) / thesis * 100
    for r in rows:
        if r["thesis_analytical_hz"] is None:
            continue
        assert r["diff_rr_rebuilt_vs_thesis_ana_pct"] == pytest.approx(
            100.0 * (r["rr_rebuilt_hz"] - r["thesis_analytical_hz"]) / r["thesis_analytical_hz"]
        )
        assert r["diff_rr_printed_vs_thesis_ana_pct"] == pytest.approx(
            100.0 * (r["rr_printed_hz"] - r["thesis_analytical_hz"]) / r["thesis_analytical_hz"]
        )

    csv_path = tmp_path / "comparison.csv"
    md_path = tmp_path / "comparison.md"
    _write_comparison_csv(rows, csv_path)
    _write_comparison_md(rows, md_path)

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        header = next(csv.reader(fh))
    assert tuple(header) == COMPARISON_CSV_COLUMNS

    md_lines = md_path.read_text(encoding="utf-8").splitlines()
    expected_md_header = "| " + " | ".join(COMPARISON_MD_HEADERS) + " |"
    assert md_lines[0] == expected_md_header
    assert COMPARISON_MD_HEADERS == (
        "Mode",
        "RR baseline (Hz)",
        "Beam FE converged (Hz)",
        "MYSTRAN (Hz)",
        "Thesis analytical ref (Hz, p.13)",
        "% diff RR baseline vs thesis analytical",
        "RR printed matrices (diagnostic, Hz)",
        "% diff RR printed vs thesis analytical",
    )
