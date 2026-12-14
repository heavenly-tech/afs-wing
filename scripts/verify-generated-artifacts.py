#!/usr/bin/env python3
"""Fail if committed generated artifacts differ from a fresh pipeline run.

Policies (see docs/REPRODUCIBILITY.md):
- CSV / JSON numeric fields from solvers: relative tolerance COMPUTED_RTOL.
- MYSTRAN frequency fields: MYSTRAN_RTOL.
- Thesis-reference columns (thesis_* keys, thesis_reference blocks): exact match.
- Figure PNGs: not byte-compared; committed results/figure_data/*.json must match.
- README frequency table: exact match to sync-readme-results headline from comparison.md.
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable

# Relative tolerance for computed model outputs (RR, beam FE, derived checks).
COMPUTED_RTOL = 1e-9
# MYSTRAN SOL 103 frequencies may differ slightly across platforms/builds.
MYSTRAN_RTOL = 1e-5

README_START = "<!-- results:frequency-table:start -->"
README_END = "<!-- results:frequency-table:end -->"


def _is_thesis_key(path: str) -> bool:
    low = path.lower()
    return (
        "thesis_reference" in low
        or "thesis_analytical" in low
        or "thesis_fe" in low
        or "printed_p24" in low
        or "printed_matrix_targets" in low
        or "modal_table5" in low
        or ".thesis_" in low
    )


def _compare_float(a: float, b: float, *, key_path: str) -> None:
    rtol = MYSTRAN_RTOL if "mystran" in key_path.lower() else COMPUTED_RTOL
    if _is_thesis_key(key_path):
        if a != b:
            raise AssertionError(f"thesis reference mismatch at {key_path}: {a} vs {b}")
        return
    if a == b:
        return
    denom = max(abs(a), abs(b), 1e-30)
    if abs(a - b) / denom > rtol:
        raise AssertionError(f"numeric mismatch at {key_path}: {a} vs {b} (rtol={rtol})")


def _compare_json(a: Any, b: Any, path: str = "$") -> None:
    if type(a) is not type(b):
        raise AssertionError(f"type mismatch at {path}: {type(a).__name__} vs {type(b).__name__}")
    if isinstance(a, dict):
        if set(a) != set(b):
            raise AssertionError(f"dict keys mismatch at {path}: {sorted(a)} vs {sorted(b)}")
        for k in a:
            _compare_json(a[k], b[k], f"{path}.{k}")
        return
    if isinstance(a, list):
        if len(a) != len(b):
            raise AssertionError(f"list length mismatch at {path}: {len(a)} vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _compare_json(x, y, f"{path}[{i}]")
        return
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        _compare_float(float(a), float(b), key_path=path)
        return
    if a != b:
        raise AssertionError(f"value mismatch at {path}: {a!r} vs {b!r}")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _compare_text(path: Path, committed: Path) -> None:
    if path.read_text(encoding="utf-8") != committed.read_text(encoding="utf-8"):
        raise AssertionError(f"text mismatch: {committed}")


def _compare_csv(committed: Path, regen: Path) -> None:
    with committed.open(encoding="utf-8") as fc, regen.open(encoding="utf-8") as fr:
        rc = list(csv.DictReader(fc))
        rr = list(csv.DictReader(fr))
    if [r.keys() for r in rc] != [r.keys() for r in rr]:
        raise AssertionError("comparison.csv column mismatch")
    if len(rc) != len(rr):
        raise AssertionError(f"comparison.csv row count {len(rc)} vs {len(rr)}")
    for i, (c_row, n_row) in enumerate(zip(rc, rr)):
        for key in c_row:
            cv, nv = c_row[key], n_row[key]
            path = f"comparison.csv[{i}].{key}"
            if cv == nv:
                continue
            try:
                _compare_float(float(cv), float(nv), key_path=path)
            except ValueError:
                if cv != nv:
                    raise AssertionError(f"string mismatch at {path}: {cv!r} vs {nv!r}") from None


def _readme_table_block() -> str:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if README_START not in readme or README_END not in readme:
        raise SystemExit("README missing frequency table markers")
    _, rest = readme.split(README_START, 1)
    block, _ = rest.split(README_END, 1)
    return block.strip()


def _regen_readme_table(comparison_md: Path) -> str:
    import importlib.util

    mod_path = ROOT / "scripts" / "sync-readme-results.py"
    spec = importlib.util.spec_from_file_location("sync_readme_results", mod_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {mod_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    md = comparison_md.read_text(encoding="utf-8")
    return mod.headline_table(md)


def _run_regeneration(tmp: Path) -> None:
    env = os.environ.copy()
    env["AFS_WING_VERIFY_ROOT"] = str(tmp)
    subprocess.run([PYTHON, "02-analytical/run.py"], cwd=ROOT, env=env, check=True)
    subprocess.run([PYTHON, "01-structure/run.py"], cwd=ROOT, env=env, check=True)
    for rel in ("03-aero", "04-flutter", "05-control", "06-actuator"):
        subprocess.run([PYTHON, f"{rel}/targets.py"], cwd=ROOT, env=env, check=True)


def main() -> None:
    committed_analytical = ROOT / "02-analytical" / "results"
    with tempfile.TemporaryDirectory(prefix="afs-wing-verify-") as tmpdir:
        tmp = Path(tmpdir)
        _run_regeneration(tmp)
        regen_analytical = tmp / "02-analytical" / "results"

        for name in (
            "comparison.csv",
            "comparison.md",
            "summary.json",
            "convergence.json",
            "validation.json",
            "thesis_nastran_reference.json",
        ):
            if name.endswith(".csv"):
                _compare_csv(committed_analytical / name, regen_analytical / name)
            elif name.endswith(".md"):
                _compare_text(regen_analytical / name, committed_analytical / name)
            else:
                _compare_json(_load_json(committed_analytical / name), _load_json(regen_analytical / name))

        fig_dir = committed_analytical / "figure_data"
        regen_fig = regen_analytical / "figure_data"
        if not fig_dir.is_dir():
            raise AssertionError(f"missing committed figure_data directory: {fig_dir}")
        for path in sorted(fig_dir.glob("*.json")):
            _compare_json(_load_json(path), _load_json(regen_fig / path.name), path=f"figure_data/{path.name}")

        expected_readme = _regen_readme_table(committed_analytical / "comparison.md")
        if _readme_table_block() != expected_readme.strip():
            raise AssertionError("README frequency table block does not match regenerated headline_table()")

        for stage in ("03-aero", "04-flutter", "05-control", "06-actuator"):
            committed = ROOT / stage / "results" / "targets.json"
            regen = tmp / stage / "results" / "targets.json"
            if not regen.is_file():
                raise AssertionError(f"missing regenerated {regen}")
            _compare_json(_load_json(committed), _load_json(regen))

        _compare_json(
            _load_json(ROOT / "01-structure" / "results" / "structure_summary.json"),
            _load_json(tmp / "01-structure" / "results" / "structure_summary.json"),
        )

    print(
        f"verify-generated-artifacts: OK "
        f"(COMPUTED_RTOL={COMPUTED_RTOL}, MYSTRAN_RTOL={MYSTRAN_RTOL}, figures via figure_data/*.json)"
    )


if __name__ == "__main__":
    main()