#import "/common/report-template.typ": report, fmt

#let data = json("results/targets.json")
#let t = data.targets
#let drv = data.derived_from_thesis_flutter_target

#show: report.with(
  title: "Stage 05: Active Flutter Suppression Control",
  subtitle: "Stub report — planned speed-scheduled LQR / LQG design and thesis reference values (comparison only)",
  stage: "Stage 05 — 05-control",
)

= Purpose

Stage 05 will synthesize and verify closed-loop active flutter suppression controllers on the Stage 01–03 corrected-physics baseline ($M_"rebuilt"$ from Appendix B and its computed open-loop flutter speed $U_f$) @andalaft2017afs, starting with the thesis's speed-scheduled LQR formulation and extending it to an output-feedback LQG controller with formal controllability, observability, and robustness checks. Planned robust designs reference @skogestad2005multivariable and @zhou1998robust. The goal is to evaluate control authority and gust rejection from the corrected physics and compare the resulting metrics against the thesis-reported values (e.g., #fmt(t.ssm_min_control_rate_deg_s, digits: 1) deg/s at $R times #fmt(t.ssm_r_scale_min_rate, digits: 0)$, thesis p.1, p.16) as a comparison column only—thesis numbers are rough, plausible reference values, not ground truth, and will never be matched by tuning. This document is a planning stub; no controller gains or gust responses have been computed yet.

= Thesis reference

In the original project (thesis p.1, p.9–10, p.16–17, p.19–20), the aeroelastic model is cast into an $n = #t.state_dim_n$-state, $m = #t.input_dim_m$-input state-space form with inputs $[delta, w_g]$ and sensor output matrix $C_"SS"$ ($p >= 8$, Eq. 14–18, p.9–10, p.24). A continuous-time LQR cost $J = integral (x^T Q x + u^T R u) dif t$ is minimized with $Q = I$ and scalar $R$ scaled by a weighting factor; the gust input column $w_g$ is omitted when solving the algebraic Riccati equation, and the gain matrix is recomputed across airspeed $U$ ("adaptive" or speed-scheduled LQR, thesis p.10).

Two gust test cases are reported:
- *Standard state-space model (SSM, constant airspeed)*: a `1-cos` vertical gust of duration #fmt(t.ssm_gust_duration_s, digits: 1) s and amplitude #fmt(t.ssm_gust_amplitude_ms, digits: 1) m/s at #fmt(t.ssm_speed_percent_flutter, digits: 0)% of the open-loop flutter speed (#fmt(drv.ssm_test_airspeed_ms, digits: 2) m/s when evaluated against the thesis #fmt(drv.thesis_open_loop_flutter_ms, digits: 1) m/s comparison value, thesis p.1, p.10). The `R x1000` LQR achieved stability with a thesis comparison control rate of #fmt(t.ssm_min_control_rate_deg_s, digits: 1) deg/s (thesis value, p.1, p.16 Fig. 10).
- *Airspeed-varying model (ASM)*: a #fmt(t.asm_vg_duration_s, digits: 2) s, #fmt(t.asm_vg_amplitude_ms, digits: 1) m/s vertical gust combined with a #fmt(t.asm_lg_duration_s, digits: 1) s, #fmt(t.asm_lg_amplitude_ms, digits: 1) m/s longitudinal gust at #fmt(t.asm_speed_below_flutter_ms, digits: 1) m/s below the flutter speed (#fmt(drv.asm_test_airspeed_ms, digits: 1) m/s when evaluated against the thesis comparison $U_f$; thesis values, p.1, p.16–17 Fig. 11–12). The thesis notes that its open-loop ASM simulation exhibited numerical instability (thesis p.17).

The thesis evaluated controllability by simulation only, did not assess observability (thesis p.16), and recommended an LQG (Kalman-filter) architecture for future work (thesis p.1, p.19–20).

