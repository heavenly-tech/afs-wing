#import "/common/report-template.typ": report, fmt, fmt_pct

#let data = json("results/targets.json")
#let t = data.targets
#let kc = data.kinematic_consistency_check
#let loc = data.actuator_location

#show: report.with(
  title: "Stage 06: Piezoelectric Stack Trailing-Edge Actuator",
  subtitle: "Stub report — planned kinematics, limits, and thesis reference values (comparison only)",
  stage: "Stage 06 — 06-actuator",
)

= Purpose

Stage 06 will formulate a kinematic and electromechanical limit model of the piezoelectric stack trailing-edge actuator used to drive the wing's #fmt(t.g_chord_fraction * 100, digits: 0)% chord control surface (thesis p.11) @andalaft2017afs, coupling deflection limits, hinge-moment loading, and rate/bandwidth constraints back to Stage 05 closed-loop control demands. Following the project's binding policy, the corrected physics is the baseline and thesis-reported numbers serve strictly as rough, plausible comparison values—never ground truth to match by tuning. This document is a planning stub; full electromechanical modelling has not been carried out yet, while the first-principles linkage kinematics and deflection limit have already been computed in `06-actuator/targets.py`.

= Thesis reference

The original project reverse-engineered a piezoelectric stack trailing-edge actuator (thesis p.5, p.11–12, Appendices D–F), manufactured by EDM and lathe in steel and brass with 4 mm PMMA plates (thesis p.12). The hardware was not tested experimentally because of high-voltage safety risks (thesis p.11–12). Control-surface deflection is related to translational stack output stroke $a_t$ and lever arm $b_t$ by (thesis p.5):
$ delta = arctan(a_t / b_t). $

