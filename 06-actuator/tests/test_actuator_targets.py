"""Test for Stage 05 actuator thesis targets and Table 3 kinematic check."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pytest


def _load_targets_module():
    path = Path(__file__).resolve().parents[1] / "targets.py"
    spec = importlib.util.spec_from_file_location("stage05_targets", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stage05_targets_and_kinematic_inconsistency(tmp_path: Path) -> None:
    mod = _load_targets_module()
    out = tmp_path / "targets.json"
    data = mod.write_targets(out)

    assert out.exists()
    assert data["status"] == "not_reproduced"
    assert data["targets"]["gamma_max_deg"] == pytest.approx(0.5)
    assert data["targets"]["a_t_max_mm"] == pytest.approx(0.5)
    assert data["targets"]["delta_max_deg"] == pytest.approx(20.0)
    assert data["targets"]["b_t_mm"] == pytest.approx(1.737)
    assert data["targets"]["stack_mass_kg"] == pytest.approx(0.033)
    assert data["targets"]["actuator_total_mass_kg"] == pytest.approx(0.380)

    kc = data["kinematic_consistency_check"]
    expected_deg = math.degrees(math.atan(0.5 / 1.737))
    assert kc["computed_delta_max_deg"] == pytest.approx(expected_deg, rel=1e-9)
    assert kc["baseline_delta_max_deg"] == pytest.approx(expected_deg, rel=1e-9)
    assert round(kc["computed_delta_max_deg"], 1) == 16.1
    assert kc["discrepancy_pct"] == pytest.approx(100.0 * (expected_deg - 20.0) / 20.0, rel=1e-9)
    assert kc["is_consistent"] is False
    assert kc["b_t_required_for_tabulated_delta_mm"] == pytest.approx(
        0.5 / math.tan(math.radians(20.0)), rel=1e-9
    )
