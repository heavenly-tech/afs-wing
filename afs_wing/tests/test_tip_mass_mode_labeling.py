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
from common.mode_labeling import (
    KE_DOMINANT_FRACTION,
    is_ke_bending_dominant,
    is_ke_torsion_dominant,
    relabel_modes_by_shape,
    select_paired_mode_slots,
)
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
    assert wing_runtime.point_masses_or_default()
    res = solve_beam_fe(n_elements=96, n_modes=n_modes, mass_formulation="consistent")
    slots = select_paired_mode_slots(res.modes)
    # Keep runtime active for assertions; caller clears.
    return res, slots


def _torsion_ordinals_monotonic_in_hz(modes) -> None:
    relabeled = relabel_modes_by_shape(modes)
    torsion = [
        m
        for m in sorted(relabeled, key=lambda x: x.frequency_hz)
        if "torsion" in m.mode_label and m.mode_label[0].isdigit()
    ]
    freqs = [m.frequency_hz for m in torsion]
    assert freqs == sorted(freqs)


@pytest.mark.parametrize("n_modes", [10, 12])
def test_tip_mass_ke_labels_and_pairing_slots(n_modes: int) -> None:
    res, slots = _run_tip_mass(n_modes)
    try:
        relabeled = relabel_modes_by_shape(res.modes)
        for m in relabeled:
            if is_ke_bending_dominant(m):
                assert "bending" in m.mode_label
                assert float(m.ke_bending_fraction) >= KE_DOMINANT_FRACTION
            elif is_ke_torsion_dominant(m):
                assert "torsion" in m.mode_label
                assert float(m.ke_bending_fraction) <= (1.0 - KE_DOMINANT_FRACTION)
            else:
                assert m.mode_label.startswith("coupled_"), m.mode_label

        _torsion_ordinals_monotonic_in_hz(res.modes)

        assert len(slots) == 4
        assert slots[0].slot == "1st torsion"
        for s in slots:
            if s.status == "not_identifiable":
                assert s.mode_label is None
                assert s.reason

        first_b = next((s for s in slots if s.slot == "1st bending" and s.status == "identified"), None)
        assert first_b is not None
        m1b = next(m for m in relabeled if m.mode_label == first_b.mode_label)
        assert m1b.frequency_hz == pytest.approx(7.77, abs=0.05)
        assert is_ke_bending_dominant(m1b)

        second_b = slots[3]
        assert second_b.slot == "2nd bending"
        assert second_b.status == "not_identifiable"
        if second_b.coupled_display is not None:
            assert second_b.coupled_display.startswith("coupled,")

        at_21 = next(m for m in relabeled if abs(m.frequency_hz - 21.3) < 0.5)
        assert at_21.mode_label == "coupled_1"
        assert not is_ke_torsion_dominant(at_21)

        at_94 = next(m for m in relabeled if abs(m.frequency_hz - 94.55) < 0.5)
        assert at_94.mode_label == "1st torsion"
        assert is_ke_torsion_dominant(at_94)

        at_257 = next(m for m in relabeled if abs(m.frequency_hz - 257.28) < 0.5)
        assert at_257.mode_label.startswith("coupled_")
        assert not is_ke_bending_dominant(at_257)
    finally:
        wing_runtime.clear()