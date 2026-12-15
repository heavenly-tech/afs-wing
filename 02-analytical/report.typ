#import "/common/report-template.typ": report, fmt, fmt_pct

#let data = json("results/summary.json")
#let geom = data.inputs.geometry
#let sections = data.inputs.sections
#let act = data.inputs.actuator
#let legacy_thesis = "thesis_fe_model" in data.inputs
#let fe_thesis = if legacy_thesis { data.inputs.thesis_fe_model } else { none }
#let cmp_rows = data.comparison_table
#let val = data.validation
#let conv = data.convergence
#let rr_reb = if "rebuilt" in data.rayleigh_ritz { data.rayleigh_ritz.rebuilt } else { none }
#let rr_prt = if "printed" in data.rayleigh_ritz { data.rayleigh_ritz.printed } else { none }
#let rr_cmp_skip = if "comparison_skipped_reason" in data.rayleigh_ritz {
  data.rayleigh_ritz.comparison_skipped_reason
} else { none }
#let spectrum = data.beam_fe.spectrum_first_8
#let mys = data.mystran
#let m11_bd = if legacy_thesis { val.rayleigh_ritz_matrices.m11_breakdown } else { none }
#let m33_bd = if legacy_thesis { val.rayleigh_ritz_matrices.m33_breakdown } else { none }
#let rho_diag = if legacy_thesis {
  val.rayleigh_ritz_matrices.implied_rho_a_scaling_diagnostic
} else { none }
#let th_ref = if "thesis_reference" in data { data.thesis_reference.flutter } else { none }
#let th_nastran = if legacy_thesis { json("results/thesis_nastran_reference.json") } else { none }

#show: report.with(
  title: "Rayleigh–Ritz and beam FE modal analysis",
  subtitle: "Natural frequencies and mode shapes — reduced-order model, converged 1-D beam FE, and MYSTRAN SOL 103",
  stage: "Modal analysis",
)

= Purpose

This report documents the **modal analysis** capability of afs-wing: a verified mass matrix $M$, stiffness matrix $K$, natural frequencies, and coupled bending–torsion mode shapes for a configured cantilever wing. The present run uses the Bristol AFS validation case @andalaft2017afs (rough reference numbers only). The same pipeline will consume `wings/*.yaml` presets. Results feed quasi-steady aerodynamics (@katzplotkin2001lowspeed; planned @theodorsen1935naca496, @wagner1925dynamic) and flutter analysis (@goland1945flutter, @albano1969dlm).

*Binding modelling policy:*
- *Thesis numbers are rough, plausible reference values, NOT ground truth.* We never tune structural or aerodynamic parameters to match thesis outputs.
- *RR baseline:* When the wing preset matches the Bristol thesis case, the baseline is the 4-mode Rayleigh-Ritz model *rebuilt* from Appendix B ($M_"rebuilt"$), paired with converged 1-D Beam FE and MYSTRAN SOL 103. Other presets use the same comparison layout without thesis-only diagnostics.
#if legacy_thesis [
  - *Baseline decision carried forward:* Later stages (Stages 02–04) use $M_"rebuilt"$ (RR baseline) as the structural basis; thesis-reported downstream numbers (such as open-loop flutter at #fmt(th_ref.open_loop_flutter_speed_ms, digits: 1) m/s and #fmt(th_ref.open_loop_flutter_freq_hz, digits: 1) Hz; #th_ref.open_loop_flutter_speed_ref, #th_ref.open_loop_flutter_freq_ref) serve strictly as a comparison column.
]

All computed numbers in this report are loaded directly from generated files (`results/summary.json`, which embeds `results/validation.json` and `results/convergence.json`) produced by `02-analytical/run.py` (imports FE/MYSTRAN from `01-structure/src/structure/`). Numbers taken from the original thesis are explicitly labelled with their thesis page reference.

#if legacy_thesis [
= Thesis reference

The original wing is an unswept, untapered #geom.airfoil cantilever wing of semi-span $b = #fmt(geom.span_b, digits: 2)$ m and chord $c = #fmt(geom.chord_c, digits: 2)$ m, sized for a #geom.wind_tunnel_ft ft wind tunnel with no tunnel wall effects modelled (thesis p.10, p.23). Its spar structure is divided into three equal spanwise sections (inner, middle, outer), with a #fmt(geom.g_chord_fraction * 100, digits: 0)% chord trailing-edge control surface spanning $y = #fmt(geom.ysr, digits: 2)$ m to $#fmt(geom.yst, digits: 2)$ m and an internal actuator point mass $m_A = #fmt(act.mass_kg, digits: 2)$ kg located at $(x_A, y_A) = (#fmt(act.x_m, digits: 2), #fmt(act.y_m, digits: 2))$ m (thesis p.10–12, p.23).

