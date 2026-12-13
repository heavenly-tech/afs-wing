"""Smoke test for Stage 03 flutter thesis targets."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


def _load_targets_module():
    path = Path(__file__).resolve().parents[1] / "targets.py"
    spec = importlib.util.spec_from_file_location("stage03_targets", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stage03_targets_and_json_writer(tmp_path: Path) -> None:
    mod = _load_targets_module()
    out = tmp_path / "targets.json"
    data = mod.write_targets(out)

    assert out.exists()
    assert data["status"] == "not_reproduced"
    assert data["targets"]["open_loop_flutter_speed_ms"] == pytest.approx(67.8)
    assert data["targets"]["open_loop_flutter_freq_hz"] == pytest.approx(30.3)
    assert data["targets"]["closed_loop_flutter_free_max_ms"] == pytest.approx(100.0)
