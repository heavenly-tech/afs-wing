# Regenerated results and CI drift checks

All **model outputs** shown in README tables, Typst reports, and committed `results/` trees must come from running the pipeline (`make results` / `make all`). Thesis-reported numbers live only in `common/thesis_data.py` and appear in outputs as explicitly labeled **thesis reference** or comparison columns—never as solver inputs or as uncaptioned model results.

## What `make all` runs

1. `pytest` (structure + stage stubs).
2. `make results` — `02-analytical/run.py` (modal pipeline, figures, `results/figure_data/*.json`), `01-structure/run.py` (structure slice), stage `targets.py` writers, `scripts/sync-readme-results.py` (README frequency block).
3. `make pdfs` — Typst reports reading `results/*.json` / `csv()`.
4. `scripts/verify-generated-artifacts.py` — regenerates into a temporary tree and compares to **git HEAD** (not the working tree), so a preceding `make results` cannot mask uncommitted drift.

## Mismatch reporting

`verify-generated-artifacts` **collects every mismatch** across artifacts (numeric and text), prints path, committed vs regenerated values, tolerance class, `abs_diff` / `rel_diff`, then exits non-zero once. It does not stop at the first failure.

## Tolerances (`scripts/verify-generated-artifacts.py`)

Constants at the top of `scripts/verify-generated-artifacts.py`:

| Class | `rtol` | `atol` | Applies to |
| --- | ---: | ---: | --- |
| **Computed physical** | `1e-5` | `1e-9` | Hz, masses, stiffness, solver scalars (not derived metrics). |
| **MYSTRAN physical** | `1e-6` | `3e-4` Hz default (`AFS_WING_VERIFY_MYSTRAN_HZ_ATOL`) | Every regenerated-vs-**git HEAD** `mystran_hz` leaf **and** `figure_data/method_comparison.json` → `series[name∋MYSTRAN].values_hz[]` (same classes as verify). Woodpecker runs `scripts/measure-mystran-verify-drift.py` after `make all` and prints `max_abs_hz` on the **current machine**. |

### MYSTRAN cross-architecture spread (committed vs regen)

Pytest and beam/RR code are portable; **MYSTRAN SOL 103** Hz leaves can differ slightly by CPU architecture because the committed baseline was regenerated on **linux/x86_64** while Woodpecker CI runs on **linux/arm64** (macmini).

