"""Physical eigenvalue filter must raise on indefinite pencils."""

from __future__ import annotations

import numpy as np
import pytest

from structure.beam_fe import _filter_physical_eigenvalues


def test_no_physical_eigenvalues_raises() -> None:
    k = np.diag([1.0, 4.0, 9.0])
    m = np.eye(3)
    evals = np.array([-100.0, -50.0])
    with pytest.raises(ValueError, match="No physical eigenvalues"):
        _filter_physical_eigenvalues(evals, K=k, M=m)


def test_noise_negative_clipped() -> None:
    k = np.diag([10.0, 20.0])
    m = np.eye(2)
    evals = np.array([-1e-14, 25.0])
    physical = _filter_physical_eigenvalues(evals, K=k, M=m)
    assert physical[0] == 0.0
    assert physical[1] == pytest.approx(25.0)