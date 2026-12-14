"""Smoke tests for 01-structure FE package."""

from structure.beam_fe import solve_beam_fe


def test_beam_fe_returns_four_paired_modes() -> None:
    res = solve_beam_fe(n_elements=48, mass_formulation="consistent", n_modes=10)
    expected = ("1st torsion", "1st bending", "2nd torsion", "2nd bending")
    for label in expected:
        assert res.mode_by_label(label).frequency_hz > 0.0