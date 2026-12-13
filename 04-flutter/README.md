# Stage 04: Flutter Analysis (Planned)

Status: **stub only — flutter speed and frequency not implemented yet.**

Stage 04 will couple the Stage 01 corrected-physics structural baseline ($M_{\text{rebuilt}}$ from Appendix B, checked against the converged 1-D Beam FE modal basis) with the `03-aero` quasi-steady strip aerodynamics to compute open-loop and closed-loop aeroelastic eigenvalues across airspeed $U = 0$ to $100\ \text{m/s}$ (thesis sweep, p.23).

**Goal**: compute the baseline open-loop flutter speed and frequency from the corrected physics and **compare against thesis values** (comparison column only; thesis values are rough, plausible reference values, not ground truth, and will not be matched by tuning). The thesis-printed matrices (p.24) may also be solved strictly as a "reproduce the thesis arithmetic" diagnostic.

Thesis reference values (comparison column only):
- Open-loop flutter speed: `67.8 m/s` (thesis value, p.1, p.10).
- Open-loop flutter frequency: `30.3 Hz` (period `0.033 s`; thesis value, p.17).
- Closed-loop stability: flutter-free over `0–100 m/s` (thesis value, p.1, p.14–15).

## Contents

- `targets.py`: exposes Stage 04 thesis flutter reference values from `common/thesis_data.py` and writes `results/targets.json`.
- `report.typ`: stub report documenting goals, planned method, thesis reference values (comparison column only), planned validation, and assumptions.
- `tests/test_flutter_targets.py`: smoke test for `targets.py`.
