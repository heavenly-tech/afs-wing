#!/usr/bin/env python3
"""Compare wings/thesis build modal results to committed 02-analytical/results (git HEAD)."""

from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _head_csv() -> list[dict[str, str]]:
    text = subprocess.check_output(
        ["git", "show", "HEAD:02-analytical/results/comparison.csv"],
        cwd=ROOT,
        text=True,
    )
    return list(csv.DictReader(text.splitlines()))


def _build_csv() -> list[dict[str, str]]:
    path = ROOT / "build" / "thesis" / "structure_modal" / "results" / "comparison.csv"
    if not path.is_file():
        raise SystemExit(f"missing {path} — run make all WING=thesis first")
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    head_rows = _head_csv()
    build_rows = _build_csv()
    if len(head_rows) != len(build_rows):
        raise SystemExit(f"row count mismatch {len(head_rows)} vs {len(build_rows)}")
    tol_hz = 1e-3
    for col in ("rr_baseline_hz", "beam_fe_converged_hz", "mystran_hz"):
        for i, (a, b) in enumerate(zip(head_rows, build_rows)):
            av, bv = float(a[col]), float(b[col])
            if abs(av - bv) > tol_hz:
                raise SystemExit(f"mismatch {col}[{i}]: committed={av} build={bv}")
    print("verify-wing-thesis-build: OK")


if __name__ == "__main__":
    main()