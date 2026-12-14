#import "/common/report-template.typ": report, fmt, fmt_pct

#let data = json("results/structure_summary.json")
#let th_nastran = json("../02-analytical/results/thesis_nastran_reference.json")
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

= Frequencies (computed models)

#figure(
  table(
    columns: (auto, auto, auto),
    align: (left, right, right),
    table.header(
      [*Mode*],
      [*Beam FE (Hz)*],
      [*MYSTRAN (Hz)*],
    ),
    ..cmp.map(r => (
      r.mode_description,
      fmt(r.beam_fe_hz, digits: 2),
      if r.mystran_hz == none { "not run" } else { fmt(r.mystran_hz, digits: 2) },
    )).flatten(),
  ),
  caption: [Structural branch frequencies from the pipeline (generated JSON).],
)

= Thesis MSC Nastran FE (Table 5, p.13 — reference only)

#figure(
  table(
    columns: (auto, auto, auto),
    align: (left, right, left),
    table.header(
      [*Thesis Table 5 label*],
      [*Frequency (Hz)*],
      [*Note*],
    ),
    ..th_nastran.entries.map(e => (
      e.thesis_label,
      fmt(e.frequency_hz, digits: 1),
      if e.comment == "" { "—" } else { e.comment },
    )).flatten(),
  ),
  caption: [Thesis shell-model frequencies are *not* paired to energy-identified 1-D modes; reference column only.],
)

= MYSTRAN

Solver status in pipeline output: *#mys.status* (#mys.reason). CI builds MYSTRAN 19.0.0 and runs the full pytest suite including `test_mystran_matches_beam_fe_lumped_within_2_pct`.