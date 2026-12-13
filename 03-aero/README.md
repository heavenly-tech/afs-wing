# Stage 03: Aerodynamics (Planned)

Status: **stub only — aerodynamic matrices not implemented yet.**

Stage 03 will build the quasi-steady strip aerodynamics model from thesis p.8 (Eq. 9–10) and p.23 on top of the Stage 01 corrected-physics structural baseline ($M_{\text{rebuilt}}$ and converged 1-D Beam FE), using an elliptical spanwise lift-curve slope $a_1(y) = 2\pi \sqrt{1 - (y/b)^2}$, control-surface effectiveness coefficients $a_2(y), b_2(y)$ for chord fraction $g = 0.30$ (thesis value, p.11, p.23), air density $\rho = 1.225\ \text{kg/m}^3$, and pitch damping derivative $M_{\dot{\theta}} = -1.2$ (thesis values, p.23).

**Goal**: compute the generalized aerodynamic matrices from first principles and **compare against thesis values** (thesis p.24) as a reference column only—thesis numbers are rough, plausible reference values, not ground truth, and the model will not be tuned to match them.

## Contents

- `targets.py`: exposes Stage 03 thesis inputs and reference comparison values from `common/thesis_data.py` and writes `results/targets.json`.
- `report.typ`: stub report documenting goals, planned method, thesis reference values (comparison only), planned validation, and assumptions.
- `tests/test_aero_targets.py`: smoke test for `targets.py`.
