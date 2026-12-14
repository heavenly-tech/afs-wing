# Regenerated results and CI drift checks

All **model outputs** shown in README tables, Typst reports, and committed `results/` trees must come from running the pipeline (`make results` / `make all`). Thesis-reported numbers live only in `common/thesis_data.py` and appear in outputs as explicitly labeled **thesis reference** or comparison columns—never as solver inputs or as uncaptioned model results.

## What `make all` runs

1. `pytest` (structure + stage stubs).
2. `make results` — `02-analytical/run.py` (modal pipeline, figures, `results/figure_data/*.json`), `01-structure/run.py` (structure slice), stage `targets.py` writers, `scripts/sync-readme-results.py` (README frequency block).
3. `make pdfs` — Typst reports reading `results/*.json` / `csv()`.
4. `scripts/verify-generated-artifacts.py` — regenerates into a temporary tree and compares to **git HEAD** (not the working tree), so a preceding `make results` cannot mask uncommitted drift.

## Tolerances (`scripts/verify-generated-artifacts.py`)

| Artifact | Policy |
| --- | --- |
| `02-analytical/results/comparison.csv` | Model Hz and **`pct_diff_*` / `diff_*`** columns: **`rtol=1e-6`**, **`atol=1e-9`**. **`thesis_analytical_hz`** (and comment text): **exact** thesis constants only—not derived columns whose names mention thesis. |
| `02-analytical/results/summary.json`, `validation.json`, `convergence.json` | Same split: solver outputs toleranced; `thesis_analytical_hz`, `thesis_reference`, `modal_table5`, printed-matrix thesis literals **exact**. |
| `02-analytical/results/comparison.md` | Main table cells compared **numerically** (`rtol`/`atol` as above); static prose and thesis MSC Nastran reference rows **exact**. |
| `02-analytical/results/thesis_nastran_reference.json` | **Exact** JSON match (thesis FE Table 5 reference only). |
| `02-analytical/results/figure_data/*.json` | **Exact** JSON match (underlying plot series). PNG files under `figures/` are regenerated but **not** byte-compared in CI; drift is caught via `figure_data`. |
| README `<!-- results:frequency-table:* -->` block | **Exact** match to `headline_table()` applied to `comparison.md`. |
| `*/results/targets.json` (stages 03–06) | **Exact** JSON match (deterministic export from `thesis_data` + geometry-derived constants). |
| `01-structure/results/structure_summary.json` | Same numeric rules as `summary.json` slice. |
| MYSTRAN-related fields (path or column name contains `mystran`) | **`MYSTRAN_RTOL=1e-5`** plus an absolute floor: **`MYSTRAN_PCT_ATOL=1e-4`** (percentage points) on `*_pct` / `mystran_vs_fe_*` / `diff_mystran_*`; **`MYSTRAN_HZ_ATOL=1e-6` Hz** on `mystran_hz` and MYSTRAN `values_hz` figure series. |
| Normalized mode-shape samples (`w_normalized`, `theta_normalized` in `figure_data`) | **`COMPUTED_RTOL=1e-6`**, **`COMPUTED_SHAPE_ATOL=1e-4`**. |
| Other computed numerics | **`COMPUTED_RTOL=1e-6`**, **`COMPUTED_ATOL=1e-9`**. |

Constants are defined at the top of `scripts/verify-generated-artifacts.py`. Run `python3 scripts/verify-generated-artifacts.py --audit-tolerances` for every committed leaf with `|value| < 1e-3` and its tolerance class.

## Local workflow

```bash
make results          # refresh results/, figures/, README table
make verify-artifacts # drift check only
make all              # test + results + pdfs + verify
```

If `verify-generated-artifacts` fails, commit the updated `results/`, `figure_data/`, figures, and README block produced by `make results`—do not hand-edit numbers.