# Stage 05: Active Flutter Suppression Control (Planned)

Status: **stub only — LQR/LQG controllers and gust simulations not implemented yet.**

Stage 05 will build on the Stage 01–03 RR baseline ($M_{\text{rebuilt}}$ from Appendix B and its computed open-loop flutter speed $U_f$) to implement the 8-state speed-scheduled LQR controller from thesis p.9–10 and p.16–17, assess full controllability and observability formally, extend the design to an output-feedback LQG controller (recommended as future work in thesis p.1, p.19–20), and simulate the `1-cos` gust cases.

**Goal**: synthesize and verify closed-loop controllers on the rebuilt structural baseline and **compare against thesis values** as a reference column only—thesis control metrics are rough, plausible reference values, not ground truth, and controller weights will not be tuned to match them. Actuator deflection limits come from generated `06-actuator/results/targets.json` (kinematic baseline), not hand-typed README numbers.

Thesis reference values (comparison column only):
- LQR with $Q = I$ ($8 \times 8$) and scalar $R$ scaled by a factor, recomputed at each airspeed $U$ with the gust column omitted during gain synthesis (thesis p.10).
- Standard state-space model (SSM): `1-cos` vertical gust (`1 s`, `5 m/s`) at `125 %` of the open-loop flutter speed; thesis comparison value: minimum control rate `18.2 deg/s` for the `R x1000` case (thesis value, p.1, p.16).
- Airspeed-varying model (ASM): `0.25 s`, `1 m/s` vertical gust plus `0.5 s`, `10 m/s` longitudinal gust at `2.8 m/s` below the flutter speed (thesis values, p.1, p.16–17; open-loop ASM had numerical instability on p.17).

## Contents

- `targets.py`: exposes Stage 05 thesis control reference values from `common/thesis_data.py` and writes `results/targets.json`.
- `report.typ`: stub report documenting goals, planned method, thesis reference values (comparison column only), planned validation, and assumptions.
- `tests/test_control_targets.py`: pytest **placeholder** (skipped until control is implemented).