#figure(
  table(
    columns: (auto, 1fr, auto),
    align: (left, left, left),
    table.header(
      [*Parameter*],
      [*Thesis value (reference / input)*],
      [*Source*],
    ),
    [Actuator type], [#t.type], [#t.page_ref],
    [Actuator angular limit $gamma_"max"$], [$plus.minus #fmt(t.gamma_max_deg, digits: 1)$ deg], [thesis p.11 (Table 3)],
    [Translational stroke $a_(t,"max")$], [$plus.minus #fmt(t.a_t_max_mm, digits: 1)$ mm], [thesis p.11 (Table 3)],
    [Tabulated max deflection $delta_"max"$], [$plus.minus #fmt(t.delta_max_deg, digits: 1)$ deg (set arbitrarily; comparison value only)], [thesis p.11 (Table 3)],
    [Lever arm $b_t$], [#fmt(t.b_t_mm, digits: 3) mm (reported as derived from $delta_"max"$)], [thesis p.11 (Table 3)],
    [Control-surface chord fraction $g$], [#fmt(t.g_chord_fraction * 100, digits: 0)%], [thesis p.11 (Table 3)],
    [Kinematics relation], [#raw(t.kinematics_formula)], [#t.kinematics_ref],
    [Piezo stack mass], [#fmt(t.stack_mass_kg, digits: 3) kg each], [thesis p.12 (Table 4)],
    [Total actuator mass], [#fmt(t.actuator_total_mass_kg, digits: 3) kg (including stacks)], [thesis p.12 (Table 4)],
  ),
  caption: [Thesis actuator inputs and comparison values (thesis p.5, p.11–12).],
)

== First-principles linkage geometry and Table 3 discrepancy

From first-principles right-triangle horn kinematics (thesis p.5), the piezoelectric stack mechanism converts axial stack expansion into a linear translational stroke $a_t$ acting perpendicular to a trailing-edge control-surface horn (lever arm) of length $b_t$ offset from the control-surface hinge line. Displacing the horn tip transversely by $a_t$ rotates the control surface through an angle $delta$ satisfying:
$ tan(delta) = a_t / b_t arrow.r.double delta = arctan(a_t / b_t). $

Evaluating this geometry in `06-actuator/targets.py` (`results/targets.json`) using the Table 3 dimensions $a_(t,"max") = #fmt(kc.a_t_max_mm, digits: 1)$ mm and $b_t = #fmt(kc.b_t_mm, digits: 3)$ mm (thesis values, p.11) produces:
- *Computed baseline max deflection*: $delta_"max,baseline" = arctan(#fmt(kc.a_t_max_mm, digits: 1) / #fmt(kc.b_t_mm, digits: 3)) = #fmt(kc.computed_delta_max_deg, digits: 1)$ deg (#fmt(kc.computed_delta_max_deg, digits: 2) deg) rather than the stated $#fmt(kc.tabulated_delta_max_deg, digits: 1)$ deg (thesis value, Table 3, p.11), a discrepancy of #fmt(kc.discrepancy_deg, digits: 1) deg (#fmt_pct(kc.discrepancy_pct, digits: 1)).
- *Inverse geometric check*: achieving $delta_"max" = #fmt(kc.tabulated_delta_max_deg, digits: 1)$ deg at stroke $a_(t,"max") = #fmt(kc.a_t_max_mm, digits: 1)$ mm requires a shorter lever arm $b_t = a_(t,"max") / tan(#fmt(kc.tabulated_delta_max_deg, digits: 0) degree) = #fmt(kc.b_t_required_for_tabulated_delta_mm, digits: 3)$ mm (vs tabulated $#fmt(kc.b_t_mm, digits: 3)$ mm), or holding $b_t = #fmt(kc.b_t_mm, digits: 3)$ mm requires a larger stroke $a_(t,"max") = b_t tan(#fmt(kc.tabulated_delta_max_deg, digits: 0) degree) = #fmt(kc.a_t_required_for_tabulated_delta_mm, digits: 3)$ mm.

*Baseline decision for Stage 06*: Stage 06 will use the computed *$plus.minus #fmt(kc.baseline_delta_max_deg, digits: 1)$ deg* ($plus.minus #fmt(kc.baseline_delta_max_deg, digits: 2)$ deg) as the corrected-physics deflection baseline, retaining the thesis-stated $plus.minus #fmt(kc.tabulated_delta_max_deg, digits: 1)$ deg (thesis Table 3, p.11) strictly as the thesis comparison value.

= Method

Planned implementation for Stage 06:
1. Build an exact linkage kinematic model covering the flexural amplification stage ($gamma_"max"$ to $a_t$) and the trailing-edge horn ($a_t, b_t$ to $delta$), adopting the computed $plus.minus #fmt(kc.baseline_delta_max_deg, digits: 1)$ deg limit from $(a_(t,"max"), b_t) = (#fmt(kc.a_t_max_mm, digits: 1), #fmt(kc.b_t_mm, digits: 3))$ mm as baseline and reporting the thesis Table 3 value ($plus.minus #fmt(kc.tabulated_delta_max_deg, digits: 1)$ deg) alongside as a comparison reference.
2. Model aerodynamic hinge moments on the #fmt(t.g_chord_fraction * 100, digits: 0)% chord trailing-edge surface across airspeed $U = 0$–$100$ m/s (thesis sweep, p.23) and the Stage 04 corrected-physics gust cases.
3. Parameterize representative commercial piezoelectric stack specifications (blocked force, free stroke, axial stiffness, capacitance/current-limited slew rate) since the thesis omits stack electromechanical parameters.
4. Feed actuator saturation ($plus.minus #fmt(kc.baseline_delta_max_deg, digits: 1)$ deg baseline), rate limit ($plus.minus dot(delta)_"max"$), and bandwidth roll-off back into Stage 04 closed-loop simulations to verify whether flutter suppression remains stable under realistic actuator constraints.

= Planned validation

- Closed-form trigonometric and virtual-work verification of displacement amplification and mechanical advantage ($delta(a_t)$ and torque-to-force transmission ratio).
- Mass-budget reconciliation verifying consistency with the Stage 01 point mass $m_A = #fmt(t.actuator_total_mass_kg, digits: 3)$ kg at $(x_A, y_A) = (#fmt(loc.x_m, digits: 2), #fmt(loc.y_m, digits: 2))$ m (thesis p.12, p.23).
- Sensitivity sweep over missing stack stiffness, blocked force, and amplifier current limits showing the feasible region that meets Stage 04 gust control-rate demands.

= Gaps and assumptions

- #t.missing_data
- The actuator was never bench-tested in the thesis due to high-voltage risk (thesis p.11–12), so friction, backlash, and flexural-hinge compliance losses are unmeasured.
- Following the Stage 06 baseline decision, the computed $#fmt(kc.baseline_delta_max_deg, digits: 1)$ deg deflection limit ($arctan(#fmt(kc.a_t_max_mm, digits: 1) / #fmt(kc.b_t_mm, digits: 3))$) is used as the corrected-physics baseline, with the thesis-stated $#fmt(kc.tabulated_delta_max_deg, digits: 1)$ deg (thesis Table 3, p.11) carried only as a comparison reference.
