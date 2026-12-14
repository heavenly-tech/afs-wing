"""Tip point mass must not mis-label or drop paired comparison modes."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.stages.section_properties import run_section_properties
from afs_wing.schema.wing import PointMass
from common import wing_runtime
from common.mode_labeling import mode_by_label, relabel_modes_by_shape, select_paired_mode_labels
from structure.beam_fe import solve_beam_fe

ROOT = Path(__file__).resolve().parents[2]
_SEC = Path("/tmp/afs-wing-tip-mass-test")


def _run_tip_mass(n_modes: int):
    base = yaml.safe_load((ROOT / "wings" / "thesis.yaml").read_text(encoding="utf-8"))
    cfg_dict = copy.deepcopy(base)
    cfg_dict["point_masses"] = [
        PointMass(mass_kg=1.0, x_m=0.25, y_m=1.5, label="tip").model_dump()
    ]
    cfg_dict["analysis"] = copy.deepcopy(base["analysis"])
    cfg_dict["analysis"]["n_modes"] = n_modes
    _SEC.mkdir(parents=True, exist_ok=True)
    p = _SEC / f"tip_n{n_modes}.yaml"
    yaml.safe_dump(cfg_dict, p.open("w"), default_flow_style=False)
    cfg = load_wing_config(p)
    wing_runtime.clear()
    sec = run_section_properties(cfg, {}, _SEC)
    wing_runtime.activate_from_config(cfg, sec.strips)
    res = solve_beam_fe(n_elements=96, n_modes=n_modes, mass_formulation="consistent")
    labels = select_paired_mode_labels(res.modes)
    wing_runtime.clear()
    return res, labels


@pytest.mark.parametrize("n_modes", [10, 12])
def test_tip_mass_paired_labels_complete(n_modes: int) -> None:
    res, labels = _run_tip_mass(n_modes)
    assert labels == [
        "1st torsion",
        "1st bending",
        "2nd torsion",
        "2nd bending",
    ]
    torsion = mode_by_label(res.modes, "1st torsion")
    assert torsion.frequency_hz == pytest.approx(21.3, abs=0.05)
    second_t = mode_by_label(res.modes, "2nd torsion")
    assert second_t.frequency_hz == pytest.approx(55.75, abs=0.05)
    relabeled = relabel_modes_by_shape(res.modes)
    mode_158 = next(m for m in relabeled if abs(m.frequency_hz - 158.24) < 0.1)
    assert "bending" not in mode_158.mode_label
    assert mode_158.theta_interior_nodes >= 2
    second_b = mode_by_label(res.modes, "2nd bending")
    assert second_b.frequency_hz == pytest.approx(257.28, abs=0.5)
    assert second_b.w_interior_nodes >= 1
    assert not (second_b.w_interior_nodes == 1 and second_b.theta_interior_nodes == 2)