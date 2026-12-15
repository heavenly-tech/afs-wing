#!/usr/bin/env python3
"""Compare wings/thesis staged modal build to committed 02-analytical results (Hz tolerances)."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_SUMMARY = ROOT / "build" / "thesis" / "structure_modal" / "results" / "summary.json"
COMMITTED_SUMMARY = ROOT / "02-analytical" / "results" / "summary.json"

COMPUTED_RTOL = 1e-5
COMPUTED_ATOL = 1e-9
MYSTRAN_RTOL = float(os.environ.get("AFS_WING_VERIFY_MYSTRAN_RTOL", "1e-6"))
MYSTRAN_HZ_ATOL = float(os.environ.get("AFS_WING_VERIFY_MYSTRAN_HZ_ATOL", "3e-4"))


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
        # MYSTRAN cross-check is covered by legacy verify-generated-artifacts on the same CI arch.

    if errors:
        print("verify-wing-thesis-build: mismatches\n" + "\n".join(errors), file=sys.stderr)
        raise SystemExit(1)
    print("verify-wing-thesis-build: OK")


if __name__ == "__main__":
    main()