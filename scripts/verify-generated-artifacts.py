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
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable

# Relative tolerance for computed model outputs (RR, beam FE, derived checks).
# Absolute floor avoids flapping on tiny percentages (e.g. MYSTRAN vs beam FE).
COMPUTED_RTOL = 1e-6
COMPUTED_ATOL = 1e-9
# MYSTRAN SOL 103: cross-platform solver noise (arm64 vs amd64).
MYSTRAN_RTOL = 1e-5
# Absolute floor on MYSTRAN-vs-FE % deltas near zero (percentage points).
MYSTRAN_PCT_ATOL = 1e-4
# Absolute floor on MYSTRAN SOL 103 frequencies (Hz).
MYSTRAN_HZ_ATOL = 1e-6
# Normalized mode-shape components can be near zero on the mesh.
COMPUTED_SHAPE_ATOL = 1e-4

README_START = "<!-- results:frequency-table:start -->"
README_END = "<!-- results:frequency-table:end -->"


def _leaf_field(key_path: str) -> str:
    """Terminal CSV column name or JSON object key in a dotted/json path."""
    leaf = key_path.rsplit(".", 1)[-1] if "." in key_path else key_path
    if "[" in leaf:
        leaf = leaf.split("[", 1)[0]
    return leaf


def _is_computed_numeric_key(key_path: str) -> bool:
    """Pipeline-derived numbers (solver Hz, % diffs, diagnostics) — use tolerances."""
    leaf = _leaf_field(key_path).lower()
    if leaf.startswith(("pct_diff_", "diff_")):
        return True
    if leaf.endswith("_pct"):
        return True
    if leaf in {
        "rr_baseline_hz",
        "beam_fe_converged_hz",
        "mystran_hz",
        "rr_printed_diagnostic_hz",
        "rr_rebuilt_hz",
    }:
        return True
    if leaf.endswith("_hz") and leaf.startswith(("rr_", "beam_fe", "mystran")):
        return True
    low = key_path.lower()
    if ".modes[" in low and leaf == "frequency_hz":
        return True
    return False


def _is_thesis_constant_key(key_path: str) -> bool:
    """Literals copied from common/thesis_data.py — exact match after regeneration."""
    if _is_computed_numeric_key(key_path):
        return False
    leaf = _leaf_field(key_path).lower()
    low = key_path.lower()
    if leaf == "thesis_analytical_hz":
        return True
    if leaf == "thesis_analytical_comment":
        return True
    if leaf in {"thesis_label", "thesis_comment", "thesis_table_order"}:
        return True
    if "printed_p24" in leaf:
        return True
    if "thesis_reference" in low or "thesis_nastran" in low or "thesis_fe_model" in low:
        if leaf in ("frequency_hz", "hz"):
            return True
        if "flutter" in low and leaf.endswith(("_ms", "_hz", "_s")):
            return True
    return False


def _numeric_tolerances(key_path: str, *, hz_series_name: str | None = None) -> tuple[float, float, str]:
    """Return (rtol, atol, class label) for a numeric artifact field."""
    if _is_thesis_constant_key(key_path):
        return (0.0, 0.0, "thesis_exact")
    low = key_path.lower()
    leaf = _leaf_field(key_path).lower()
    if hz_series_name and "mystran" in hz_series_name.lower():
        return (MYSTRAN_RTOL, MYSTRAN_HZ_ATOL, "mystran_hz_series")
    if "mystran" in low:
        if leaf.endswith("_pct") or "vs_fe" in leaf or leaf.startswith("diff_mystran"):
            return (MYSTRAN_RTOL, MYSTRAN_PCT_ATOL, "mystran_pct")
        if leaf.endswith("_hz") or leaf == "mystran_hz":
            return (MYSTRAN_RTOL, MYSTRAN_HZ_ATOL, "mystran_hz")
        return (MYSTRAN_RTOL, MYSTRAN_PCT_ATOL, "mystran_other")
    if "w_normalized" in low or "theta_normalized" in low:
        return (COMPUTED_RTOL, COMPUTED_SHAPE_ATOL, "computed_shape")
    return (COMPUTED_RTOL, COMPUTED_ATOL, "computed")


