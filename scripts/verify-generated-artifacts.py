#!/usr/bin/env python3
"""Fail if committed generated artifacts differ from a fresh pipeline run.

Policies (see docs/REPRODUCIBILITY.md):
- Physical quantities (Hz, masses, stiffness): COMPUTED_RTOL/ATOL or MYSTRAN_RTOL/HZ_ATOL.
- Derived metrics (% / rel_error / diff / vs): rtol from input class + atol_pp from error propagation.
- Thesis literals: exact.
"""

from __future__ import annotations

import csv
import io
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable

COMPUTED_RTOL = 1e-5
COMPUTED_ATOL = 1e-9
MYSTRAN_RTOL = float(os.environ.get("AFS_WING_VERIFY_MYSTRAN_RTOL", "1e-6"))
# MYSTRAN atol_pp = 100 * 2 * 1e-6 * 5 = 1e-3 pp (docs/REPRODUCIBILITY.md)
# Default 3e-4 Hz: arm64↔x86 MYSTRAN spread is 1.765587e-04 Hz (~13% margin at 2e-4); 3e-4 still
# catches a 0.001 Hz shift. Measurement HEAD: docs/REPRODUCIBILITY.md (Woodpecker p116/p117).
MYSTRAN_HZ_ATOL = float(os.environ.get("AFS_WING_VERIFY_MYSTRAN_HZ_ATOL", "3e-4"))
# Normalized mode-shape ordinates (|w| < 1); separate from % metrics.
COMPUTED_SHAPE_ATOL = 1e-5
# atol_pp = 100 * 2 * rtol_base * METRIC_SAFETY (percentage points).
METRIC_SAFETY = 5

README_START = "<!-- results:frequency-table:start -->"
README_END = "<!-- results:frequency-table:end -->"


def _metric_atol_pp(rtol_base: float) -> float:
    return 100.0 * 2.0 * rtol_base * METRIC_SAFETY


COMPUTED_METRIC_ATOL_PP = _metric_atol_pp(COMPUTED_RTOL)
MYSTRAN_METRIC_ATOL_PP = _metric_atol_pp(MYSTRAN_RTOL)


@dataclass
class VerifyReport:
    """Collect every mismatch; print all before a single non-zero exit."""

    numeric_mismatches: list[dict[str, Any]] = field(default_factory=list)
    other_mismatches: list[str] = field(default_factory=list)

    def record_numeric(
        self,
        *,
        path: str,
        committed: float,
        regenerated: float,
        rtol: float,
        atol: float,
        tol_class: str,
    ) -> None:
        abs_diff = abs(committed - regenerated)
        denom = max(abs(committed), abs(regenerated), 1e-30)
        rel_diff = abs_diff / denom
        self.numeric_mismatches.append(
            {
                "path": path,
                "committed": committed,
                "regenerated": regenerated,
                "rtol": rtol,
                "atol": atol,
                "tol_class": tol_class,
                "abs_diff": abs_diff,
                "rel_diff": rel_diff,
            }
        )

    def record_other(self, message: str) -> None:
        self.other_mismatches.append(message)

    def finish(self) -> None:
        if not self.numeric_mismatches and not self.other_mismatches:
            return
        print("verify-generated-artifacts: mismatches detected\n", file=sys.stderr)
        for row in self.numeric_mismatches:
            print(
                f"  [numeric] {row['path']}\n"
                f"    committed={row['committed']!r} regenerated={row['regenerated']!r}\n"
                f"    class={row['tol_class']} rtol={row['rtol']} atol={row['atol']}\n"
                f"    abs_diff={row['abs_diff']:.6e} rel_diff={row['rel_diff']:.6e}",
                file=sys.stderr,
            )
        for msg in self.other_mismatches:
            print(f"  [other] {msg}", file=sys.stderr)
        total = len(self.numeric_mismatches) + len(self.other_mismatches)
        print(f"\nverify-generated-artifacts: {total} mismatch(es)", file=sys.stderr)
        raise SystemExit(1)


_REPORT = VerifyReport()


def _leaf_field(key_path: str) -> str:
    leaf = key_path.rsplit(".", 1)[-1] if "." in key_path else key_path
    if "[" in leaf:
        leaf = leaf.split("[", 1)[0]
    return leaf


def _is_computed_numeric_key(key_path: str) -> bool:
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