#figure(
  table(
    columns: (auto, 1fr, auto),
    align: (left, left, left),
    table.header(
      [*Item*],
      [*Thesis reference value (comparison only)*],
      [*Source*],
    ),
    [State-space dimensions], [$n = #t.state_dim_n$ states, $m = #t.input_dim_m$ inputs ($delta$, $w_g$), $p >= 8$ outputs], [#t.page_ref],
    [LQR weights], [$Q = I$ ($8 times 8$), $R$ scalar factor; speed-scheduled at each $U$], [thesis p.10],
    [SSM gust case], [1-cos vertical gust: #fmt(t.ssm_gust_duration_s, digits: 1) s, #fmt(t.ssm_gust_amplitude_ms, digits: 1) m/s at #fmt(t.ssm_speed_percent_flutter, digits: 0)% $U_f$ (#fmt(drv.ssm_test_airspeed_ms, digits: 2) m/s from thesis $U_f$)], [#t.ssm_ref],
    [SSM minimum control rate], [#fmt(t.ssm_min_control_rate_deg_s, digits: 1) deg/s with $R times #fmt(t.ssm_r_scale_min_rate, digits: 0)$ LQR], [#t.ssm_ref],
    [ASM gust case], [#fmt(t.asm_vg_duration_s, digits: 2) s, #fmt(t.asm_vg_amplitude_ms, digits: 1) m/s VG + #fmt(t.asm_lg_duration_s, digits: 1) s, #fmt(t.asm_lg_amplitude_ms, digits: 1) m/s LG at $U_f - #fmt(t.asm_speed_below_flutter_ms, digits: 1)$ m/s (#fmt(drv.asm_test_airspeed_ms, digits: 1) m/s from thesis $U_f$)], [#t.asm_ref],
    [Recommended extension], [Output-feedback LQG with formal observability analysis], [thesis p.1, p.16, p.19–20],
  ),
  caption: [Thesis control reference values (comparison column only; not yet computed in Stage 05). Stage 05 gust test airspeeds will be anchored to the Stage 03 corrected-physics baseline $U_f$.],
)

= Method

Planned implementation for Stage 05:
1. Build the continuous-time state-space matrices $(A(U), B_delta (U), B_(w g) (U), C_"SS")$ from the Stage 01–02 corrected-physics baseline ($M_"rebuilt"$) and solve the continuous algebraic Riccati equation via `scipy.linalg.solve_continuous_are` across $U = 0$–$100$ m/s (thesis sweep, p.23) for the thesis `R` scaling sweep (including $R times #fmt(t.ssm_r_scale_min_rate, digits: 0)$).
2. Compute numerical controllability and observability Gramians / PBH rank metrics across airspeed using the sensor rows from `C_SS` (thesis p.24).
3. Simulate both the SSM (`1-cos` vertical gust at #fmt(t.ssm_speed_percent_flutter, digits: 0)% of the baseline $U_f$) and ASM (combined vertical and longitudinal gusts at $U_f - #fmt(t.asm_speed_below_flutter_ms, digits: 1)$ m/s using stiff-capable ODE integrators in `scipy.integrate.solve_ivp` to avoid the thesis's open-loop numerical instability).
4. Design an LQG regulator (LQR + continuous Kalman filter) using realistic sensor subsets and verify closed-loop stability margins, peak deflection $|delta|$, and peak rate $|dot(delta)|$ against the Stage 05 corrected-physics actuator baseline limits.

= Planned validation

- Closed-loop eigenvalue verification over $0$–$100$ m/s (thesis sweep, p.23) confirming strictly negative real parts across all modes.
- Direct check of the Riccati residual $A^T P + P A - P B R^(-1) B^T P + Q = 0$ to $< 10^(-10)$.
- Time-step / solver-tolerance convergence check on both SSM and ASM ODE integrations (including the open-loop ASM case that became numerically unstable in thesis p.17).
- Side-by-side comparison of baseline ($M_"rebuilt"$) and arithmetic-diagnostic (printed-matrix) `R x1000` SSM peak deflection and control rate against the thesis comparison value (#fmt(t.ssm_min_control_rate_deg_s, digits: 1) deg/s; thesis p.1, p.16) without tuning.
- Separation-principle check for LQG (closed-loop poles equal union of LQR poles and Kalman estimator poles).

= Gaps and assumptions

- Stage 05 carries forward the Stage 01–03 corrected-physics baseline ($M_"rebuilt"$ and its computed $U_f$); thesis values (#fmt(t.ssm_min_control_rate_deg_s, digits: 1) deg/s, thesis p.1, p.16) are a comparison column only.
- Full-state feedback LQR assumes noiseless access to all 8 generalized coordinates and rates; practical implementation requires the planned LQG estimator.
- Actuator dynamics (bandwidth, phase lag, deflection saturation at the Stage 05 computed baseline limit, and rate saturation) are omitted in the thesis LQR synthesis and will be coupled from Stage 05 once characterized.
- Longitudinal gusts in the ASM model enter as time-varying airspeed $U(t)$ inside $A(U(t))$ and $B(U(t))$; gain scheduling lag and frozen-coefficient vs LTV stability margins must be checked explicitly.
