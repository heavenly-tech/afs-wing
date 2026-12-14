#import "/common/report-template.typ": report, fmt

#let data = json("results/targets.json")
#let t = data.targets
#let geom = data.geometry
#let cc = data.computed_constants

#show: report.with(
  title: "Quasi-steady strip aerodynamics (generalized forces)",
  subtitle: "Planning stub — \(B_\mathrm{aero}\), damping, control and gust inputs",
  stage: "Generalized aerodynamics",
)

= Purpose

The generalized-aerodynamics capability will build the generalized aerodynamic stiffness, aerodynamic damping, control-surface effectiveness, and gust forcing matrices for the cantilever wing on top of the structural modal baseline ($M_"rebuilt"$ from Appendix B, checked against the converged 1-D Beam FE model) @andalaft2017afs. Strip-theory building blocks follow @katzplotkin2001lowspeed; optional unsteady lag checks use @theodorsen1935naca496 and @wagner1925dynamic. The goal is to compute the aerodynamic operators from first principles and compare them against the thesis-printed matrices (thesis p.24). Thesis numbers are treated strictly as rough, plausible reference values—not ground truth—and will not be matched by tuning. This document is a planning stub; no aerodynamic matrices have been computed in this stage yet.

= Thesis reference

In the original project (thesis p.8 Eq. 9–10, p.23–24), incompressible quasi-steady strip theory is combined with an elliptical spanwise lift-curve slope to form generalized forces on the four Rayleigh-Ritz modes:
- Lift per unit span (thesis Eq. 9, p.8):
  $ dif L = 1/2 rho U^2 c [a_1(y)(theta + dot(z)/U + w_g/U) + a_2(y) delta] dif y $
- Pitching moment per unit span about the flexural axis (thesis Eq. 10, p.8):
  $ dif M = 1/2 rho U^2 c^2 [e a_1(y)(theta + dot(z)/U + w_g/U) + b_2(y) delta + M_(dot(theta)) dot(theta) c / (4 U)] dif y $
where $a_1(y) = a_"max" sqrt(1 - (y/b)^2)$ with $a_"max" = 2 pi$, $b_1 = e a_1$, $e = x_f / c - 0.25$, $a_2 = (a_1 / pi) [arccos(1 - 2 g) + 2 sqrt(g(1 - g))]$, and $b_2 = -(a_1 / pi)(1 - g) sqrt(g(1 - g))$ (thesis p.8, p.23). Printed generalized aerodynamic matrices ($K_"aero"$, $C_"aero"$, $g$, and $h$ at $U = 1$ m/s) appear on thesis p.24 and will be used as a comparison reference only.

#figure(
  table(
    columns: (auto, 1fr, auto),
    align: (left, left, left),
    table.header(
      [*Parameter / relation*],
      [*Thesis value or formula*],
      [*Source*],
    ),
    [Aerodynamic model], [#t.model_type], [#t.page_ref],
    [Maximum lift-curve slope $a_"max"$], [$2 pi$ (#fmt(cc.a_max_rad_inv, digits: 4) rad#super[-1])], [#t.page_ref],
    [Lift distribution $a_1(y)$], [#raw(t.a1_formula)], [#t.page_ref],
    [Moment-arm factor $b_1(y)$], [#raw(t.b1_formula)], [#t.page_ref],
    [Control lift derivative $a_2(y)$], [#raw(t.a2_formula) (ratio $a_2/a_1 = #fmt(cc.a2_over_a1_at_g, digits: 4)$ at $g=#fmt(t.g_chord_fraction, digits: 2)$)], [#t.page_ref],
    [Control moment derivative $b_2(y)$], [#raw(t.b2_formula) (ratio $b_2/a_1 = #fmt(cc.b2_over_a1_at_g, digits: 4)$ at $g=#fmt(t.g_chord_fraction, digits: 2)$)], [#t.page_ref],
    [Air density $rho$], [#fmt(t.rho_kg_m3, digits: 3) kg/m#super[3]], [#t.page_ref],
    [Pitch damping derivative $M_(dot(theta))$], [#fmt(t.m_thetadot, digits: 1)], [#t.page_ref],
    [Control surface span and chord fraction], [$y in [#fmt(geom.ysr_m, digits: 2), #fmt(geom.yst_m, digits: 2)]$ m, $g = #fmt(geom.g_chord_fraction * 100, digits: 0)$% ($x_s = #fmt(geom.xs_m, digits: 2)$ m)], [#geom.page_ref],
    [Airspeed sweep $U$], [#fmt(t.u_min_ms, digits: 1) to #fmt(t.u_max_ms, digits: 1) m/s, step #fmt(t.u_step_ms, digits: 1) m/s], [#t.page_ref],
    [Section eccentricities $e = x_f/c - 0.25$], [inner #fmt(cc.section_eccentricities.at(0).e_ratio, digits: 3), middle #fmt(cc.section_eccentricities.at(1).e_ratio, digits: 3), outer #fmt(cc.section_eccentricities.at(2).e_ratio, digits: 3)], [#geom.page_ref],
  ),
  caption: [Thesis aerodynamic inputs and reference values (comparison only; not yet computed in Stage 03). Derived constants ($a_2/a_1$, $b_2/a_1$, $e$) are computed in `03-aero/targets.py` from thesis inputs.],
)

= Method

Planned implementation for Stage 03:
1. Evaluate the spanwise aerodynamic integrals analytically or via high-order Gauss-Legendre quadrature over the three wing sections ($0$–$0.5$, $0.5$–$1.0$, $1.0$–$1.5$ m; thesis p.23) for the Stage 01 corrected-physics baseline (4-mode Rayleigh-Ritz rebuilt basis and converged 1-D Beam FE mode shapes).
2. Assemble generalized aerodynamic stiffness $B_"aero"$, damping $C_"aero"$, control input vector $g$, and gust input vector $h$ as functions of airspeed $U$ and air density $rho$.
3. Verify sign conventions carefully on the $dot(z)/U$ plunge term and the $(x_f - x_"ac")$ moment arm, especially where $x_f$ varies by section.
4. Export baseline matrices to JSON for direct consumption by Stage 03 (flutter) and Stage 04 (control).

= Planned validation

- Compare the computed 4-mode aerodynamic stiffness, aerodynamic damping, control vector $g$ ($U = 1$), and gust vector $h$ ($U = 1$) against the thesis-printed 4-digit values on thesis p.24 as a reference diagnostic (without tuning).
- Quadrature convergence check (comparing Gauss-Legendre orders against analytical elliptic integrals on the piecewise intervals).
- Dimensional consistency and limiting-case checks (zero control deflection, rigid pitch/plunge limits against 2-D thin-airfoil lift and moment formulas).
- Cross-check of unsteady-vs-quasi-steady sensitivity (optional Theodorsen reduced-frequency check to quantify the quasi-steady approximation error).

= Gaps and assumptions

- Stage 03 builds on the Stage 01 corrected-physics structural baseline ($M_"rebuilt"$ and converged Beam FE); thesis-printed p.24 matrices serve only as a comparison reference.
- Wind-tunnel wall interference for the 5x7 ft tunnel is not modelled (thesis p.10).
- Quasi-steady strip theory omits wake memory (Theodorsen lag) and 3-D tip-vortex induction beyond the prescribed elliptical $a_1(y)$ factor.
- The printed aero stiffness matrix on thesis p.24 is shown multiplied by $rho U$ in the thesis notes rather than $rho U^2$; Stage 03 will derive the physically correct velocity scaling ($U$ vs $U^2$) from Eq. 9–10 (p.8) and report any discrepancy against p.24 transparently.