def _uses_mystran_input_class(key_path: str, *, hz_series_name: str | None = None) -> bool:
    low = key_path.lower()
    if hz_series_name and "mystran" in hz_series_name.lower():
        return True
    return "mystran" in low


def _metric_field_segment(seg: str) -> bool:
    """True if a JSON object key names a derived metric field (not a mode label)."""
    seg = seg.split("[", 1)[0].lower()
    if seg.endswith("_pct") or "_pct_" in seg:
        return True
    if "rel_error" in seg or "rel_diff" in seg:
        return True
    if seg.startswith(("pct_diff_", "diff_")):
        return True
    if "_vs_" in seg:
        # Comparison metrics (e.g. chosen_vs_finest_pct), not section keys like uniform_beam_vs_analytical.
        return "pct" in seg or "diff" in seg or "rel" in seg
    return False


def _is_normalized_shape_key(key_path: str) -> bool:
    """Mode-shape ordinates normalized to O(1), including twist_c_half_normalized."""
    low = key_path.lower()
    if "w_normalized" in low or "theta_normalized" in low:
        return True
    for part in low.removeprefix("$").lstrip(".").split("."):
        seg = part.split("[", 1)[0]
        if seg.endswith("_normalized"):
            return True
    return False


def _is_derived_metric_key(key_path: str) -> bool:
    """Percent / relative-error / difference metrics between computed quantities."""
    tail = key_path.removeprefix("$").lstrip(".")
    if not tail:
        return False
    return any(_metric_field_segment(part) for part in tail.split("."))


def _numeric_tolerances(key_path: str, *, hz_series_name: str | None = None) -> tuple[float, float, str]:
    if _is_thesis_constant_key(key_path):
        return (0.0, 0.0, "thesis_exact")
    low = key_path.lower()
    if _uses_mystran_input_class(key_path, hz_series_name=hz_series_name):
        rtol_base = MYSTRAN_RTOL
    else:
        rtol_base = COMPUTED_RTOL
    if _is_derived_metric_key(key_path):
        atol_pp = _metric_atol_pp(rtol_base)
        label = "mystran_metric" if rtol_base == MYSTRAN_RTOL else "computed_metric"
        return (rtol_base, atol_pp, label)
    if hz_series_name and "mystran" in hz_series_name.lower():
        return (MYSTRAN_RTOL, MYSTRAN_HZ_ATOL, "mystran_hz")
    if "mystran" in low and (_leaf_field(key_path).lower().endswith("_hz") or "mystran_hz" in low):
        return (MYSTRAN_RTOL, MYSTRAN_HZ_ATOL, "mystran_hz")
    if _is_normalized_shape_key(key_path):
        return (COMPUTED_RTOL, COMPUTED_SHAPE_ATOL, "computed_shape")
    return (COMPUTED_RTOL, COMPUTED_ATOL, "computed_physical")


def tolerance_label_for_audit(key_path: str, value: float, *, hz_series_name: str | None = None) -> str:
    rtol, atol, label = _numeric_tolerances(key_path, hz_series_name=hz_series_name)
    if label == "thesis_exact":
        return "thesis_exact"
    return f"{label}(rtol={rtol:g}, atol={atol:g})"


def _compare_float(
    a: float,
    b: float,
    *,
    key_path: str,
    hz_series_name: str | None = None,
) -> None:
    if _is_thesis_constant_key(key_path):
        if a != b:
            _REPORT.record_numeric(
                path=key_path,
                committed=a,
                regenerated=b,
                rtol=0.0,
                atol=0.0,
                tol_class="thesis_exact",
            )
        return
    rtol, atol, tol_class = _numeric_tolerances(key_path, hz_series_name=hz_series_name)
    if a == b:
        return
    if abs(a - b) <= atol:
        return
    denom = max(abs(a), abs(b), 1e-30)
    if abs(a - b) / denom > rtol:
        _REPORT.record_numeric(
            path=key_path,
            committed=a,
            regenerated=b,
            rtol=rtol,
            atol=atol,
            tol_class=tol_class,
        )


