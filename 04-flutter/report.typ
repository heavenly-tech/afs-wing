#import "/common/report-template.typ": report, fmt

#let data = json("results/targets.json")
#let t = data.targets
#let sw = data.sweep
#let dc = data.derived_checks

#show: report.with(
  title: "Stage 04: Aeroelastic Flutter Analysis",
  subtitle: "Stub report — planned flutter solver and thesis reference values (comparison only)",
  stage: "Stage 04 — 04-flutter",
)

= Purpose

Stage 04 will compute open-loop aeroelastic frequency and damping ($V$-$g$ / $V$-$f$) curves and identify the baseline flutter speed and frequency using the Stage 01 corrected-physics structural baseline ($M_"rebuilt"$ rebuilt from Appendix B, checked against the higher-fidelity converged 1-D Beam FE modal basis) @andalaft2017afs. Benchmark and solver references include the Goland cantilever wing @goland1945flutter, doublet-lattice unsteady aero @albano1969dlm, Roger rational-function aerodynamics @roger1977rfa, and the SHARPy toolbox @delcarre2019sharpy. The goal is to compute the corrected-physics flutter boundary and compare it against the thesis-reported values (e.g., #fmt(t.open_loop_flutter_speed_ms, digits: 1) m/s and #fmt(t.open_loop_flutter_freq_hz, digits: 1) Hz; thesis values, p.1, p.10, p.17), which serve strictly as a comparison column—rough, plausible reference values, not ground truth—and will never be matched by tuning. Solving the thesis-printed $M$/$K$ (p.24) is retained only as a "reproduce the thesis arithmetic" diagnostic. This document is a planning stub; no flutter calculations have been performed yet.

= Thesis reference

In the original project (thesis p.1, p.10, p.14–17), the coupled structural-aerodynamic quadratic eigenvalue problem (thesis Eq. 2) is solved across $U = #fmt(sw.u_min_ms, digits: 1)$ to $#fmt(sw.u_max_ms, digits: 1)$ m/s in steps of $#fmt(sw.u_step_ms, digits: 1)$ m/s using MATLAB `polyeig`. The flow is treated as incompressible ($M < 0.3$).

#figure(
  table(
    columns: (auto, 1fr, auto),
    align: (left, left, left),
    table.header(
      [*Quantity*],
      [*Thesis reference value (comparison only)*],
      [*Source*],
    ),
    [Open-loop flutter speed], [#fmt(t.open_loop_flutter_speed_ms, digits: 1) m/s], [#t.open_loop_flutter_speed_ref],
    [Open-loop flutter frequency], [#fmt(t.open_loop_flutter_freq_hz, digits: 1) Hz (period #fmt(t.open_loop_flutter_period_s, digits: 3) s; $1/f = #fmt(dc.period_from_thesis_freq_s, digits: 4)$ s computed)], [#t.open_loop_flutter_freq_ref],
    [Closed-loop flutter-free envelope], [#fmt(t.closed_loop_flutter_free_min_ms, digits: 0)–#fmt(t.closed_loop_flutter_free_max_ms, digits: 0) m/s], [#t.closed_loop_ref],
    [Flow regime], [#t.flow_regime], [#t.closed_loop_ref],
    [Thesis eigenvalue solver], [#t.eigenvalue_solver_thesis], [#sw.page_ref],
  ),
  caption: [Thesis flutter reference values (comparison column only; not yet computed in Stage 04).],
)

= Method

Planned implementation for Stage 04:
1. Formulate the coupled equations of motion $M dot.double(q) + C(U) dot(q) + K(U) q = 0$ via state-space companion linearization (equivalent to MATLAB `polyeig`) and solve with `scipy.linalg.eig` over the airspeed grid $U = #fmt(sw.u_min_ms, digits: 1)$–$#fmt(sw.u_max_ms, digits: 1)$ m/s.
2. Track aeroelastic branches continuously using modal assurance / eigenvector correlation across airspeed steps, avoiding mode-crossing mislabelling.
3. Locate the zero-damping crossing ($Re(lambda) = 0$) precisely using root-finding (`scipy.optimize.brentq`) to report flutter speed $U_f$ and flutter frequency $f_f = Im(lambda)/(2 pi)$.
4. Run the corrected-physics models as primary baseline and check: (i) rebuilt 4-mode Rayleigh-Ritz matrices from Appendix B ($M_"rebuilt"$, baseline), (ii) converged Stage 01 1-D Beam FE modes (higher-fidelity check), plus (iii) thesis-printed matrices (p.24) as a "reproduce the thesis arithmetic" diagnostic only—comparing all results side by side against the thesis reference values without tuning.

= Planned validation

- Zero-airspeed limit ($U = 0$): verify that all aeroelastic eigenvalues recover the Stage 01 undamped structural natural frequencies to machine precision.
- Companion-matrix eigenvalue check against direct `scipy.linalg.eig` of the first-order state matrix $A_"SS" (U)$ (with the thesis-printed $A_"SS"$ at $U = 1$ m/s on p.24 used only as an arithmetic diagnostic check).
- Time-domain free-response verification just below and just above $U_f$ confirming decaying vs growing oscillations at the predicted frequency $f_f$.
- Side-by-side comparison of the baseline ($M_"rebuilt"$ and Beam FE) and arithmetic-diagnostic (printed-matrix) flutter speed and frequency against the thesis comparison values (#fmt(t.open_loop_flutter_speed_ms, digits: 1) m/s, #fmt(t.open_loop_flutter_freq_hz, digits: 1) Hz; thesis p.1, p.10, p.17), reporting percentage differences directly.

= Gaps and assumptions

- Stage 04 carries forward the Stage 01 baseline decision: $M_"rebuilt"$ (corrected physics from Appendix B) is the baseline, and thesis-reported flutter values (#fmt(t.open_loop_flutter_speed_ms, digits: 1) m/s, #fmt(t.open_loop_flutter_freq_hz, digits: 1) Hz; thesis p.1, p.10, p.17) are a comparison column only.
- Structural damping is zero in the thesis analytical model; sensitivity to small modal damping ratios will be noted separately.
- Quasi-steady strip aerodynamics neglects unsteady lag (Theodorsen function), which can alter predicted flutter speed at moderate reduced frequencies.