#figure(
  table(
    columns: (auto, auto, auto, auto, auto, auto),
    align: (left, center, right, right, right, right),
    table.header(
      [*Section*],
      [*Span $y$ (m)*],
      [*$E I$ (N m#super[2])*],
      [*$G J$ (N m#super[2]/rad)*],
      [*$x_f$ (m)*],
      [*$rho_A$ (kg/m#super[2])*],
    ),
    ..sections.map(s => (
      s.name,
      fmt(s.y_start, digits: 1) + "–" + fmt(s.y_end, digits: 1),
      fmt(s.ei, digits: 0),
      fmt(s.gj, digits: 1),
      fmt(s.xf, digits: 3),
      fmt(s.rho_a, digits: 3),
    )).flatten(),
  ),
  caption: [Thesis Appendix B structural section properties (thesis values, p.8 Eq. 6 and p.23). Control surface modelled massless (thesis p.8); actuator mass $m_A = #fmt(act.mass_kg, digits: 2)$ kg at $(x_A, y_A) = (#fmt(act.x_m, digits: 2), #fmt(act.y_m, digits: 2))$ m (thesis p.23).],
)

The thesis built two structural models (thesis p.6–8, p.11–13):
- A 4-mode Rayleigh-Ritz analytical model (Eq. 4–7, p.7–8) whose assembled $4 times 4$ matrices $M$ and $K$ are printed to four decimal places on p.24, yielding analytical frequencies reported in Table 5 (p.13) with tentative `"possible ..."` mode labels.
- A #(fe_thesis.total_elements)-element 2-D shell MSC Nastran/Patran SOL 103 model (p.11–12, Tables 1–2) using aluminium and polyester properties, whose first four modes are also reported in Table 5 (p.13).

The thesis itself reports two critical structural caveats:
1. In the Discussion (thesis p.17–18), the author notes that sectional density $rho_A$ in the analytical model was miscalculated, unlinking the analytical and FE models.
2. On thesis p.13, the Nastran FE modal run is noted as failing to capture the expected torsional modes cleanly (exhibiting leading-edge spar and trailing-edge motion instead).
]

= Method

Four independent structural formulations are implemented across `02-analytical/src/analytical/` (Rayleigh–Ritz) and `01-structure/src/structure/` (beam FE, MYSTRAN):

1. *4-mode Rayleigh-Ritz (`rayleigh_ritz.py`)*: uses the thesis assumed-mode basis (Eq. 4, p.7):
   $ z(x, y, t) = (y/b)^2 q_(b 1) + (y/b)^3 q_(b 2) + (y/b)(x - x_f) q_(t 1) + (y/b)^2 (x - x_f) q_(t 2), $
   $ theta(y, t) = (y/b) q_(t 1) + (y/b)^2 q_(t 2), $
   with piecewise-constant $x_f$ per spanwise section. Stiffness $K$ is integrated analytically from $E I$ and $G J$ (Eq. 7, p.8) and mass $M$ from $rho_A$ over $x in [0, c]$ plus $m_A$ at $(x_A, y_A)$ using the middle-section $x_f$ (Eq. 5–6, p.8). The *rebuilt* matrices ($M_"rebuilt", K_"rebuilt"$) form the framework baseline for this wing preset; the thesis-printed $4 times 4$ matrices (p.24) are solved separately as an arithmetic diagnostic only. Both systems are solved via `scipy.linalg.eigh`, and each mode is classified by its exact bending strain-energy share $U_b / (U_b + U_t)$.

2. *1-D finite-element beam (`beam_fe.py`)*: higher-fidelity converged check for the same 1-D structural idealisation, combining Hermite cubic Euler-Bernoulli bending ($w, w'$) and linear St-Venant torsion ($theta$) along $y in [0, b]$. Element properties follow the section containing the element midpoint, with mesh node counts divisible by 6 so $y = #fmt(sections.at(0).y_end, digits: 1), #fmt(act.y_m, digits: 2), #fmt(sections.at(1).y_end, digits: 1)$ m (thesis p.23) are exact nodes. Per-unit-length inertia parameters are $m = rho_A c$, $S = rho_A integral_0^c (x - x_f) dif x$, and $I_theta = rho_A integral_0^c (x - x_f)^2 dif x$, matching the sign convention $z = w + (x - x_f) theta$. Both consistent mass (primary converged reference, chosen mesh $N = #data.beam_fe.chosen_n_elements$ elements) and lumped nodal mass (with Guyan condensation of massless $w'$ DOFs) are implemented. Clamped boundary conditions ($w = w' = theta = 0$) are enforced at $y = 0$.

3. *MYSTRAN SOL 103 (`mystran_model.py`)*: independent open-source FE cross-check that writes a Nastran bulk-data deck via `pyNastran` using `GRID` points along the $Y$-axis, `CBAR`/`PBAR` elements calibrated to $E I_1 = E I$ and $G J$ with zero transverse shear flexibility, and lumped half-element `CONM2` cards with chordwise offset $X_1 = c/2 - x_f$ and centroidal inertia $I_(22) = m_"half" c^2 / 12$, plus an actuator `CONM2` at $y = #fmt(act.y_m, digits: 2)$ m with offset $X_1 = x_A - x_(f,m)$. Root grid 1 is fixed in `123456`; all other grids constrain DOFs `126` so active DOFs are strictly $T_3$ ($w$), $R_1$ ($w'$), and $R_2$ ($-theta$). Eigenvalues and eigenvectors are parsed from the `.F06` file.

4. *Closed-form uniform checks (`analytical.py`)*: evaluates exact uncoupled ($S = 0$) uniform cantilever bending frequencies $f_n = (beta_n L)^2 / (2 pi L^2) sqrt(E I / m)$ ($beta_n L = 1.8751, 4.6941, 7.8548$) and torsion frequencies $f_n = (2 n - 1)/(4 L) sqrt(G J / I_theta)$ to verify `beam_fe.py`.

= Results

== Cross-method modal comparison

#if legacy_thesis [
  *Reference status:* The thesis Table 5 frequencies (p.13) are rough, plausible reference values—not ground truth—and our models are never tuned to match them. The table below places the RR baseline, Beam FE / MYSTRAN cross-checks, and thesis analytical reference values (with `% diff` only vs the 4-DOF RR analytical reference—not vs thesis MSC Nastran FE, which is listed separately in `results/thesis_nastran_reference.json` without row pairing).
] else [
  *Reference status:* Cross-method rows pair shape-labelled `1st torsion`, `1st bending`, `2nd torsion`, and `2nd bending` modes from the converged beam FE spectrum.
]

#if rr_reb != none and legacy_thesis [
  Eigenvector energy analysis of the rebuilt Rayleigh-Ritz baseline, the converged 1-D Beam FE model, MYSTRAN, and the printed-matrix diagnostic shows that the wing's fundamental mode is *1st torsion* rather than 1st bending, because the torsional rigidity $G J$ (#fmt(sections.at(0).gj, digits: 1)–#fmt(sections.at(1).gj, digits: 1) N m#super[2]/rad, thesis values p.23) is small compared to the bending rigidity $E I$ (#fmt(sections.at(0).ei, digits: 0)–#fmt(sections.at(1).ei, digits: 0) N m#super[2], thesis values p.23). In the rebuilt RR baseline, the four ascending modes are: mode 1 at #fmt(rr_reb.modes.at(0).frequency_hz) Hz (#rr_reb.modes.at(0).mode_label, bending strain energy #fmt(rr_reb.modes.at(0).se_bending_pct, digits: 1)%), mode 2 at #fmt(rr_reb.modes.at(1).frequency_hz) Hz (#rr_reb.modes.at(1).mode_label, #fmt(rr_reb.modes.at(1).se_bending_pct, digits: 1)%), mode 3 at #fmt(rr_reb.modes.at(2).frequency_hz) Hz (#rr_reb.modes.at(2).mode_label, #fmt(rr_reb.modes.at(2).se_bending_pct, digits: 1)%), and mode 4 at #fmt(rr_reb.modes.at(3).frequency_hz) Hz (#rr_reb.modes.at(3).mode_label, #fmt(rr_reb.modes.at(3).se_bending_pct, digits: 1)%). Rayleigh–Ritz modes with kinetic bending share in the 63–68% band (below the 70% `bending` / above the 30% `torsion` cut) are reported as `coupled` while remaining paired by nodal-line / KE fraction rules.
]

#if legacy_thesis [
  Thesis Table 5 (p.13, thesis values) prints the four analytical eigenvalues from highest to lowest frequency with tentative `"possible ..."` descriptions (#fmt(cmp_rows.at(3).thesis_analytical_hz, digits: 1) Hz #cmp_rows.at(3).thesis_analytical_comment, #fmt(cmp_rows.at(2).thesis_analytical_hz, digits: 1) Hz #cmp_rows.at(2).thesis_analytical_comment, #fmt(cmp_rows.at(1).thesis_analytical_hz, digits: 1) Hz #cmp_rows.at(1).thesis_analytical_comment, #fmt(cmp_rows.at(0).thesis_analytical_hz, digits: 1) Hz #cmp_rows.at(0).thesis_analytical_comment). The comparison table lists paired slots (`1st torsion` … `2nd bending`); rows without a mode at ≥70% kinetic bending or torsion share show the coupled KE fraction (`coupled, NN% bending` or torsion) instead of substituting a weaker mode into a bending/torsion label. Thesis Table 5 lists eigenvalues *highest to lowest* with tentative `"possible …"` captions that are often *swapped* versus energy-based `1st torsion` / `1st bending` ordering at similar frequencies (printed-matrix RR diagnostic).
]

#if rr_cmp_skip != none [
  *Rayleigh–Ritz comparison skipped:* #rr_cmp_skip
]

#figure(
  {
    show table: set text(size: 6.6pt)
    set table(inset: (x: 2.3pt, y: 3.5pt))
    table(
      columns: (1.05fr, 0.95fr, 0.95fr, 0.85fr, 2.1fr, 1.0fr, 1.0fr, 1.0fr),
      align: (left, right, right, right, left, right, right, right),
      table.header(
        [*Mode*],
        [*RR baseline (Hz)*],
        [*Beam FE converged (Hz)*],
        [*MYSTRAN (Hz)*],
        [*Thesis analytical ref (Hz, p.13)*],
        [*% diff RR baseline vs thesis analytical*],
        [*RR printed (diagnostic, Hz)*],
        [*% diff RR printed vs thesis analytical*],
      ),
      ..cmp_rows.map(r => (
        r.mode_description,
        fmt(r.rr_rebuilt_hz, digits: 2),
        fmt(r.beam_fe_hz, digits: 2),
        if r.mystran_hz == none { "not run" } else { fmt(r.mystran_hz, digits: 2) },
        if r.thesis_analytical_hz == none { "—" } else {
          fmt(r.thesis_analytical_hz, digits: 1) + " — thesis caption: \"" + r.thesis_analytical_comment + "\""
        },
        if r.diff_rr_rebuilt_vs_thesis_ana_pct == none { "—" } else { fmt_pct(r.diff_rr_rebuilt_vs_thesis_ana_pct, digits: 1) },
        if r.rr_printed_hz == none { "—" } else { fmt(r.rr_printed_hz, digits: 2) },
        if r.diff_rr_printed_vs_thesis_ana_pct == none { "—" } else { fmt_pct(r.diff_rr_printed_vs_thesis_ana_pct, digits: 1) },
      )).flatten(),
    )
  },
  caption: [Modal frequency comparison at chosen mesh $N = #data.beam_fe.chosen_n_elements$. Baseline (`RR rebuilt` from Appendix B, p.23) and higher-fidelity checks (`Beam FE converged`, `MYSTRAN`) appear first. Thesis Table 5 columns (p.13) are rough reference values, not ground truth (`% diff = (model - thesis) / thesis * 100`). `RR printed matrices` (p.24) is an arithmetic diagnostic only.],
)

#figure(
  image("figures/method_comparison.png", width: 96%),
  caption: [Natural frequency comparison: RR baseline, Beam FE / MYSTRAN cross-checks, thesis analytical references (p.13), and `RR printed` diagnostic (p.24). Thesis MSC Nastran FE values are reference-only and not bar-compared here.],
)

== Full converged beam spectrum and mode shapes

Because $G J$ is low relative to $E I$, the continuous beam idealisation has several higher torsional modes lying between 1st bending and 2nd bending. The table below lists the first eight ascending eigenmodes from the consistent and lumped 1-D beam FE models alongside MYSTRAN SOL 103 at $N = #data.beam_fe.chosen_n_elements$.

#figure(
  table(
    columns: (auto, auto, auto, auto, auto, auto, auto, auto),
    align: (center, left, left, right, right, right, right, right),
    table.header(
      [*\#*],
      [*Mode label*],
      [*Character*],
      [*$U_b / U$ (%)*],
      [*FE consistent (Hz)*],
      [*FE lumped (Hz)*],
      [*MYSTRAN (Hz)*],
      [*MYSTRAN vs FE lump*],
    ),
    ..spectrum.map(r => (
      str(r.mode_index),
      r.mode_label,
      r.character,
      fmt(r.se_bending_pct, digits: 1),
      fmt(r.beam_fe_consistent_hz, digits: 2),
      fmt(r.beam_fe_lumped_hz, digits: 2),
      if r.mystran_hz == none { "not run" } else { fmt(r.mystran_hz, digits: 2) },
      if r.mystran_vs_fe_lumped_pct == none { "—" } else { fmt_pct(r.mystran_vs_fe_lumped_pct, digits: 4) },
    )).flatten(),
  ),
  caption: [First eight ascending eigenmodes of the 1-D wing beam model ($N = #data.beam_fe.chosen_n_elements$). Modes 3–6 are higher torsional modes that cannot be represented in the 4-DOF Rayleigh-Ritz basis.],
)

#figure(
  image("figures/mode_shapes_fe.png", width: 96%),
  caption: [Normalized bending $w(y)$ and scaled twist $(c/2) theta(y)$ mode shapes for the four paired modes from the converged consistent-mass Beam FE model ($N = #data.beam_fe.chosen_n_elements$).],
)

#if rr_prt != none [
  #figure(
    image("figures/mode_shapes_rr.png", width: 96%),
    caption: [Overlay of the 4-mode rebuilt Rayleigh-Ritz baseline mode shapes against the converged Beam FE mode shapes. The 2-term polynomial bending basis $(y/b)^2, (y/b)^3$ visibly stiffens 2nd bending.],
  )
]

= How it was validated

== (a) Uniform uncoupled beam against closed-form analytical solutions

With uniform inner-section properties ($E I = #fmt(val.uniform_beam_vs_analytical.parameters.ei_nm2, digits: 0)$ N m#super[2], $G J = #fmt(val.uniform_beam_vs_analytical.parameters.gj_nm2_rad, digits: 1)$ N m#super[2]/rad, $m = #fmt(val.uniform_beam_vs_analytical.parameters.mass_per_length_kg_m, digits: 4)$ kg/m, $I_theta = #fmt(val.uniform_beam_vs_analytical.parameters.i_theta_per_length_kg_m, digits: 6)$ kg m, $S = 0$) at the chosen mesh $N = #val.uniform_beam_vs_analytical.n_elements$, `beam_fe.py` agrees with closed-form Euler-Bernoulli bending and St-Venant torsion frequencies to within #fmt(val.uniform_beam_vs_analytical.max_abs_error_pct_all, digits: 4)% across the first three bending and first three torsion modes (requirement: $< 0.1$%).

#figure(
  table(
    columns: (auto, auto, auto, auto, auto),
    align: (left, center, right, right, right),
    table.header(
      [*Mode family*],
      [*Order*],
      [*Analytical (Hz)*],
      [*Beam FE, $N = #val.uniform_beam_vs_analytical.n_elements$ (Hz)*],
      [*Relative error*],
    ),
    ..val.uniform_beam_vs_analytical.bending.map(r => (
      "Bending",
      r.mode,
      fmt(r.analytical_hz, digits: 4),
      fmt(r.beam_fe_hz, digits: 4),
      fmt_pct(r.rel_error_pct, digits: 4),
    )).flatten(),
    ..val.uniform_beam_vs_analytical.torsion.map(r => (
      "Torsion",
      r.mode,
      fmt(r.analytical_hz, digits: 4),
      fmt(r.beam_fe_hz, digits: 4),
      fmt_pct(r.rel_error_pct, digits: 4),
    )).flatten(),
  ),
  caption: [Uniform uncoupled ($S = 0$) cantilever verification of `beam_fe.py` against `analytical.py` at $N = #val.uniform_beam_vs_analytical.n_elements$.],
)

== (b) Beam FE mesh convergence

Mesh refinement was evaluated for total element counts $N in \{#conv.meshes.map(str).join(", ")\}$ (multiples of 3 so section boundaries at $y = #fmt(sections.at(0).y_end, digits: 1)$ m and $#fmt(sections.at(1).y_end, digits: 1)$ m remain exact nodes). $N = 3$ is omitted because the thesis actuator at $y_A = #fmt(act.y_m, digits: 2)$ m is not a mesh node when the semi-span is split into only three elements. The sweep therefore starts at $N = 6$, which places $y_A$ on a node; dropping the coarsest mesh also flips `all_monotonic` from requiring every paired mode to decrease on every mesh to the weaker `all_monotonic_from_n6` check used in verification. The first four ascending eigenvalues decrease strictly monotonically from $N = 6$ to $N = #conv.finest_n_elements$, consistent with nested Rayleigh-Ritz spaces. For the paired physical modes, `1st torsion`, `1st bending`, and `2nd torsion` are strictly monotonic across the sweep; `2nd bending` stabilizes once $N >= 6$ and then converges strictly monotonically through $N = #conv.finest_n_elements$.

At the chosen mesh $N = #conv.chosen_n_elements$, the maximum relative frequency change relative to the finest mesh $N = #conv.finest_n_elements$ across all four paired modes is #fmt(conv.max_chosen_vs_finest_pct, digits: 4)% (requirement: $< 0.1$%).

#figure(
  table(
    columns: (auto, auto, auto, auto, auto, auto, auto),
    align: (right, right, right, right, right, right, right),
    table.header(
      [*$N$*],
      [*Elem/sec*],
      [*1st T (Hz)*],
      [*1st B (Hz)*],
      [*2nd T (Hz)*],
      [*2nd B (Hz)*],
      [*Max $|Delta f|$ vs $N=#conv.finest_n_elements$*],
    ),
    ..conv.records.map(r => {
      let pct = r.rel_diff_vs_finest_pct
      let max_err = 0.0
      for k in ("1st torsion", "1st bending", "2nd torsion", "2nd bending") {
        if k in pct {
          max_err = calc.max(max_err, calc.abs(pct.at(k)))
        }
      }
      let hz_pair(label) = if label in r.paired_hz { fmt(r.paired_hz.at(label), digits: 3) } else { "—" }
      (
        str(r.n_elements),
        str(r.elements_per_section),
        hz_pair("1st torsion"),
        hz_pair("1st bending"),
        hz_pair("2nd torsion"),
        hz_pair("2nd bending"),
        fmt(max_err, digits: 4) + "%",
      )
    }).flatten(),
  ),
  caption: [Beam FE (consistent mass) mesh convergence across $N = 6$ to $#conv.finest_n_elements$ total elements ($N = 3$ omitted; actuator node constraint).],
)

#figure(
  image("figures/mesh_convergence.png", width: 96%),
  caption: [Beam FE frequency convergence (left) and relative change against the finest mesh $N = #conv.finest_n_elements$ (right), showing all four paired modes below the 0.1% threshold at $N = #conv.chosen_n_elements$.],
)

#if legacy_thesis [
== (c) First-principles explanation of the Rayleigh-Ritz mass-matrix discrepancy

Rebuilding $K$ from Appendix B $E I$ and $G J$ with the thesis Eq. 4–7 assumed modes reproduces every nonzero entry of the thesis-printed matrix $K$ (thesis p.24) *exactly* when rounded to four decimal places after scaling by $10^4$ (matching MATLAB `format short`; unrounded max relative difference on the small torsional block is #fmt(val.rayleigh_ritz_matrices.K_rebuilt_vs_printed.max_rel_diff_nonzero * 100, digits: 2)%, rounded max relative difference #fmt(val.rayleigh_ritz_matrices.K_rebuilt_vs_printed.max_rel_diff_rounded * 100, digits: 4)%). This confirms our assumed-mode definitions, section boundaries, and integration conventions match the thesis exactly.

By contrast, the rebuilt mass matrix $M_"rebuilt"$ differs systematically from the thesis-printed $M_"printed"$ (thesis p.24):
- $M_(11)$ rebuilt is #fmt(m11_bd.total_rebuilt, digits: 4) (#fmt(m11_bd.total_rebuilt, digits: 6)) vs thesis-printed #fmt(m11_bd.printed_p24, digits: 4) (rebuilt is #fmt_pct(m11_bd.rel_diff_rebuilt_vs_printed_pct, digits: 1) higher);
- $M_(33)$ rebuilt is #fmt(m33_bd.total_rebuilt, digits: 4) (#fmt(m33_bd.total_rebuilt, digits: 6)) vs thesis-printed #fmt(m33_bd.printed_p24, digits: 4) (rebuilt is #fmt_pct(m33_bd.rel_diff_rebuilt_vs_printed_pct, digits: 1) higher);
- Maximum entrywise relative difference across $M$ is #fmt(val.rayleigh_ritz_matrices.M_rebuilt_vs_printed.max_rel_diff_nonzero * 100, digits: 1)%. Both $M_"rebuilt"$ and $M_"printed"$ are symmetric positive definite.

From first principles (thesis Eq. 4–6, p.7–8), the first diagonal mass entry $M_(11)$ corresponds to the fundamental bending basis function $phi_1(y) = (y/b)^2$ integrated over the full chord $x in [0, c]$ plus the lumped actuator point mass at $y_A$:
$ M_(11) = c sum_(s in {"inner", "middle", "outer"}) rho_(A,s) integral_(y_(0,s))^(y_(1,s)) (y/b)^4 dif y + m_A (y_A / b)^4. $

Evaluating each term analytically in `rayleigh_ritz.py` (`compute_m11_breakdown`, written to `results/validation.json`) yields the breakdown below:

#figure(
  {
    show table: set text(size: 8.0pt)
    set table(inset: (x: 4pt, y: 3.5pt))
    table(
      columns: (auto, auto, auto, auto, auto, auto),
      align: (left, center, right, right, right, right),
      table.header(
        [*Contribution*],
        [*Span $y$ (m)*],
        [*Mass input*],
        [*Spanwise weight*],
        [*$M_(11)$ term*],
        [*Share*],
      ),
      ..m11_bd.sections.map(s => (
        s.name + " section",
        fmt(s.y_start_m, digits: 1) + "–" + fmt(s.y_end_m, digits: 1),
        [$rho_A =$ #fmt(s.rho_a_kg_m2, digits: 3)~kg/m#super[2]],
        [$integral (y/b)^4 dif y =$ #fmt(s.integral_y_over_b_pow4_m, digits: 6)~m],
        fmt(s.contribution, digits: 6),
        fmt(s.share_of_total_pct, digits: 1) + "%",
      )).flatten(),
      [_Distributed wing subtotal_],
      [#fmt(m11_bd.sections.at(0).y_start_m, digits: 1)–#fmt(m11_bd.span_b_m, digits: 1)],
      [$c =$ #fmt(m11_bd.chord_c_m, digits: 2)~m],
      [—],
      [*#fmt(m11_bd.distributed_subtotal, digits: 6)*],
      [#fmt(m11_bd.distributed_share_of_total_pct, digits: 1)%],
      [Actuator point mass],
      [$y_A =$ #fmt(m11_bd.actuator.y_m, digits: 2)],
      [$m_A =$ #fmt(m11_bd.actuator.mass_kg, digits: 2)~kg],
      [$(y_A / b)^4 =$ #fmt(m11_bd.actuator.y_over_b_pow4, digits: 4)],
      [#fmt(m11_bd.actuator.contribution, digits: 6)],
      [#fmt(m11_bd.actuator.share_of_total_pct, digits: 1)%],
      [*Total rebuilt $M_(11)$ (baseline)*],
      [—],
      [—],
      [—],
      [*#fmt(m11_bd.total_rebuilt, digits: 6)* (#fmt(m11_bd.total_rebuilt, digits: 4))],
      [#fmt(m11_bd.distributed_share_of_total_pct + m11_bd.actuator.share_of_total_pct, digits: 1)%],
      [Thesis printed $M_(11)$ (p.24, diagnostic)],
      [—],
      [—],
      [—],
      [#fmt(m11_bd.printed_p24, digits: 4)],
      [—],
    )
  },
  caption: [Term-by-term breakdown of $M_(11)$ computed in `rayleigh_ritz.py` (`results/validation.json`) from Appendix B inputs (thesis p.23), compared against thesis-printed $M_(11)$ (thesis value, p.24).],
)

Because the bending mode weight $(y/b)^4$ concentrates mass near the wing tip, the outer section accounts for #fmt(m11_bd.sections.at(2).share_of_total_pct, digits: 1)% of $M_(11)$ and the actuator point mass for #fmt(m11_bd.actuator.share_of_total_pct, digits: 1)%, while the inner section contributes only #fmt(m11_bd.sections.at(0).share_of_total_pct, digits: 1)%. The thesis-printed value $M_(11,"printed") = #fmt(m11_bd.printed_p24, digits: 4)$ (thesis p.24) is lower than the rebuilt value $#fmt(m11_bd.total_rebuilt, digits: 4)$ because of the thesis's own miscalculated sectional mass per area $rho_A$ (thesis Discussion, p.17–18).

To test whether the thesis error could be explained by a single uniform scaling factor on the distributed (non-actuator) mass, we compute—strictly as a diagnostic (_implied by the printed matrix, diagnostic only, not used_)—the uniform distributed-mass factor $alpha$ needed to match the printed diagonal entries while keeping the actuator point-mass term fixed:
- *From $M_(11)$*: $alpha_(11) = (M_(11,"printed") - M_(11,"act")) / M_(11,"dist") = (#fmt(m11_bd.printed_p24, digits: 4) - #fmt(m11_bd.actuator.contribution, digits: 6)) / #fmt(m11_bd.distributed_subtotal, digits: 6) = #fmt(rho_diag.m11_implied_factor, digits: 4)$ (#fmt_pct(rho_diag.m11_implied_pct_change, digits: 1) on distributed mass; _implied by the printed matrix, diagnostic only, not used_).
- *From $M_(33)$* (where $M_(33,"rebuilt") = #fmt(m33_bd.distributed_subtotal, digits: 6)$ distributed + $#fmt(m33_bd.actuator.contribution, digits: 6)$ actuator $= #fmt(m33_bd.total_rebuilt, digits: 6)$ vs thesis-printed $#fmt(m33_bd.printed_p24, digits: 4)$, p.24): $alpha_(33) = (M_(33,"printed") - M_(33,"act")) / M_(33,"dist") = #fmt(rho_diag.m33_implied_factor, digits: 4)$ (#fmt_pct(rho_diag.m33_implied_pct_change, digits: 1) on distributed mass; _implied by the printed matrix, diagnostic only, not used_).

These two implied factors *disagree substantially* ($alpha_(11) = #fmt(rho_diag.m11_implied_factor, digits: 4)$ vs $alpha_(33) = #fmt(rho_diag.m33_implied_factor, digits: 4)$, $|alpha_(11) - alpha_(33)| = #fmt(rho_diag.abs_factor_difference, digits: 4)$). Therefore, the thesis mass-matrix discrepancy was *not* a simple uniform scaling of $rho_A$ across all sections: $M_(11)$ weights sections by $c (y/b)^4$ (dominated by the outer section), whereas $M_(33)$ weights sections by $integral_0^c (x - x_f)^2 dif x dot (y/b)^2$ (nearly equal middle and outer shares, and directly sensitive to the chordwise inertia distribution about $x_f$). The original thesis code therefore differed in a section-dependent way and/or in its chordwise rotational inertia calculation. Accordingly, we never back-fit $rho_A$ to match p.24; we retain the Appendix B rebuilt matrix $M_"rebuilt"$ as our baseline.

Finally, solving the thesis-printed 4-digit matrices directly (arithmetic diagnostic) yields #fmt(rr_prt.modes.at(0).frequency_hz, digits: 2), #fmt(rr_prt.modes.at(1).frequency_hz, digits: 2), #fmt(rr_prt.modes.at(2).frequency_hz, digits: 2), and #fmt(rr_prt.modes.at(3).frequency_hz, digits: 2) Hz compared to thesis Table 5 ascending eigenvalues #fmt(cmp_rows.at(0).thesis_analytical_hz, digits: 1), #fmt(cmp_rows.at(1).thesis_analytical_hz, digits: 1), #fmt(cmp_rows.at(2).thesis_analytical_hz, digits: 1), and #fmt(cmp_rows.at(3).thesis_analytical_hz, digits: 1) Hz (thesis p.13); the highest mode shifts by #fmt_pct(cmp_rows.at(3).diff_rr_printed_vs_thesis_ana_pct, digits: 1) because the small diagonal entry $M_(44) = #fmt(rr_prt.M.at(3).at(3), digits: 4)$ makes the highest eigenvalue highly sensitive to 4-decimal printing truncation.
]

== (d) Cross-method checks (MYSTRAN SOL 103 and Rayleigh-Ritz upper bound)

#if mys.status == "ok" [
  MYSTRAN SOL 103 ran cleanly at $N = #mys.n_elements$ elements with zero root displacement (max root DOF $#fmt(mys.root_max_disp, digits: 6)$). Across the first eight modes, MYSTRAN agrees with the lumped-mass 1-D Beam FE solver to within #fmt(val.cross_method.mystran_max_diff_vs_fe_lumped_pct, digits: 5)%, confirming that the stiffness, lumped inertia, static-moment offset, and boundary conditions match identically. Against the consistent-mass Beam FE reference across the four paired modes, MYSTRAN differs by at most #fmt(val.cross_method.mystran_max_diff_vs_fe_consistent_paired_pct, digits: 3)% (well within 1%), with the tiny residual explained strictly by consistent vs lumped mass discretisation.
] else [
  MYSTRAN SOL 103 was not run (`status =` #raw(mys.status): #mys.reason). The deck writer remains verified in the test suite.
]

#let rr_pair_pct(idx) = {
  let row = cmp_rows.at(idx)
  if row.beam_fe_hz == none or row.rr_rebuilt_hz == none { none }
  else { (row.rr_rebuilt_hz / row.beam_fe_hz - 1) * 100 }
}
#if rr_reb != none and cmp_rows.len() >= 4 and cmp_rows.at(1).beam_fe_hz != none and cmp_rows.at(3).beam_fe_hz != none [
  Because the 4-mode Rayleigh-Ritz displacement space is a strict subspace of the continuous 1-D Euler-Bernoulli + St-Venant beam, every rebuilt RR natural frequency must bound the corresponding converged consistent Beam FE frequency from above ($f_"RR" >= f_"FE"$). This upper-bound condition holds for all four paired modes (`rr_upper_bound_all_paired` = #if val.cross_method.rr_upper_bound_all_paired [`true`] else [`false`]): the 2-term bending basis $(y/b)^2, (y/b)^3$ overestimates 1st bending by only #fmt(rr_pair_pct(1), digits: 1)% but stiffens 2nd bending by #fmt(rr_pair_pct(3), digits: 1)%, which is expected for a low-order monomial basis that cannot satisfy zero tip bending moment and shear simultaneously on a mode with an interior inflection node.
]

#if legacy_thesis [
  == (e) Why results do not match the thesis Nastran FE model

  The thesis MSC Nastran FE frequencies in `results/thesis_nastran_reference.json` (e.g. #fmt(th_nastran.entries.at(0).frequency_hz, digits: 1) Hz labeled “#th_nastran.entries.at(0).thesis_label”, Table 5, p.13) come from a #(fe_thesis.total_elements)-element 2-D shell model of skin, spars, and ribs whose spar chordwise positions, rib count and spacing, and component material assignments (aluminium vs polyester) are omitted from the thesis text (p.11–12). That shell model therefore cannot be rebuilt without inventing geometry and materials. Furthermore, the thesis itself reports that its FE torsional modes were poorly captured (p.13) and that the analytical $rho_A$ values were miscalculated (p.17–18), severing consistency between the thesis's own analytical and FE models. Those shell-model values are listed as reference only and are *not* row-paired to our energy-identified 1-D modes (no % diff vs beam FE).
]

= Gaps and assumptions

The following modelling assumptions apply for modal analysis:
#for item in data.assumptions [
  - #item
]

#if legacy_thesis [
  Baseline decision carried forward:
  - *RR baseline for Stages 02–04*: Later stages use the rebuilt Appendix B mass matrix $M_"rebuilt"$ (with converged 1-D Beam FE as a cross-check) as the structural baseline. Thesis-reported aeroelastic and control outputs (e.g., #fmt(th_ref.open_loop_flutter_speed_ms, digits: 1) m/s and #fmt(th_ref.open_loop_flutter_freq_hz, digits: 1) Hz; thesis reference only) serve strictly as a comparison column, while the thesis-printed $M$/$K$ (p.24) is retained only as an arithmetic diagnostic.
]

Remaining open gaps:
- *Unreproducible 3-D shell FE*: because rib layout, spar chordwise stations, and component material assignments are absent from the thesis (p.11–12), 3-D shell validation is not possible from the thesis document alone.
- *Flexural-axis step*: like thesis Eq. 4–7, the 1-D beam treats $w(y)$ as continuous across the small steps in $x_f$ (#fmt(sections.at(0).xf, digits: 3) $->$ #fmt(sections.at(1).xf, digits: 3) $->$ #fmt(sections.at(2).xf, digits: 3) m) at $y = #fmt(sections.at(0).y_end, digits: 1)$ and $#fmt(sections.at(1).y_end, digits: 1)$ m without introducing rigid-link offset transitions.
