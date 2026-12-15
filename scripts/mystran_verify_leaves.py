"""Collect MYSTRAN Hz leaves compared by verify-generated-artifacts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MYSTRAN_ARTIFACT_PATHS = (
    "02-analytical/results/summary.json",
    "02-analytical/results/comparison.csv",
    "02-analytical/results/figure_data/method_comparison.json",
)


def _mystran_series_values_hz(series_name: str | None) -> bool:
    return bool(series_name and "mystran" in series_name.lower())


def collect_mystran_hz_leaves(
    obj: Any,
    path: str = "$",
    *,
    hz_series_name: str | None = None,
) -> list[tuple[str, float]]:
    found: list[tuple[str, float]] = []
    if isinstance(obj, dict):
        series = obj.get("name") if isinstance(obj.get("name"), str) else hz_series_name
        for k, v in obj.items():
            p = f"{path}.{k}"
            if k == "mystran_hz" and isinstance(v, (int, float)):
                found.append((p, float(v)))
            elif k == "values_hz" and _mystran_series_values_hz(series) and isinstance(v, list):
                for i, x in enumerate(v):
                    if isinstance(x, (int, float)):
                        found.append((f"{p}[{i}]", float(x)))
            else:
                child_series = series if k == "values_hz" else hz_series_name
                found.extend(collect_mystran_hz_leaves(v, p, hz_series_name=child_series))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            found.extend(collect_mystran_hz_leaves(v, f"{path}[{i}]", hz_series_name=hz_series_name))
    return found


def load_leaves_from_json_text(text: str) -> dict[str, float]:
    data = json.loads(text)
    return {p: v for p, v in collect_mystran_hz_leaves(data)}


def load_leaves_from_json_path(path: Path) -> dict[str, float]:
    return load_leaves_from_json_text(path.read_text(encoding="utf-8"))