Measurement **git HEAD** when spread was recorded: `1ac1dd92687cbacf7cb191cf2ebecd5714fb329dcb84c6f0a99ab9eb2703afd0` (Woodpecker pipelines [#116](https://ci.heavenly.cl/repos/12/pipeline/116/1) / [#117](https://ci.heavenly.cl/repos/12/pipeline/117/1)).

| CI pipeline | Machine | Worst leaf | Committed (HEAD) | Regenerated (CI) | `abs_diff` (Hz) |
| --- | --- | --- | --- | --- | --- |
| #116 / #117 | linux/arm64 | `figure_data/method_comparison.json` `series[2].values_hz[2]` (paired 2nd torsion) | x86_64 commit `62.77366` | arm64 regen `62.77348344132008` | **`1.765587×10⁻⁴`** |

**Same-architecture drift:** after `make all` on **x86_64**, `scripts/measure-mystran-verify-drift.py` reports **`max_abs_hz=0`** across all **16** MYSTRAN Hz leaves (`12` in `summary.json`, `4` in `figure_data/method_comparison.json`; see `scripts/mystran_verify_leaves.py`). One committed baseline; no per-arch pinning.

Default verify **`MYSTRAN_HZ_ATOL=3×10⁻⁴` Hz** (Kepler decision): measured cross-arch spread `1.77×10⁻⁴` leaves only ~13% margin under `2×10⁻⁴`; `3×10⁻⁴` still catches a **0.001 Hz** MYSTRAN shift. **`MYSTRAN_RTOL` remains `1e-6`.** Store MYSTRAN Hz in JSON with **full parser precision** (≥6 significant figures; do not round to 5 decimals in `summary.json` / `figure_data`).

### Verify pass rule (physical Hz)

For each compared float, `verify-generated-artifacts.py` accepts a pair when **either**:

```text
|committed − regenerated| ≤ atol
```

**or**

```text
|committed − regenerated| / max(|committed|, |regenerated|) ≤ rtol
```

(`atol` and `rtol` are not added; passing on relative error alone is allowed even when `abs_diff` exceeds `atol`.)

### Which MYSTRAN Hz rows verify compares

- `02-analytical/results/comparison.md` — per paired mode, the **MYSTRAN (Hz)** column (`mystran_hz`), committed table vs a clean regen.
- `02-analytical/results/comparison.csv` — same `mystran_hz` column.
- `02-analytical/results/summary.json` — `comparison[]` / spectrum rows with `mystran_hz`, plus MYSTRAN entries in `figure_data` series named with `mystran`.
- README frequency block — `mystran_hz` cells parsed with the same class.

### Derived metrics (error propagation, one rule)

Any JSON/CSV leaf matching **metric type** (not a per-path list) uses an absolute floor in **percentage points** (pp):

- Any **dot segment** in the JSON path matches: suffix `_pct`, infix `_pct_`, `rel_error`, `rel_diff`, prefix `pct_diff_` / `diff_`, or `_vs_` together with `pct` / `diff` / `rel` in the same segment (not bare section names like `uniform_beam_vs_analytical`). Nested mode rows such as `chosen_vs_finest_pct.1st torsion` inherit the parent segment’s metric class.

Input class sets `rtol_base` (`COMPUTED_RTOL` or `MYSTRAN_RTOL`). With **`METRIC_SAFETY = 5`**:

```text
atol_pp = 100 × 2 × rtol_base × METRIC_SAFETY
```

| Input class | `rtol_base` | `atol_pp` (pp) |
| --- | ---: | ---: |
| Computed | `1e-5` | **`1e-2`** (0.01 pp) |
| MYSTRAN | `1e-5` | **`1e-2`** (0.01 pp) |

`rtol` on metrics is still `rtol_base`; the absolute floor absorbs near-zero relative-error values and cross-architecture drift on differenced quantities.

| **Derived metrics** (`*_pct`, `rel_error`, `diff_*`, `*_vs_*`) | `1e-5` | see §Derived metrics | Percent / error / difference leaves on computed inputs; same rule when the JSON path names `mystran`. |
| **Normalized shapes** | `1e-5` | `1e-5` | Any `*_normalized` mode-shape ordinate in `figure_data` (e.g. `w_normalized`, `theta_normalized`, `twist_c_half_normalized`). |
| **Thesis literals** | `0` | `0` | `thesis_analytical_hz`, `thesis_reference`, `modal_table5`, etc. (exact). |

### Artifacts

| Artifact | Policy |
| --- | --- |
| `02-analytical/results/comparison.csv` | Numeric columns per rules above; comment strings exact. |
| `02-analytical/results/summary.json`, `validation.json`, `convergence.json` | Thesis literals exact; numerics toleranced. |
| `02-analytical/results/comparison.md` | Main table cells compared numerically; static prose exact. |
| `02-analytical/results/thesis_nastran_reference.json` | **Exact** JSON match. |
| `02-analytical/results/figure_data/*.json` | Numeric compare via rules above. |
| README `<!-- results:frequency-table:* -->` block | **Exact** match to `headline_table()` from `comparison.md` at HEAD. |
| `*/results/targets.json` (stages 03–06) | **Exact** JSON match. |
| `01-structure/results/structure_summary.json` | Same numeric rules as analytical summaries. |

Run `python3 scripts/verify-generated-artifacts.py --audit-tolerances` for every committed leaf with `|value| < 1e-3` and its tolerance class.

### Self-check (`--self-check`)

Before push, CI maintainers can run:

```bash
python3 scripts/verify-generated-artifacts.py --self-check
```

1. **Noise** — git HEAD vs fresh regeneration with **relative noise up to `5e-6`** on toleranced floats (metrics use full `5e-6`; physical leaves use `min(5e-6, rtol_base)` so HEAD-vs-regen stays within physical `rtol`). Must **PASS** (no field tighter than needed).
2. **Real perturbation** — committed `comparison.csv` with `rr_baseline_hz` shifted by **+0.5 Hz** vs clean regen must **FAIL**.

## Root spring stiffness sweep (beam FE)

Boundary: `kw = ks = k`, `kt = 1` N·m/rad on the thesis preset, `n_elements = 96`, consistent mass. Springs above **`STIFF_SPRING_CLAMP_RATIO = 1e8`** times the local cantilever scale (`12 EI/le³`, `4 EI/le`, `GJ/le` at the root element) are treated as clamped with a logged warning (`01-structure/src/structure/beam_fe.py`). Independent check: **50-digit mpmath Rayleigh quotient** on the plain `scipy.linalg.eigh` mode shape (`structure/spring_mpmath_reference.py`) — agrees with `solve_beam_fe` within **0.02 Hz** once bending DOFs are clamped (≈**1.368 Hz** torsion-dominated plateau).

| `k / k_w,ref` | 1st mode `beam_fe` (Hz) | mpmath ref (Hz) |
| --- | ---: | ---: |
| `1e2` | 1.9160 | 29.1462 |
| `1e3` | 35.7141 | 44.6264 |
| `1e4` | 1.3669 | 1.3678 |
| `1e5` | 1.3697 | 1.3678 |
| `1e6` | 1.4801 | 1.3684 |
| `1e7` | 28.9243 | 28.9203 |
| `1e7.9` (`1.9e7`) | 28.9242 | 28.9202 |
| `1e8` – `1e12` | 1.3679 | 1.3678 |

Ill-conditioned intermediate ratios can excite spurious GEP modes in the plain-eigh reference; the production solver uses diagonal equilibration and SVD fallback (`_generalized_eigh`).

## Local workflow

```bash
make results          # refresh results/, figures/, README table
make verify-artifacts # drift check only
make all              # test + results + pdfs + verify
```

If `verify-generated-artifacts` fails, commit the updated `results/`, `figure_data/`, figures, and README block produced by `make results`—do not hand-edit numbers.