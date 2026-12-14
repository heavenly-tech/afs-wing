#!/usr/bin/env python3
"""Regenerate analytical artifacts and report MYSTRAN Hz drift vs git HEAD (same machine).

Used on Woodpecker macmini (linux/arm64) to record architecture-sensitive verify drift.
Prints max absolute and relative differences for every compared ``mystran_hz`` leaf.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def _load_json_from_git(rel: str) -> Any:
    out = subprocess.check_output(["git", "show", f"HEAD:{rel}"], cwd=ROOT, text=True)
    return json.loads(out)


def _collect_mystran_hz(obj: Any, path: str = "$") -> list[tuple[str, float]]:
    found: list[tuple[str, float]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}"
            if k == "mystran_hz" and isinstance(v, (int, float)):
                found.append((p, float(v)))
            else:
                found.extend(_collect_mystran_hz(v, p))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            found.extend(_collect_mystran_hz(v, f"{path}[{i}]"))
    return found


def _regen_summary(tmp: Path) -> dict[str, Any]:
    from afs_wing.loaders import load_wing_config
    from afs_wing.pipeline.stages.section_properties import run_section_properties
    from common import wing_runtime

    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + (
        f":{env['PYTHONPATH']}" if env.get("PYTHONPATH") else ""
    )
    env["AFS_WING_BUILD_STAGE_ROOT"] = str(tmp)
    env.setdefault("AFS_WING_REQUIRE_MYSTRAN", "1")
    wing_runtime.clear()
    thesis = ROOT / "wings" / "thesis.yaml"
    cfg = load_wing_config(thesis)
    sec_dir = tmp / "section_props"
    sec_dir.mkdir(parents=True, exist_ok=True)
    sec = run_section_properties(cfg, {}, sec_dir)
    wing_runtime.activate_from_config(cfg, sec.strips)
    subprocess.check_call(
        [PYTHON, str(ROOT / "02-analytical" / "run.py")],
        cwd=ROOT,
        env=env,
    )
    return json.loads((tmp / "results" / "summary.json").read_text())


def main() -> None:
    import platform

    committed = _load_json_from_git("02-analytical/results/summary.json")
    with tempfile.TemporaryDirectory(prefix="afs-wing-mys-drift-") as tmpdir:
        regen = _regen_summary(Path(tmpdir))

    c_map = {p: v for p, v in _collect_mystran_hz(committed)}
    r_map = {p: v for p, v in _collect_mystran_hz(regen)}
    if not c_map:
        print("measure-mystran-verify-drift: no mystran_hz in committed summary.json", file=sys.stderr)
        raise SystemExit(1)

    max_abs = 0.0
    max_rel = 0.0
    worst: tuple[str, float, float] | None = None
    for path, c_hz in sorted(c_map.items()):
        r_hz = r_map.get(path)
        if r_hz is None:
            print(f"  missing regen leaf: {path}", file=sys.stderr)
            continue
        abs_d = abs(c_hz - r_hz)
        denom = max(abs(c_hz), abs(r_hz), 1e-30)
        rel_d = abs_d / denom
        if abs_d > max_abs:
            max_abs = abs_d
            worst = (path, c_hz, r_hz)
        max_rel = max(max_rel, rel_d)

    machine = f"{platform.system()}/{platform.machine()}"
    print(f"measure-mystran-verify-drift machine={machine}")
    print(f"  mystran_hz leaves compared: {len(c_map)}")
    print(f"  max_abs_hz={max_abs:.6f} max_rel={max_rel:.6e}")
    if worst:
        p, c, r = worst
        print(f"  worst_abs path={p} committed={c:.6f} regen={r:.6f}")
    suggested = max(1e-4, max_abs + 1e-6)
    print(f"  suggested_MYSTRAN_HZ_ATOL={suggested:.4f}")


if __name__ == "__main__":
    main()