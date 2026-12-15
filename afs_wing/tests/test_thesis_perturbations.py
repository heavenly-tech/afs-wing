"""Thesis-wing perturbations: shape-based mode labels and RR/FE pairing (H4)."""

from __future__ import annotations

from pathlib import Path

import pytest

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.stages.section_properties import run_section_properties
from afs_wing.schema.wing import PointMass, WingConfig
from common import wing_runtime
from common.mode_labeling import best_mac_rr_mode, select_paired_mode_labels, select_paired_mode_slots
from pipeline.modal_pipeline import _paired_mode_specs
from analytical.rayleigh_ritz import solve_rayleigh_ritz_rebuilt
from structure.beam_fe import solve_beam_fe

ROOT = Path(__file__).resolve().parents[2]
THESIS = ROOT / "wings" / "thesis.yaml"
_SEC = Path("/tmp/afs-wing-thesis-perturb")
def _activate(cfg: WingConfig) -> None:
    wing_runtime.clear()
    sec = run_section_properties(cfg, {}, _SEC)
    wing_runtime.activate_from_config(cfg, sec.strips)


def _scaled_cfg(
    *,
    ei_factor: float = 1.0,
    gj_factor: float = 1.0,
    n_modes: int | None = None,
    point_masses: list | None = None,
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
    updates: dict = {"spars": spars}
    if n_modes is not None:
        updates["analysis"] = cfg.analysis.model_copy(update={"n_modes": n_modes})
    if point_masses is not None:
        updates["point_masses"] = point_masses
    return cfg.model_copy(update=updates)


def _fe(n_modes: int) -> object:
    return solve_beam_fe(n_elements=96, mass_formulation="consistent", n_modes=n_modes)


def test_thesis_baseline_paired_modes() -> None:
    _activate(load_wing_config(THESIS))
    slots = select_paired_mode_slots(_fe(10).modes)
    wing_runtime.clear()
    assert len(slots) == 4
    assert any(s.slot == "1st torsion" and s.status == "identified" for s in slots)
    bend_slots = [s for s in slots if "bending" in s.slot]
    assert len(bend_slots) == 2
    assert any(s.status == "not_identifiable" and s.coupled_display for s in bend_slots)


@pytest.mark.parametrize("n_modes", [10, 12, 40])
def test_ei_only_scaled_labels_modes(n_modes: int) -> None:
    cfg = _scaled_cfg(ei_factor=1.1, gj_factor=1.0, n_modes=n_modes)
    _activate(cfg)
    res = _fe(n_modes)
    specs = _paired_mode_specs(res)
    for _slot, mode_label in specs:
        if mode_label is not None:
            res.mode_by_label(mode_label)
    wing_runtime.clear()
    assert any(s.slot == "2nd bending" for s in select_paired_mode_slots(res.modes))


def test_ei_only_nm40_second_bending_near_230_hz() -> None:
    cfg = _scaled_cfg(ei_factor=1.1, gj_factor=1.0, n_modes=40)
    _activate(cfg)
    res = _fe(40)
    m2 = next(m for m in res.modes if 215.0 < float(m.frequency_hz) < 245.0)
    wing_runtime.clear()
    assert m2.frequency_hz == pytest.approx(230.0, rel=0.04)
    slot_2nd_bend = next(s for s in select_paired_mode_slots(res.modes) if s.slot == "2nd bending")
    assert slot_2nd_bend.coupled_display is not None
    assert "bending" in slot_2nd_bend.coupled_display.lower()


def test_tip_mass_nm40_labels_no_keyerror() -> None:
    cfg = _scaled_cfg(
        n_modes=40,
        point_masses=[PointMass(mass_kg=1.0, x_m=0.25, y_m=1.5, label="tip")],
    )
    _activate(cfg)
    res = _fe(40)
    labels = {m.mode_label for m in res.modes}
    assert any("bending" in lbl for lbl in labels)
    for slot in select_paired_mode_slots(res.modes):
        if slot.status == "identified" and slot.mode_label:
            res.mode_by_label(slot.mode_label)
    wing_runtime.clear()


def test_rr_fe_mac_physically_consistent_thesis_baseline() -> None:
    _activate(load_wing_config(THESIS))
    fe_res = _fe(10)
    rr = solve_rayleigh_ritz_rebuilt()
    assert rr is not None
    y = fe_res.y_nodes
    span_b = float(wing_runtime.geometry_or_default()["span_b"])
    for slot, mode_label in _paired_mode_specs(fe_res):
        if mode_label is None:
            continue
        m_fe = fe_res.mode_by_label(mode_label)
        _, mac = best_mac_rr_mode(m_fe, rr.modes, y_grid=y, span_b=span_b, label=slot)
        assert mac >= 0.5, f"low RR/FE MAC for {slot}: {mac:.3f}"
    wing_runtime.clear()


def test_ei_only_rr_second_bending_bounds_fe() -> None:
    cfg = _scaled_cfg(ei_factor=1.1, gj_factor=1.0, n_modes=40)
    _activate(cfg)
    fe_res = _fe(40)
    fe_m = next(m for m in fe_res.modes if 215.0 < float(m.frequency_hz) < 245.0)
    rr = solve_rayleigh_ritz_rebuilt()
    y = fe_res.y_nodes
    span_b = float(wing_runtime.geometry_or_default()["span_b"])
    rr_m, _mac = best_mac_rr_mode(fe_m, rr.modes, y_grid=y, span_b=span_b, label="2nd bending")
    assert rr_m is not None
    wing_runtime.clear()
    assert float(rr_m.frequency_hz) >= float(fe_m.frequency_hz) * 0.99


def test_smaller_root_chord_still_labels_modes() -> None:
    cfg = load_wing_config(THESIS)
    cfg = cfg.model_copy(
        update={"planform": cfg.planform.model_copy(update={"root_chord_m": 0.6, "tip_chord_m": 0.6})}
    )
    _activate(cfg)
    slots = select_paired_mode_slots(_fe(10).modes)
    wing_runtime.clear()
    assert any(s.slot == "1st torsion" and s.status == "identified" for s in slots)


def test_heavy_actuator_lowers_first_bending() -> None:
    base = load_wing_config(THESIS)
    _activate(base)
    from pipeline.modal_pipeline import _mode_label_for_slot

    fe0 = _fe(8)
    bslot = next(s for s in select_paired_mode_slots(fe0.modes) if s.slot == "1st bending")
    f0 = fe0.mode_by_label(_mode_label_for_slot(fe0, bslot)).frequency_hz
    wing_runtime.clear()
    heavy = base.model_copy(update={"actuator": base.actuator.model_copy(update={"mass_kg": 1.0})})
    _activate(heavy)
    fe1 = _fe(8)
    bslot1 = next(s for s in select_paired_mode_slots(fe1.modes) if s.slot == "1st bending")
    f1 = fe1.mode_by_label(_mode_label_for_slot(fe1, bslot1)).frequency_hz
    wing_runtime.clear()
    assert f1 < f0