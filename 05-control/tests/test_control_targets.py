"""Smoke test for Stage 04 control thesis targets."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


def _load_targets_module():
    path = Path(__file__).resolve().parents[1] / "targets.py"
    spec = importlib.util.spec_from_file_location("stage04_targets", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stage04_targets_and_json_writer(tmp_path: Path) -> None:
    mod = _load_targets_module()
    out = tmp_path / "targets.json"
    data = mod.write_targets(out)

    assert out.exists()
    assert data["status"] == "not_reproduced"
    assert data["targets"]["state_dim_n"] == 8
    assert data["targets"]["ssm_speed_percent_flutter"] == pytest.approx(125.0)
    assert data["targets"]["ssm_min_control_rate_deg_s"] == pytest.approx(18.2)
    assert data["targets"]["ssm_r_scale_min_rate"] == pytest.approx(1000.0)
    assert data["derived_from_thesis_flutter_target"]["ssm_test_airspeed_ms"] == pytest.approx(84.75)