def _compare_json(
    a: Any,
    b: Any,
    path: str = "$",
    *,
    hz_series_name: str | None = None,
) -> None:
    if type(a) is not type(b):
        _REPORT.record_other(f"type mismatch at {path}: {type(a).__name__} vs {type(b).__name__}")
        return
    if isinstance(a, dict):
        if set(a) != set(b):
            _REPORT.record_other(f"dict keys mismatch at {path}: {sorted(a)} vs {sorted(b)}")
            return
        series = a.get("name") if isinstance(a.get("name"), str) else hz_series_name
        for k in a:
            child_series = series if k == "values_hz" else hz_series_name
            _compare_json(a[k], b[k], f"{path}.{k}", hz_series_name=child_series)
        return
    if isinstance(a, list):
        if len(a) != len(b):
            _REPORT.record_other(f"list length mismatch at {path}: {len(a)} vs {len(b)}")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _compare_json(x, y, f"{path}[{i}]", hz_series_name=hz_series_name)
        return
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        _compare_float(float(a), float(b), key_path=path, hz_series_name=hz_series_name)
        return
    if a != b:
        _REPORT.record_other(f"value mismatch at {path}: {a!r} vs {b!r}")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _compare_text(path: Path, committed: Path) -> None:
    if path.read_text(encoding="utf-8") != committed.read_text(encoding="utf-8"):
        _REPORT.record_other(f"text mismatch: {committed}")


def _md_row_cells(line: str) -> list[str]:
    line = line.strip()
    if not line.startswith("|"):
        return []
    return [cell.strip() for cell in line.strip("|").split("|")]


