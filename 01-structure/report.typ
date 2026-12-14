#import "/common/report-template.typ": report, fmt, fmt_pct

#let data = json("results/structure_summary.json")
#let geom = data.inputs.geometry
#let mys = data.mystran
#let cmp = data.comparison_table

#show: report.with(
  title: "Coupled beam finite elements and MYSTRAN modal analysis",
  subtitle: "Converged 1-D bending–torsion beam and open-source Nastran-compatible cross-check",
  stage: "Finite-element modal analysis",
)

= Purpose

This report documents the **finite-element modal** branch of afs-wing: the converged 1-D coupled bending–torsion beam model and MYSTRAN SOL 103 cross-check @mystran2024solver. A planned solid-FE cross-check uses CalculiX @calculix2024solver on meshes from wing CAD. The Rayleigh–Ritz reduced-order model and full validation narrative are in `02-analytical/report.pdf`. The current wing preset uses the Bristol validation case @andalaft2017afs (Table 5, p.13 — comparison only).

Values are loaded from `results/structure_summary.json` (from `01-structure/run.py` after `02-analytical/run.py`).

= Frequencies vs thesis (comparison columns)

#figure(
  table(
    columns: (auto, auto, auto, auto),
    align: (left, right, right, right),
    table.header(
      [*Mode*],
      [*Beam FE (Hz)*],
      [*MYSTRAN (Hz)*],
      [*Thesis FE Nastran (Hz, p.13)*],
    ),
    ..cmp.map(r => (
      r.mode_description,
      fmt(r.beam_fe_hz, digits: 2),
      if r.mystran_hz == none { "not run" } else { fmt(r.mystran_hz, digits: 2) },
      fmt(r.thesis_fe_hz, digits: 1),
    )).flatten(),
  ),
  caption: [Structural branch frequencies. Thesis values are rough reference numbers only.],
)

= MYSTRAN

Solver status in pipeline output: *#mys.status* (#mys.reason). CI builds MYSTRAN 19.0.0 and runs the full pytest suite including `test_mystran_matches_beam_fe_lumped_within_2_pct`.