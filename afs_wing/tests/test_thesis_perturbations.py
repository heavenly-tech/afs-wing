"""Thesis-wing perturbations: shape-based mode labels stay defined (H4)."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.stages.section_properties import run_section_properties
from afs_wing.schema.wing import PointMass, WingConfig
from common import wing_runtime
from common.mode_labeling import select_paired_mode_labels
from pipeline.modal_pipeline import _paired_mode_specs
from structure.beam_fe import solve_beam_fe

ROOT = Path(__file__).resolve().parents[2]
THESIS = ROOT / "wings" / "thesis.yaml"
_SEC = Path("/tmp/afs-wing-thesis-perturb")


def _activate(cfg: WingConfig) -> None:
    wing_runtime.clear()
    sec = run_section_properties(cfg, {}, _SEC)
    wing_runtime.activate_from_config(cfg, sec.strips)


def _paired_labels(n_elements: int = 96, n_modes: int = 10) -> list[str]:
    res = solve_beam_fe(n_elements=n_elements, mass_formulation="consistent", n_modes=n_modes)
    return select_paired_mode_labels(res.modes)


def test_thesis_baseline_paired_modes() -> None:
    _activate(load_wing_config(THESIS))
    labels = _paired_labels()
    wing_runtime.clear()
    assert len(labels) >= 4
    assert "1st bending" in labels
    assert "1st torsion" in labels


def test_ei_scaled_1p1_still_labels_modes() -> None:
    cfg = load_wing_config(THESIS)
    spars = []
    for sp in cfg.spars:
        sec = sp.section.model_copy(
            update={"ei_nm2": sp.section.ei_nm2 * 1.1, "gj_nm2_rad": sp.section.gj_nm2_rad * 1.1}
        )
        spars.append(sp.model_copy(update={"section": sec}))
    cfg = cfg.model_copy(update={"spars": spars})
    _activate(cfg)
    labels = _paired_labels(n_modes=cfg.analysis.n_modes)
    _paired_mode_specs(solve_beam_fe(n_elements=96, mass_formulation="consistent", n_modes=cfg.analysis.n_modes))
    wing_runtime.clear()
    assert "2nd bending" in labels


def test_smaller_root_chord_still_labels_modes() -> None:
    cfg = load_wing_config(THESIS)
    cfg = cfg.model_copy(
        update={"planform": cfg.planform.model_copy(update={"root_chord_m": 0.6, "tip_chord_m": 0.6})}
    )
    _activate(cfg)
    labels = _paired_labels()
    wing_runtime.clear()
    assert "1st bending" in labels and "1st torsion" in labels


def test_heavy_actuator_lowers_first_bending() -> None:
    base = load_wing_config(THESIS)
    _activate(base)
    f0 = solve_beam_fe(n_elements=24, mass_formulation="consistent", n_modes=8).mode_by_label("1st bending").frequency_hz
    wing_runtime.clear()
    heavy = base.model_copy(update={"actuator": base.actuator.model_copy(update={"mass_kg": 1.0})})
    _activate(heavy)
    f1 = solve_beam_fe(n_elements=24, mass_formulation="consistent", n_modes=8).mode_by_label("1st bending").frequency_hz
    wing_runtime.clear()
    assert f1 < f0


def test_high_n_modes_no_keyerror_on_specs() -> None:
    cfg = load_wing_config(THESIS)
    cfg = cfg.model_copy(update={"analysis": cfg.analysis.model_copy(update={"n_modes": 40})})
    _activate(cfg)
    res = solve_beam_fe(n_elements=96, mass_formulation="consistent", n_modes=40)
    specs = _paired_mode_specs(res)
    for label, _ in specs:
        res.mode_by_label(label)
    wing_runtime.clear()
    assert len(specs) >= 4