def _md_cell_floats(cell: str) -> list[float]:
    return [float(m) for m in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", cell)]


def _compare_comparison_md(committed: Path, regen: Path) -> None:
    c_lines = committed.read_text(encoding="utf-8").splitlines()
    r_lines = regen.read_text(encoding="utf-8").splitlines()
    if len(c_lines) != len(r_lines):
        _REPORT.record_other(
            f"comparison.md line count {len(c_lines)} vs {len(r_lines)} (committed vs regen)"
        )
        return
    header_cells = _md_row_cells(c_lines[0]) if c_lines else []
    data_row_idx = 0
    for i, (c_line, r_line) in enumerate(zip(c_lines, r_lines)):
        if c_line == r_line:
            continue
        c_cells = _md_row_cells(c_line)
        r_cells = _md_row_cells(r_line)
        if not c_cells or not r_cells:
            if c_line != r_line:
                _REPORT.record_other(f"comparison.md prose mismatch line {i + 1}")
            continue
        if c_cells[0].startswith("---"):
            if c_line != r_line:
                _REPORT.record_other("comparison.md header separator mismatch")
            continue
        if len(c_cells) != len(r_cells):
            _REPORT.record_other(f"comparison.md column count mismatch line {i + 1}")
            continue
        if c_cells[0] != r_cells[0]:
            _REPORT.record_other(f"comparison.md mode label mismatch line {i + 1}: {c_cells[0]!r}")
            continue
        for col, (c_cell, r_cell) in enumerate(zip(c_cells[1:], r_cells[1:]), start=1):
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
                _REPORT.record_other(f"comparison.md text mismatch at {key}: {c_cell!r} vs {r_cell!r}")
        data_row_idx += 1


def _compare_csv(committed: Path, regen: Path) -> None:
    with committed.open(encoding="utf-8") as fc, regen.open(encoding="utf-8") as fr:
        rc = list(csv.DictReader(fc))
        rr = list(csv.DictReader(fr))
    if [r.keys() for r in rc] != [r.keys() for r in rr]:
        _REPORT.record_other("comparison.csv column mismatch")
        return
    if len(rc) != len(rr):
        _REPORT.record_other(f"comparison.csv row count {len(rc)} vs {len(rr)}")
        return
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
                    _REPORT.record_other(f"string mismatch at {path}: {cv!r} vs {nv!r}")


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


def _perturb_float_leaf(
    value: float,
    key_path: str,
    rng: random.Random,
    rtol_noise: float,
    *,
    hz_series_name: str | None = None,
) -> float:
    if _is_thesis_constant_key(key_path):
        return value
    rtol, _atol, tol_class = _numeric_tolerances(key_path, hz_series_name=hz_series_name)
    if tol_class == "thesis_exact":
        return value
    max_rel = rtol_noise if _is_derived_metric_key(key_path) else min(rtol_noise, rtol * 0.999)
    sign = -1.0 if rng.random() < 0.5 else 1.0
    frac = sign * rng.random() * max_rel
    return float(value * (1.0 + frac))


def _perturb_json_tree(
    obj: Any,
    rng: random.Random,
    rtol_noise: float,
    path: str = "$",
    *,
    hz_series_name: str | None = None,
) -> Any:
    if isinstance(obj, dict):
        series = obj.get("name") if isinstance(obj.get("name"), str) else hz_series_name
        return {
            k: _perturb_json_tree(
                v,
                rng,
                rtol_noise,
                f"{path}.{k}",
                hz_series_name=series if k == "values_hz" else hz_series_name,
            )
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [
            _perturb_json_tree(v, rng, rtol_noise, f"{path}[{i}]", hz_series_name=hz_series_name)
            for i, v in enumerate(obj)
        ]
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, int) and not isinstance(obj, bool):
        return obj
    if isinstance(obj, float):
        return _perturb_float_leaf(float(obj), path, rng, rtol_noise, hz_series_name=hz_series_name)
    return obj


def _perturb_csv_file(path: Path, rng: random.Random, rtol_noise: float) -> None:
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        fieldnames = rows[0].keys() if rows else []
    out_rows: list[dict[str, str]] = []
    for i, row in enumerate(rows):
        new_row = dict(row)
        for key, val in row.items():
            if not val:
                continue
            try:
                num = float(val)
            except ValueError:
                continue
            json_path = f"comparison.csv[{i}].{key}"
            noisy = _perturb_float_leaf(num, json_path, rng, rtol_noise, hz_series_name=None)
            new_row[key] = format(noisy, ".16g")
        out_rows.append(new_row)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(out_rows)


def _perturb_verify_tree(root: Path, rng: random.Random, rtol_noise: float) -> None:
    """Apply relative noise to toleranced floats in regenerated artifacts (not thesis-exact exports)."""
    skip_json = {
        "02-analytical/results/thesis_nastran_reference.json",
    }
    for stage in ("03-aero", "04-flutter", "05-control", "06-actuator"):
        skip_json.add(f"{stage}/results/targets.json")

    for src in root.rglob("*.json"):
        rel = src.relative_to(root).as_posix()
        if "results" not in rel.split("/"):
            continue
        if rel in skip_json:
            continue
        data = json.loads(src.read_text(encoding="utf-8"))
        src.write_text(
            json.dumps(_perturb_json_tree(data, rng, rtol_noise), indent=2) + "\n",
            encoding="utf-8",
        )

    csv_path = root / "02-analytical/results/comparison.csv"
    if csv_path.is_file():
        _perturb_csv_file(csv_path, rng, rtol_noise)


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


def _compare_artifact_trees(
    *,
    committed_root: Path,
    regen_root: Path,
    git_materialize: Callable[[str, Path], Path] | None = None,
) -> None:
    """Compare regenerated tree to committed baseline (git HEAD paths or explicit roots)."""

    def mat(rel: str, dest: Path) -> Path:
        if git_materialize is not None:
            return git_materialize(rel, dest)
        src = committed_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
        return dest

    regen_analytical = regen_root / "02-analytical" / "results"
    committed_staging = committed_root / "committed-staging"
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
        committed_path = mat(rel, committed_staging / rel)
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

    fig_rels = (
        _git_tree_paths("02-analytical/results/figure_data")
        if git_materialize is not None
        else [
            p.relative_to(committed_root / "02-analytical/results").as_posix()
            for p in (committed_root / "02-analytical/results/figure_data").glob("*.json")
        ]
    )
    if not fig_rels:
        _REPORT.record_other("no figure_data/*.json in committed baseline")
        return
    regen_fig = regen_analytical / "figure_data"
    for rel in sorted(fig_rels):
        if not rel.endswith(".json"):
            continue
        full_rel = (
            rel
            if rel.startswith("02-analytical")
            else f"02-analytical/results/figure_data/{Path(rel).name}"
        )
        committed_path = mat(full_rel, committed_staging / full_rel)
        _compare_json(
            _load_json(committed_path),
            _load_json(regen_fig / Path(rel).name),
            path=f"figure_data/{Path(rel).name}",
        )

    committed_cmp_md = committed_staging / "02-analytical/results/comparison.md"
    expected_readme = _regen_readme_table(committed_cmp_md).strip()
    if git_materialize is not None:
        readme_at_head = _git_show_text("README.md")
        if _readme_table_block_from_text(readme_at_head) != expected_readme:
            _REPORT.record_other("README frequency table block at HEAD does not match headline_table()")
    for stage in ("03-aero", "04-flutter", "05-control", "06-actuator"):
        rel = f"{stage}/results/targets.json"
        committed_path = mat(rel, committed_staging / rel)
        regen = regen_root / stage / "results" / "targets.json"
        if not regen.is_file():
            _REPORT.record_other(f"missing regenerated {regen}")
            continue
        _compare_json(_load_json(committed_path), _load_json(regen))

    struct_rel = "01-structure/results/structure_summary.json"
    _compare_json(
        _load_json(mat(struct_rel, committed_staging / struct_rel)),
        _load_json(regen_root / struct_rel),
    )


def run_verify(*, git_baseline: bool = True) -> None:
    global _REPORT
    _REPORT = VerifyReport()
    with tempfile.TemporaryDirectory(prefix="afs-wing-verify-") as tmpdir:
        tmp = Path(tmpdir)
        committed_root = tmp / "committed"
        _run_regeneration(tmp)
        if git_baseline:
            _compare_artifact_trees(
                committed_root=committed_root,
                regen_root=tmp,
                git_materialize=lambda rel, dest: _git_materialize(rel, dest),
            )
        else:
            _compare_artifact_trees(committed_root=committed_root, regen_root=tmp)
    _REPORT.finish()


def run_self_check_noise(rtol_noise: float = 5e-6) -> None:
    """Committed baseline = git HEAD; regenerated tree is fresh output with noise on floats."""
    global _REPORT
    rng = random.Random(42)
    with tempfile.TemporaryDirectory(prefix="afs-wing-noise-") as tmpdir:
        tmp = Path(tmpdir)
        committed_root = tmp / "committed"
        committed_root.mkdir()
        _run_regeneration(tmp)
        _perturb_verify_tree(tmp, rng, rtol_noise)
        _REPORT = VerifyReport()
        _compare_artifact_trees(
            committed_root=committed_root,
            regen_root=tmp,
            git_materialize=lambda rel, dest: _git_materialize(rel, dest),
        )
        _REPORT.finish()
    print(f"self-check noise (rtol_noise={rtol_noise}): PASS")


def run_self_check_real_perturbation() -> None:
    global _REPORT
    import shutil

    with tempfile.TemporaryDirectory(prefix="afs-wing-perturb-") as tmpdir:
        tmp = Path(tmpdir)
        _run_regeneration(tmp)
        committed_root = tmp / "bad-committed"
        shutil.copytree(
            tmp,
            committed_root,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("bad-committed", "clean-regen"),
        )
        bad_csv = committed_root / "02-analytical/results/comparison.csv"
        rows = list(csv.reader(io.StringIO(bad_csv.read_text(encoding="utf-8"))))
        rr_col = rows[0].index("rr_baseline_hz")
        rows[1][rr_col] = repr(float(rows[1][rr_col]) + 0.5)
        buf = io.StringIO()
        csv.writer(buf).writerows(rows)
        bad_csv.write_text(buf.getvalue(), encoding="utf-8")
        regen_root = tmp / "clean-regen"
        _run_regeneration(regen_root)
        _REPORT = VerifyReport()
        _compare_artifact_trees(committed_root=committed_root, regen_root=regen_root, git_materialize=None)
        if not _REPORT.numeric_mismatches and not _REPORT.other_mismatches:
            raise SystemExit("self-check: expected rr_baseline perturbation to fail, but verify passed")
        print("self-check rr_baseline +0.5 Hz perturbation: FAIL (expected)")


def main() -> None:
    run_verify(git_baseline=True)
    print(
        f"verify-generated-artifacts: OK "
        f"(COMPUTED_RTOL={COMPUTED_RTOL}, COMPUTED_METRIC_ATOL_PP={COMPUTED_METRIC_ATOL_PP}, "
        f"MYSTRAN_RTOL={MYSTRAN_RTOL}, MYSTRAN_METRIC_ATOL_PP={MYSTRAN_METRIC_ATOL_PP}, "
        f"MYSTRAN_HZ_ATOL={MYSTRAN_HZ_ATOL}, baseline=git HEAD)"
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
    if len(sys.argv) > 1 and sys.argv[1] == "--self-check":
        run_self_check_noise()
        run_self_check_real_perturbation()
        sys.exit(0)
    main()