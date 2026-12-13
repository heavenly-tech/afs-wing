# Stage 06: Piezoelectric Stack Trailing-Edge Actuator (Planned)

Status: **stub only — full actuator compliance and force/rate limits not implemented yet (kinematic deflection limit computed).**

Stage 06 will model the piezoelectric stack trailing-edge actuator from thesis p.5 and p.11–12 (Tables 3–4), check its kinematics and hinge-moment limits against the Stage 04 corrected-physics control demands, and compare against the thesis reference values (comparison only; never tuned to match).

## First-principles kinematics and baseline decision

The piezoelectric stack actuator delivers a peak linear translational stroke $a_{t,\max} = \pm 0.5\ \text{mm}$ (thesis value, Table 3, p.11) acting perpendicular to a trailing-edge control-surface horn (lever arm) of length $b_t = 1.737\ \text{mm}$ (thesis value, Table 3, p.11) measured from the control-surface hinge line. By right-triangle horn trigonometry (thesis p.5), $\tan(\delta) = a_t / b_t$, so:

$$\delta_{\max} = \arctan\!\left(\frac{a_{t,\max}}{b_t}\right) = \arctan\!\left(\frac{0.5}{1.737}\right) = 16.1^\circ \quad (\text{16.06 deg computed in } \texttt{targets.py})$$

This is $3.9\ \text{deg}$ ($-19.7\%$, computed) below the stated `20 deg` in thesis Table 3 (p.11); achieving `20 deg` at $a_{t,\max} = 0.5\ \text{mm}$ would require a shorter lever arm $b_t = 1.374\ \text{mm}$ (computed). **Baseline decision**: Stage 06 uses the computed **`16.1 deg`** as the corrected-physics baseline deflection limit, with the thesis-stated `20 deg` (thesis Table 3, p.11) kept strictly as the thesis comparison value.

## Contents

- `targets.py`: exposes Stage 06 thesis actuator parameters from `common/thesis_data.py`, computes the kinematic baseline (`16.1 deg`) and Table 3 discrepancy check, and writes `results/targets.json`.
- `report.typ`: stub report documenting goals, first-principles horn geometry ($a_t$, $b_t$), baseline decision (`16.1 deg` baseline vs `20 deg` thesis comparison value), planned method, planned validation, and missing data.
- `tests/test_actuator_targets.py`: test verifying `targets.py` and the `arctan(0.5 / 1.737) = 16.1 deg` baseline computation.
