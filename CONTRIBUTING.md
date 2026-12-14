# Contributing to afs-wing

Thank you for extending this **open aeroservoelastic framework**. The goal is **visible, reproducible, and explained** work: parametric wing configs, traceable numbers, and primary sources in `common/refs.bib`. The Bristol thesis case (*Active Flutter Suppression of a Cantilever Wing*, Andalaft 2017, Bristol MEng; BibTeX key `andalaft2017afs` in `common/refs.bib`) is one validation preset—not the definition of the project.

## Before you start

1. Read [`README.md`](README.md) and [`common/refs.bib`](common/refs.bib). **Do not invent citations** — verify DOIs/URLs or list omissions in your PR.
2. Run the pinned environment (see README *Reproducible environment*): `docker build -t afs-wing:dev . && docker run --rm -v "$PWD":/app -w /app afs-wing:dev make all`, or local `make all` with the same scripts.
3. Stage 1 only claims **structure-modal** as reproduced; other stages stay *planned* until solvers and validation exist.

## Adding a wing preset (PR 1b+)

The parametric wing configuration will live under `wings/*.yaml` (planned PR **1b**). Until then:

- Put new geometry only in a **named preset file** (do not hard-code thesis numbers as targets).
- Reference thesis inputs via `common/thesis_data.py` or the preset YAML, with **page/table tags** in comments.
- Add a short subsection to the relevant `report.typ` and cite `@andalaft2017afs` plus any new primary source in `common/refs.bib`.

## Adding a validation case

1. Place code under the component folder (`01-structure`, `02-analytical`, …).
2. Add **pytest** with explicit tolerances (documented in the test docstring and README *Build* section).
3. Write outputs to `results/*.json` (and `comparison.md` if modal frequencies).
4. Update `report.typ`: physics, assumptions, derivation, `@cite` references, comparison column vs thesis **without tuning**.
5. Run `make results` so `scripts/sync-readme-results.py` refreshes the README frequency block when applicable.

## Adding a controller design

1. Work in `05-control/` (plant from `M_rebuilt` baseline in `02-analytical`).
2. Fill one row of the README control matrix (*Margin vs speed*, *Gust response*).
3. Cite control texts in `common/refs.bib` (e.g. `@skogestad2005multivariable`, `@zhou1996robust`) and add a `targets.json` or results JSON.
4. Tests: at minimum smoke import/synthesis; document stability margins and gust metrics in `results/`.

## Pull request checklist

- [ ] `make test` green; tolerances unchanged or justified in PR text.
- [ ] `make results` and `make pdfs` (or CI equivalent).
- [ ] New thesis/reference values labelled **comparison only**; RR baseline untouched.
- [ ] `common/refs.bib` updated for any new primary source (verified DOI/URL).
- [ ] No secrets, private hostnames, or thesis PDF binaries committed.
- [ ] PR description cites equation/page/table provenance for new numbers.

## Citing sources in a PR

Use the form: *value* (source eq./table/page, comparison only if thesis). Example: open-loop flutter speed from `common/thesis_data.py` with thesis page refs (@andalaft2017afs; not tuned).

Bibliography entries live in **`common/refs.bib`**; Typst reports use `@key` and share the template bibliography in [`common/report-template.typ`](common/report-template.typ).