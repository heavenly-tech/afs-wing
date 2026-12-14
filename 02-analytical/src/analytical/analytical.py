"""Closed-form analytical natural frequencies for uniform cantilever beams.

Used to validate the 1-D finite-element beam assembler and eigensolver in the
uncoupled uniform limit (S = 0, constant EI, GJ, m, I_theta).
"""

from __future__ import annotations

import math
import numpy as np

# First three roots of cos(beta*L) * cosh(beta*L) = -1
CANTILEVER_BENDING_BETA_L = (
    1.8751040687119611,
    4.6940911329741746,
    7.8547574382376126,
)


def uniform_cantilever_bending_hz(
    length: float,
    ei: float,
    mass_per_length: float,
    n_modes: int = 3,
) -> np.ndarray:
    """Closed-form Euler-Bernoulli uniform cantilever bending frequencies (Hz).

    f_n = (beta_n * L)^2 / (2 * pi * L^2) * sqrt(EI / m)
    """
    if n_modes < 1 or n_modes > len(CANTILEVER_BENDING_BETA_L):
        raise ValueError(f"n_modes must be between 1 and {len(CANTILEVER_BENDING_BETA_L)}")
    if length <= 0 or ei <= 0 or mass_per_length <= 0:
        raise ValueError("length, ei, and mass_per_length must be positive")

    betas = np.array(CANTILEVER_BENDING_BETA_L[:n_modes], dtype=float)
    return (betas**2) / (2.0 * math.pi * length**2) * math.sqrt(ei / mass_per_length)


def uniform_cantilever_torsion_hz(
    length: float,
    gj: float,
    i_theta_per_length: float,
    n_modes: int = 3,
) -> np.ndarray:
    """Closed-form St-Venant uniform cantilever torsion frequencies (Hz).

    f_n = (2*n - 1) / (4 * L) * sqrt(GJ / I_theta)
    """
    if n_modes < 1:
        raise ValueError("n_modes must be >= 1")
    if length <= 0 or gj <= 0 or i_theta_per_length <= 0:
        raise ValueError("length, gj, and i_theta_per_length must be positive")

    n = np.arange(1, n_modes + 1, dtype=float)
    return (2.0 * n - 1.0) / (4.0 * length) * math.sqrt(gj / i_theta_per_length)