def tolerance_label_for_audit(key_path: str, value: float, *, hz_series_name: str | None = None) -> str:
    _rtol, _atol, label = _numeric_tolerances(key_path, hz_series_name=hz_series_name)
    if label == "thesis_exact":
        return "thesis_exact"
    return f"{label}(rtol={_rtol:g}, atol={_atol:g})"


def _compare_float(
    a: float,
    b: float,
    *,
    key_path: str,
    hz_series_name: str | None = None,
) -> None:
    if _is_thesis_constant_key(key_path):
        if a != b:
            raise AssertionError(f"thesis constant mismatch at {key_path}: {a} vs {b}")
        return
    rtol, atol, _ = _numeric_tolerances(key_path, hz_series_name=hz_series_name)
    if a == b:
        return
    if abs(a - b) <= atol:
        return
    denom = max(abs(a), abs(b), 1e-30)
    if abs(a - b) / denom > rtol:
        raise AssertionError(
            f"numeric mismatch at {key_path}: {a} vs {b} (rtol={rtol}, atol={atol})"
        )


def _compare_json(
    a: Any,
    b: Any,
    path: str = "$",
    *,
    hz_series_name: str | None = None,
) -> None:
    if type(a) is not type(b):
        raise AssertionError(f"type mismatch at {path}: {type(a).__name__} vs {type(b).__name__}")
    if isinstance(a, dict):
        if set(a) != set(b):
            raise AssertionError(f"dict keys mismatch at {path}: {sorted(a)} vs {sorted(b)}")
        series = a.get("name") if isinstance(a.get("name"), str) else hz_series_name
        for k in a:
            child_series = series if k == "values_hz" else hz_series_name
            _compare_json(a[k], b[k], f"{path}.{k}", hz_series_name=child_series)
        return
    if isinstance(a, list):
        if len(a) != len(b):
            raise AssertionError(f"list length mismatch at {path}: {len(a)} vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _compare_json(x, y, f"{path}[{i}]", hz_series_name=hz_series_name)
        return
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        _compare_float(float(a), float(b), key_path=path, hz_series_name=hz_series_name)
        return
    if a != b:
        raise AssertionError(f"value mismatch at {path}: {a!r} vs {b!r}")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _compare_text(path: Path, committed: Path) -> None:
    if path.read_text(encoding="utf-8") != committed.read_text(encoding="utf-8"):
        raise AssertionError(f"text mismatch: {committed}")


def _md_row_cells(line: str) -> list[str]:
    line = line.strip()
    if not line.startswith("|"):
        return []
    return [cell.strip() for cell in line.strip("|").split("|")]


def _md_cell_floats(cell: str) -> list[float]:
    return [float(m) for m in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", cell)]


def _compare_comparison_md(committed: Path, regen: Path) -> None:
    """Rounded markdown table may differ across arch; compare numerics with solver tolerances."""
    c_lines = committed.read_text(encoding="utf-8").splitlines()
    r_lines = regen.read_text(encoding="utf-8").splitlines()
    if len(c_lines) != len(r_lines):
        raise AssertionError(
            f"comparison.md line count {len(c_lines)} vs {len(r_lines)} (committed vs regen)"
        )
    header_cells = _md_row_cells(c_lines[0]) if c_lines else []
    data_row_idx = 0
    for i, (c_line, r_line) in enumerate(zip(c_lines, r_lines)):
        if c_line == r_line:
            continue
        c_cells = _md_row_cells(c_line)
        r_cells = _md_row_cells(r_line)
        if not c_cells or not r_cells:
            if c_line != r_line:
                raise AssertionError(f"comparison.md prose mismatch line {i + 1}")
            continue
        if c_cells[0].startswith("---"):
            if c_line != r_line:
                raise AssertionError("comparison.md header separator mismatch")
            continue
        if len(c_cells) != len(r_cells):
            raise AssertionError(f"comparison.md column count mismatch line {i + 1}")
        if c_cells[0] != r_cells[0]:
            raise AssertionError(f"comparison.md mode label mismatch line {i + 1}: {c_cells[0]!r}")
        for col, (c_cell, r_cell) in enumerate(c_cells[1:], start=1):
            header = header_cells[col].lower() if col < len(header_cells) else ""
            if "mystran" in header:
                field = "mystran_hz"
            elif "beam fe" in header:
                field = "beam_fe_converged_hz"
            elif "rr baseline" in header:
                field = "rr_baseline_hz"
            elif "printed" in header:
                field = "rr_printed_diagnostic_hz"
            elif "thesis" in header:
                field = "thesis_analytical_hz"
            elif "%" in header and "printed" in header:
                field = "pct_diff_rr_printed_vs_thesis_analytical"
            elif "%" in header:
                field = "pct_diff_rr_baseline_vs_thesis_analytical"
            else:
                field = f"col{col}"
            key = f"comparison.md[{data_row_idx}].{field}"
            c_nums = _md_cell_floats(c_cell)
            r_nums = _md_cell_floats(r_cell)
            if len(c_nums) == len(r_nums) and c_nums:
                for j, (a, b) in enumerate(zip(c_nums, r_nums)):
                    _compare_float(a, b, key_path=f"{key}[{j}]")
                continue
            if c_cell != r_cell:
                raise AssertionError(f"comparison.md text mismatch at {key}: {c_cell!r} vs {r_cell!r}")
        data_row_idx += 1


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


def _readme_table_block_from_text(readme: str) -> str:
    if README_START not in readme or README_END not in readme:
        raise SystemExit("README missing frequency table markers")
    _, rest = readme.split(README_START, 1)
    block, _ = rest.split(README_END, 1)
    return block.strip()


def _git_show_text(relpath: str) -> str:
    return subprocess.check_output(
        ["git", "show", f"HEAD:{relpath}"],
        cwd=ROOT,
        text=True,
        stderr=subprocess.PIPE,
    )


def _git_materialize(relpath: str, dest: Path) -> Path:
    data = subprocess.check_output(
        ["git", "show", f"HEAD:{relpath}"],
        cwd=ROOT,
        stderr=subprocess.PIPE,
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest


def _git_tree_paths(prefix: str) -> list[str]:
    out = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", "HEAD", "--", prefix],
        cwd=ROOT,
        text=True,
        stderr=subprocess.PIPE,
    )
    return [line.strip() for line in out.splitlines() if line.strip()]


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


def _walk_numeric_leaves(obj: Any, path: str = "$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk_numeric_leaves(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk_numeric_leaves(v, f"{path}[{i}]")
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        yield path, float(obj)


def audit_near_zero_tolerances() -> list[str]:
    """List committed JSON leaves with |value| < 1e-3 and their verify tolerance class."""
    lines: list[str] = []
    seen: set[tuple[str, str]] = set()
    files: list[Path] = []
    for pat in (
        "02-analytical/results/**/*.json",
        "01-structure/results/**/*.json",
        "03-aero/results/*.json",
        "04-flutter/results/*.json",
        "05-control/results/*.json",
        "06-actuator/results/*.json",
    ):
        files.extend(ROOT.glob(pat))
    for path in sorted({p.resolve() for p in files if p.is_file()}):
        rel = path.relative_to(ROOT).as_posix()
        data = json.loads(path.read_text(encoding="utf-8"))
        for json_path, val in _walk_numeric_leaves(data):
            if val == 0.0 or abs(val) >= 1e-3:
                continue
            key = (rel, json_path)
            if key in seen:
                continue
            seen.add(key)
            label = tolerance_label_for_audit(json_path, val)
            lines.append(f"| {val:.4e} | `{rel}` | `{json_path}` | {label} |")
    return lines


def main() -> None:
    """Regenerate into a temp tree and compare to the last committed (git HEAD) artifacts.

    Using git HEAD (not the working tree) keeps `make all` honest: `make results` may refresh
    results/ on disk before this script runs, but drift is still detected if those writes were
    not committed.
    """
    with tempfile.TemporaryDirectory(prefix="afs-wing-verify-") as tmpdir:
        tmp = Path(tmpdir)
        committed_root = tmp / "committed"
        _run_regeneration(tmp)
        regen_analytical = tmp / "02-analytical" / "results"

        analytical_names = (
            "comparison.csv",
            "comparison.md",
            "summary.json",
            "convergence.json",
            "validation.json",
            "thesis_nastran_reference.json",
        )
        for name in analytical_names:
            rel = f"02-analytical/results/{name}"
            committed_path = _git_materialize(rel, committed_root / rel)
            regen_path = regen_analytical / name
            if name.endswith(".csv"):
                _compare_csv(committed_path, regen_path)
            elif name.endswith(".md"):
                if name == "comparison.md":
                    _compare_comparison_md(committed_path, regen_path)
                else:
                    _compare_text(regen_path, committed_path)
            else:
                _compare_json(_load_json(committed_path), _load_json(regen_path))

        fig_rels = _git_tree_paths("02-analytical/results/figure_data")
        if not fig_rels:
            raise AssertionError("no figure_data/*.json tracked at HEAD")
        regen_fig = regen_analytical / "figure_data"
        for rel in sorted(fig_rels):
            if not rel.endswith(".json"):
                continue
            committed_path = _git_materialize(rel, committed_root / rel)
            _compare_json(
                _load_json(committed_path),
                _load_json(regen_fig / Path(rel).name),
                path=f"figure_data/{Path(rel).name}",
            )

        committed_cmp_md = committed_root / "02-analytical/results/comparison.md"
        expected_readme = _regen_readme_table(committed_cmp_md).strip()
        readme_at_head = _git_show_text("README.md")
        if _readme_table_block_from_text(readme_at_head) != expected_readme:
            raise AssertionError("README frequency table block at HEAD does not match headline_table()")

        for stage in ("03-aero", "04-flutter", "05-control", "06-actuator"):
            rel = f"{stage}/results/targets.json"
            committed_path = _git_materialize(rel, committed_root / rel)
            regen = tmp / stage / "results" / "targets.json"
            if not regen.is_file():
                raise AssertionError(f"missing regenerated {regen}")
            _compare_json(_load_json(committed_path), _load_json(regen))

        struct_rel = "01-structure/results/structure_summary.json"
        _compare_json(
            _load_json(_git_materialize(struct_rel, committed_root / struct_rel)),
            _load_json(tmp / struct_rel),
        )

    print(
        f"verify-generated-artifacts: OK "
        f"(COMPUTED_RTOL={COMPUTED_RTOL}, COMPUTED_ATOL={COMPUTED_ATOL}, "
        f"MYSTRAN_RTOL={MYSTRAN_RTOL}, MYSTRAN_PCT_ATOL={MYSTRAN_PCT_ATOL}, "
        f"MYSTRAN_HZ_ATOL={MYSTRAN_HZ_ATOL}, baseline=git HEAD, figures via figure_data/*.json)"
    )


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--audit-tolerances":
        rows = audit_near_zero_tolerances()
        print(f"Numeric leaves with |value| < 1e-3 in committed results/ ({len(rows)} unique paths):\n")
        print("| value | file | json path | tolerance |")
        print("| --- | --- | --- | --- |")
        for row in rows:
            print(row)
        sys.exit(0)
    main()