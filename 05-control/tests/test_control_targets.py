"""Smoke test for Stage 04 control thesis targets."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


def _load_targets_module():
    path = Path(__file__).resolve().parents[1] / "targets.py"
    spec = importlib.util.spec_from_file_location("stage04_targets", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stage04_targets_and_json_writer(tmp_path: Path) -> None:
    mod = _load_targets_module()
    expected = mod.get_targets()
    out = tmp_path / "targets.json"
    data = mod.write_targets(out)

    assert out.exists()
    assert data == expected
    reloaded = json.loads(out.read_text(encoding="utf-8"))
    assert reloaded == expected
    derived = data["derived_from_thesis_flutter_target"]
    assert derived["ssm_test_airspeed_ms"] == (
        derived["thesis_open_loop_flutter_ms"]
        * data["targets"]["ssm_speed_percent_flutter"]
        / 100.0
    )