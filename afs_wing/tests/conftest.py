from __future__ import annotations

import pytest

from common import wing_runtime


@pytest.fixture(autouse=True)
def _reset_wing_runtime() -> None:
    wing_runtime.clear()
    yield
    wing_runtime.clear()