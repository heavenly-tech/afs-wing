# Regenerated results and CI drift checks

All **model outputs** shown in README tables, Typst reports, and committed `results/` trees must come from running the pipeline (`make results` / `make all`). Thesis-reported numbers live only in `common/thesis_data.py` and appear in outputs as explicitly labeled **thesis reference** or comparison columns—never as solver inputs or as uncaptioned model results.

## Woodpecker image publish (GHCR)

Kaniko per-arch builds and the crane manifest merge (`.woodpecker/image-build-*.yaml`, `.woodpecker/image.yaml`) run on **tag events only**. Woodpecker 3.x rejects an entire push/PR/manual pipeline at compile time if any matched workflow references a missing `from_secret`; `ghcr_push_token` is not in the repo yet, so image workflows must not match `push` to `main` or `manual` until that secret exists. After adding `ghcr_push_token`, restore main-push `when` clauses on those three files (see comments in the YAML). Full CI layout: [README Build and CI](../README.md#build-and-ci).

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

Default verify **`MYSTRAN_HZ_ATOL=3×10⁻⁴` Hz** (Kepler decision): measured cross-arch spread `1.77×10⁻⁴` leaves only ~13% margin under `2×10⁻⁴`; `3×10⁻⁴` still catches a **0.001 Hz** MYSTRAN shift. **`MYSTRAN_RTOL` remains `1e-6`.** Worst-case **`rel_diff` spread** on MYSTRAN Hz leaves (arm64 regen vs x86_64 HEAD): **`2.812624×10⁻⁶`**. Store MYSTRAN Hz in JSON with **full parser precision** (≥6 significant figures; do not round to 5 decimals in `summary.json` / `figure_data`).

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
| MYSTRAN | `1e-6` | **`1e-3`** (0.001 pp) |

`rtol` on metrics is still `rtol_base`; the absolute floor absorbs near-zero relative-error values and cross-architecture drift on differenced quantities.

| Class | `rtol` | `atol` | Applies to |
| --- | ---: | ---: | --- |
| **Derived metrics** (`*_pct`, `rel_error`, `diff_*`, `*_vs_*`) | `1e-5` | see §Derived metrics | Percent / error / difference leaves on computed inputs; MYSTRAN-named paths use the MYSTRAN class when the leaf is an Hz comparison. |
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

Boundary: `kw = ks = k`, `kt = 1` N·m/rad on the thesis preset sections, consistent mass. Springs above **`STIFF_SPRING_CLAMP_RATIO = 1e8`** times the local cantilever scale (`12 EI/le³`, `4 EI/le`, `GJ/le` at the root element) are treated as clamped with a logged warning (`01-structure/src/structure/beam_fe.py`). **Independent reference:** `01-structure/src/structure/independent_spring_reference.py` assembles the same cantilever FE and adds unclamped diagonal springs at 50-digit precision (`mpmath`, Cholesky reduction of `M`, no imports from `beam_fe`). Production `solve_beam_fe` uses Cholesky reduction plus inverse iteration (`_generalized_eigh`); at `n_elements = 12` it must match the independent reference to **`rel ≤ 1e-4`** across ratios `1e2` … `1e12` and **`10**7.9`** (~`7.94×10^7`). Stiff-spring plateaus near **~1.367827 Hz**.

<!-- spring-sweep-begin -->
| `k / k_w,ref` | Independent ref modes 1–4 @ n=12 (Hz) | `beam_fe` modes 1–4 @ n=12 (Hz) | `beam_fe` modes 1–4 @ n=96 (Hz) |
| --- | --- | --- | --- |
| `100` | 1.367827 / 36.526702 / 56.850857 / 71.422128 | 1.367827 / 36.526702 / 56.850857 / 71.422128 | 1.367824 / 36.508605 / 56.676060 / 71.115175 |
| `1000` | 1.367827 / 36.526848 / 56.850953 / 71.422130 | 1.367827 / 36.526848 / 56.850953 / 71.422130 | 1.367824 / 36.508751 / 56.676156 / 71.115177 |
| `10000` | 1.367827 / 36.526862 / 56.850962 / 71.422131 | 1.367827 / 36.526862 / 56.850962 / 71.422131 | 1.367824 / 36.508765 / 56.676165 / 71.115177 |
| `100000` | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367824 / 36.508767 / 56.676166 / 71.115177 |
| `1e+06` | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367824 / 36.508767 / 56.676166 / 71.115178 |
| `1e+07` | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367824 / 36.508767 / 56.676166 / 71.115177 |
| `10^7.9` (~`7.94×10^7`) | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367824 / 36.508767 / 56.676166 / 71.115177 |
| `1e+08` | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367824 / 36.508767 / 56.676166 / 71.115178 |
| `1e+09` | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367824 / 36.508767 / 56.676166 / 71.115178 |
| `1e+10` | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367824 / 36.508767 / 56.676166 / 71.115178 |
| `1e+11` | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367824 / 36.508767 / 56.676166 / 71.115178 |
| `1e+12` | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367827 / 36.526864 / 56.850963 / 71.422131 | 1.367824 / 36.508767 / 56.676166 / 71.115178 |
<!-- spring-sweep-end -->

Table regenerated by `scripts/generate-spring-sweep-doc.py` during `make results`.

## Local workflow

```bash
make results          # refresh results/, figures/, README table
make verify-artifacts # drift check only
make all              # test + results + pdfs + verify
```

If `verify-generated-artifacts` fails, commit the updated `results/`, `figure_data/`, figures, and README block produced by `make results`—do not hand-edit numbers.