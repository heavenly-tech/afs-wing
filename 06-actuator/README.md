# Stage 06: Piezoelectric Stack Trailing-Edge Actuator (Planned)

Status: **stub only — full actuator compliance and force/rate limits not implemented yet (kinematic deflection limit computed).**

Stage 06 will model the piezoelectric stack trailing-edge actuator from thesis p.5 and p.11–12 (Tables 3–4), check its kinematics and hinge-moment limits against Stage 04 control demands, and compare against thesis reference values (comparison only; never tuned to match).

## First-principles kinematics and baseline decision

The piezoelectric stack actuator delivers a peak linear stroke $a_{t,\max}$ (thesis Table 3, p.11) acting on a trailing-edge horn of length $b_t$ (thesis Table 3, p.11). By right-triangle kinematics (thesis p.5), $\delta_{\max} = \arctan(a_{t,\max} / b_t)$.

Run `make results` (or `python 06-actuator/targets.py`) to refresh **`results/targets.json`**, which holds the computed kinematic baseline, thesis Table 3 comparison values, and the discrepancy check (`kinematic_consistency_check`).

**Baseline decision**: Stage 06 uses the computed $\delta_{\max}$ from `targets.json` as the structural baseline; the thesis-stated Table 3 deflection is kept strictly as a comparison value.

## Contents

- `targets.py`: exposes Stage 06 thesis actuator parameters from `common/thesis_data.py`, computes the kinematic baseline, and writes `results/targets.json`.
- `report.typ`: stub report documenting goals, horn geometry, baseline decision, planned method, and missing data.
- `tests/test_actuator_targets.py`: smoke test that `targets.py` runs and the JSON exports are internally consistent.