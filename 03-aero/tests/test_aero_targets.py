"""Smoke test for Stage 02 aerodynamic thesis targets."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


def _load_targets_module():
    path = Path(__file__).resolve().parents[1] / "targets.py"
    spec = importlib.util.spec_from_file_location("stage02_targets", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stage02_targets_and_json_writer(tmp_path: Path) -> None:
    mod = _load_targets_module()
    out = tmp_path / "targets.json"
    data = mod.write_targets(out)

    assert out.exists()
    assert data["status"] == "not_reproduced"
    assert data["targets"]["rho_kg_m3"] == pytest.approx(1.225)
    assert data["targets"]["m_thetadot"] == pytest.approx(-1.2)
    assert data["targets"]["g_chord_fraction"] == pytest.approx(0.30)
    assert len(data["computed_constants"]["section_eccentricities"]) == 3
