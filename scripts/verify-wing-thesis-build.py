#!/usr/bin/env python3
"""Compare wings/thesis staged modal build to committed 02-analytical results (Hz tolerances)."""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_SUMMARY = ROOT / "build" / "thesis" / "structure_modal" / "results" / "summary.json"
COMMITTED_SUMMARY = ROOT / "02-analytical" / "results" / "summary.json"

COMPUTED_RTOL = 1e-5
COMPUTED_ATOL = 1e-9
MYSTRAN_RTOL = 1e-5
MYSTRAN_HZ_ATOL = 1e-6


def _load_committed_summary() -> dict:
    if COMMITTED_SUMMARY.is_file():
        return json.loads(COMMITTED_SUMMARY.read_text(encoding="utf-8"))
    proc = subprocess.run(
        ["git", "show", "HEAD:02-analytical/results/summary.json"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(proc.stdout)


def _close(a: float, b: float, *, rtol: float, atol: float) -> bool:
    return math.isclose(a, b, rel_tol=rtol, abs_tol=atol)


def _compare_hz(path: str, a: float, b: float, *, mystran: bool = False) -> str | None:
    rtol, atol = (MYSTRAN_RTOL, MYSTRAN_HZ_ATOL) if mystran else (COMPUTED_RTOL, COMPUTED_ATOL)
    if _close(a, b, rtol=rtol, atol=atol):
        return None
    return f"{path}: {a} vs {b} (rtol={rtol}, atol={atol})"


def main() -> None:
    if not BUILD_SUMMARY.is_file():
        raise SystemExit(f"missing {BUILD_SUMMARY} — run make all WING=thesis first")

    committed = _load_committed_summary()
    built = json.loads(BUILD_SUMMARY.read_text(encoding="utf-8"))

    errors: list[str] = []
    c_rows = {r["mode_description"]: r for r in committed.get("comparison_table", [])}
    b_rows = {r["mode_description"]: r for r in built.get("comparison_table", [])}
    for label, c in c_rows.items():
        b = b_rows.get(label)
        if b is None:
            errors.append(f"comparison_table missing mode {label!r} in thesis build")
            continue
        for key in ("rr_rebuilt_hz", "beam_fe_hz"):
            err = _compare_hz(f"comparison.{label}.{key}", float(c[key]), float(b[key]))
            if err:
                errors.append(err)
        if c.get("mystran_hz") is not None and b.get("mystran_hz") is not None:
            err = _compare_hz(
                f"comparison.{label}.mystran_hz",
                float(c["mystran_hz"]),
                float(b["mystran_hz"]),
                mystran=True,
            )
            if err:
                errors.append(err)

    c_conv = committed.get("convergence", {}).get("chosen_vs_finest_pct", {})
    b_conv = built.get("convergence", {}).get("chosen_vs_finest_pct", {})
    for label, c_pct in c_conv.items():
        if label not in b_conv:
            errors.append(f"convergence.chosen_vs_finest_pct missing {label!r}")
            continue
        err = _compare_hz(f"convergence.{label}_pct", float(c_pct), float(b_conv[label]))
        if err:
            errors.append(err)

    if errors:
        print("verify-wing-thesis-build: mismatches\n" + "\n".join(errors), file=sys.stderr)
        raise SystemExit(1)
    print("verify-wing-thesis-build: OK")


if __name__ == "__main__":
    main()