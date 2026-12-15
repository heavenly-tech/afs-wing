#!/usr/bin/env python3
"""Regenerate analytical artifacts and report MYSTRAN Hz drift vs git HEAD (same machine).

Compares every MYSTRAN Hz leaf that verify-generated-artifacts checks:
summary.json mystran_hz fields and MYSTRAN SOL 103 values_hz in figure_data.
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable

sys.path.insert(0, str(ROOT / "scripts"))
from mystran_verify_leaves import (  # noqa: E402
    MYSTRAN_ARTIFACT_PATHS,
    collect_mystran_hz_leaves,
    load_leaves_from_json_path,
    load_leaves_from_json_text,
)


def _load_json_from_git(rel: str) -> str:
    return subprocess.check_output(["git", "show", f"HEAD:{rel}"], cwd=ROOT, text=True)


def _regen_analytical_tree(tmp: Path) -> Path:
    """Same regeneration layout as verify-generated-artifacts (_run_regeneration partial)."""
    from afs_wing.loaders import load_wing_config
    from afs_wing.pipeline.stages.section_properties import run_section_properties
    from common import wing_runtime

    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + (f":{env['PYTHONPATH']}" if env.get("PYTHONPATH") else "")
    env["AFS_WING_VERIFY_ROOT"] = str(tmp)
    env.setdefault("AFS_WING_REQUIRE_MYSTRAN", "1")
    wing_runtime.clear()
    thesis = ROOT / "wings" / "thesis.yaml"
    cfg = load_wing_config(thesis)
    sec_dir = tmp / "section_props"
    sec_dir.mkdir(parents=True, exist_ok=True)
    sec = run_section_properties(cfg, {}, sec_dir)
    wing_runtime.activate_from_config(cfg, sec.strips)
    subprocess.check_call([PYTHON, str(ROOT / "02-analytical" / "run.py")], cwd=ROOT, env=env)
    return tmp / "02-analytical" / "results"


def _artifact_key(rel: str, leaf_path: str) -> tuple[str, str]:
    return (rel, leaf_path)


def main() -> None:
    committed_map: dict[tuple[str, str], float] = {}
    for rel in MYSTRAN_ARTIFACT_PATHS:
        if not rel.endswith(".json"):
            continue
        try:
            text = _load_json_from_git(rel)
        except subprocess.CalledProcessError:
            continue
        for leaf, hz in load_leaves_from_json_text(text).items():
            committed_map[_artifact_key(rel, leaf)] = hz

    with tempfile.TemporaryDirectory(prefix="afs-wing-mys-drift-") as tmpdir:
        results = _regen_analytical_tree(Path(tmpdir))
        regen_map: dict[tuple[str, str], float] = {}
        summary_path = results / "summary.json"
        if summary_path.is_file():
            for leaf, hz in load_leaves_from_json_path(summary_path).items():
                regen_map[_artifact_key("02-analytical/results/summary.json", leaf)] = hz
        fig = results / "figure_data" / "method_comparison.json"
        if fig.is_file():
            for leaf, hz in load_leaves_from_json_path(fig).items():
                regen_map[
                    _artifact_key("02-analytical/results/figure_data/method_comparison.json", leaf)
                ] = hz

    if not committed_map:
        print("measure-mystran-verify-drift: no MYSTRAN Hz leaves at git HEAD", file=sys.stderr)
        raise SystemExit(1)

    max_abs = 0.0
    max_rel = 0.0
    worst: tuple[str, str, float, float] | None = None
    compared = 0
    for key, c_hz in sorted(committed_map.items()):
        rel, leaf = key
        r_hz = regen_map.get(key)
        if r_hz is None:
            print(f"  missing regen leaf: {rel} {leaf}", file=sys.stderr)
            continue
        compared += 1
        abs_d = abs(c_hz - r_hz)
        denom = max(abs(c_hz), abs(r_hz), 1e-30)
        rel_d = abs_d / denom
        if abs_d > max_abs:
            max_abs = abs_d
            worst = (rel, leaf, c_hz, r_hz)
        max_rel = max(max_rel, rel_d)

    machine = f"{platform.system()}/{platform.machine()}"
    print(f"measure-mystran-verify-drift machine={machine}")
    print(f"  mystran_hz leaves compared: {compared}")
    print(f"  max_abs_hz={max_abs:.9f} max_rel={max_rel:.6e}")
    if worst:
        rel, leaf, c, r = worst
        print(f"  worst_abs artifact={rel} path={leaf}")
        print(f"    committed={c!r} regen={r!r} abs_diff={abs(c - r):.9f}")
    mystran_atol = float(os.environ.get("AFS_WING_VERIFY_MYSTRAN_HZ_ATOL", "1e-4"))
    print(f"  verify_MYSTRAN_HZ_ATOL={mystran_atol}")
    if max_abs > mystran_atol:
        print(
            f"  NOTE: max_abs_hz exceeds atol (cross-arch committed baseline or stale artifacts)",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()