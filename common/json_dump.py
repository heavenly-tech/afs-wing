"""JSON serialization for committed pipeline artifacts (full float64 precision)."""

from __future__ import annotations

import json
from typing import Any


def dumps_artifact(obj: Any, *, indent: int = 2) -> str:
    """Serialize results JSON; uses Python's float repr (no manual Hz rounding)."""
    return json.dumps(obj, indent=indent, allow_nan=False) + "\n"