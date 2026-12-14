#import "/common/report-template.typ": report, fmt, fmt_pct

#let data = json("results/structure_summary.json")
#let geom = data.inputs.geometry
#let mys = data.mystran
#let cmp = data.comparison_table

#show: report.with(
  title: "01-structure: 1-D Beam FE and MYSTRAN SOL 103",
  subtitle: "Converged cantilever beam model and open-source Nastran-compatible cross-check",
  stage: "01-structure",
)

= Purpose

This report documents the **structural finite-element** branch of Stage 1: the converged 1-D coupled bending–torsion beam model and MYSTRAN SOL 103 modal cross-check @mystran2024solver. A planned solid-FE cross-check uses CalculiX @calculix2024solver on meshes from `00-cad`. The 4-mode Rayleigh–Ritz baseline (`M_rebuilt`) and full validation narrative live in `02-analytical/report.pdf`. Thesis geometry and comparison frequencies cite @andalaft2017afs (Table 5, p.13).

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