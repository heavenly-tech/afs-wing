# Wing and model inputs (provenance)

Canonical Python definitions: [`common/thesis_data.py`](../common/thesis_data.py). Bibliography keys: [`common/refs.bib`](../common/refs.bib) (`@andalaft2017afs` = Andalaft 2017 thesis PDF). Page numbers below are **thesis PDF page numbers** (“thesis p.N”).

Thesis PDF values are acceptable **inputs** when no other source exists. Thesis-reported **results** are never inputs to solvers; they appear only as labeled comparison columns (see `thesis_reference` in generated JSON).

## PR #1 scope vs PR #2 (geometry-derived inputs)

**This repo (PR #1)** uses the thesis **Appendix B** section table ($EI$, $GJ$, $x_f$, $\rho_A$) and actuator point mass as structural inputs. The area density $\rho_A$ is **known to be inconsistent** with the thesis-printed mass matrix (p.24); modal work here checks **method agreement on those stated inputs**, not independent physical validation.

**PR #2 (planned)** will derive section $EI$, $GJ$, $\rho_A$, and shear-centre offset from **CAD geometry and materials** (build123d plus a 1-D section solver, cross-checked with CalculiX solid FE). Thesis Appendix B values remain **reference only** for comparison.

## Wing geometry

| Quantity | Value | Units | Provenance |
| --- | ---: | --- | --- |
| Semi-span `b` | 1.5 | m | Thesis p.10, p.23; `WING_GEOMETRY` |
| Chord `c` | 0.50 | m | Thesis p.10, p.23 |
| Airfoil | NACA 0020 | — | Thesis p.10 |
| Wind tunnel (context) | 5×7 | ft | Thesis p.10 (not modelled) |
| Aerodynamic centre from LE `x_ac` | 0.125 | m | Thesis p.23 |
| Control surface root `y_sr` | 0.50 | m | Thesis p.11, p.23 |
| Control surface tip `y_st` | 1.00 | m | Thesis p.11, p.23 |
| Control surface LE `x_s` | 0.35 | m | Thesis p.11, p.23 |
| Control surface chord fraction `g` | 0.30 | — | Thesis p.11, p.23 |

## Spanwise sections (Eq. 6, Appendix B)

Piecewise-constant on `y ∈ [0,0.5)`, `[0.5,1.0)`, `[1.0,1.5]` m (thesis p.8 Eq. 6; property table thesis p.23).

| Section | `y` span (m) | `EI` (N·m²) | `GJ` (N·m²/rad) | `x_f` (m) | `ρ_A` (kg/m²) |
| --- | --- | ---: | ---: | ---: | ---: |
| inner | 0.0–0.5 | 4245 | 79.5 | 0.149 | 0.256 |
| middle | 0.5–1.0 | 4870 | 116.8 | 0.184 | 0.716 |
| outer | 1.0–1.5 | 4473 | 103.9 | 0.171 | 0.270 |

`ρ_A` is mass per unit span integrated over full chord `[0,c]`; control surface is **massless** in the structural model (thesis p.8).

## Actuator point mass

| Quantity | Value | Units | Provenance |
| --- | ---: | --- | --- |
| Mass `m_A` | 0.38 | kg | Thesis p.23 (Table 4 p.12: 0.380 kg incl. stacks) |
| Position `(x_A, y_A)` | (0.30, 0.75) | m | Thesis p.23 (middle section, `x_f,m = 0.184` m) |

## Rayleigh–Ritz assumed modes

Two-term bending basis `(y/b)²`, `(y/b)³` and two-term torsion `(y/b)`, `(y/b)²`; clamped root `w = w' = θ = 0` (thesis Eq. 4–7, p.7–8). Stiffness `K` rebuilt from section `EI`, `GJ` (Appendix B); mass `M` rebuilt from `ρ_A`, chord `c`, and actuator mass (Appendix B integration).

## Printed 4×4 matrices (diagnostic only)

Thesis-printed `M`, structural `K` (×10⁴ scaling), and aero coefficient blocks at thesis p.24 in `PRINTED_MATRICES`. Used only for **arithmetic diagnostic** solves and matrix-difference checks—not as the structural baseline (`M_rebuilt` / Appendix B).

## Beam FE / MYSTRAN mesh

| Setting | Value | Provenance |
| --- | --- | --- |
| Production mesh `N` | 96 elements | Derived: multiples of 3 for section nodes; convergence study in pipeline |
| Finest reference `N` | 192 | Same |
| Element type | Euler–Bernoulli bending + St–Venant torsion | Standard 1-D ASE idealisation; MYSTRAN CBAR deck in `01-structure/src/structure/mystran_model.py` |
| Root BC | `w = w' = θ = 0` | Cantilever |

MYSTRAN executable: built via `scripts/ensure-mystran.sh` (open-source MYSTRAN, not thesis input).

### MYSTRAN artifact drift (verify, not beam FE cross-check)

Woodpecker CI exports `AFS_WING_VERIFY_MYSTRAN_RTOL=1e-6` and `AFS_WING_VERIFY_MYSTRAN_HZ_ATOL=3e-4` (default in `scripts/verify-generated-artifacts.py`; see cross-arch spread in [`docs/REPRODUCIBILITY.md`](REPRODUCIBILITY.md)). `scripts/measure-mystran-verify-drift.py` compares **16** regenerated vs git-HEAD `mystran_hz` leaves after `make all`; cite the **`max_abs_hz`** line from CI at the **current git HEAD**. See [`docs/REPRODUCIBILITY.md`](REPRODUCIBILITY.md).

### Modal pairing, RR skip, and root springs

- **Shape labels (KE strict):** Modes are relabelled in ascending frequency using kinetic-energy (KE) shares only: ≥70% KE bending → `Nth bending`, ≥70% KE torsion → `Nth torsion`, otherwise `coupled_N`. Comparison slots (`1st torsion` … `2nd bending`) map to those labels when identifiable; strong coupling yields `coupled, X% bending` display text with no silent row drop (`common/mode_labeling.py`). Thesis numbers never override computed labels.
- **RR comparison skip:** `summary.json` → `rayleigh_ritz.comparison_skipped_reason` when the comparison table omits RR (`root_springs`, or `point_masses`); the Typst report prints the same string (wording matches `modal_pipeline.py`). `rebuilt` is `null` only when RR cannot run (springs).
- **MAC fallback:** Label-first RR pairing; if the label is absent, MAC pairing requires `MAC_PAIR_MIN = 0.8` (`common/mode_labeling.py`, exported for docs/tests). Printed-matrix RR modes on the thesis preset can show **63–68% KE bending** (coupled character) while still pairing by label when `emit_rr_printed_matrix_diagnostics` is enabled.
- **Stiff root springs:** `STIFF_SPRING_CLAMP_RATIO = 1e8` times local beam scales (`12 EI/le³`, `4 EI/le`, `GJ/le`) treats a DOF as clamped. Stiff-but-physical ratios use a diagonal-equilibrated generalized eigen solve on the full root-spring pencil (`structure/beam_fe.py`).
- **RR `character`:** Kinetic bending share between 30% and 70% is reported as `coupled` (e.g. ~63–68% on some thesis RR modes) while remaining in the paired comparison.

## Uniform-beam validation parameters

Inner-section `EI`, `GJ`, `ρ_A`, and `c` substituted uniformly for code verification; frequencies from closed-form Euler–Bernoulli / St–Venant formulas (`02-analytical/src/analytical/analytical.py`). Not the Bristol wing case.

## Stage 02+ planning inputs (not yet simulated)

Quasi-steady aero (`ρ = 1.225` kg/m³, strip theory): thesis p.8 Eq. 9–10, p.23 — `STAGE02_AERO_TARGETS`.

Actuator Table 3–4 (stroke, horn geometry, stack mass): thesis p.11–12 — `STAGE05_ACTUATOR_TARGETS`. Tabulated `δ_max = ±20°` vs `δ = arctan(a_t/b_t)` computed baseline documented in generated `06-actuator/results/targets.json`.

## Thesis reference outputs (comparison only, not inputs)

Modal Table 5 (p.13), open-loop flutter speed/frequency (p.1, p.10, p.17), and related control benchmarks: `THESIS_MODAL_TABLE5`, `STAGE03_FLUTTER_TARGETS`, etc. Exported to comparison tables and `thesis_reference` JSON fields only.

## 3-D Nastran FE metadata (unreproduced)

Element counts and materials in `THESIS_FE_MODEL_SUMMARY` (thesis Tables 1–2, p.11–12). Rib spacing, spar chordwise positions, and per-part material assignments are **not** in the thesis; 3-D shell replication is out of scope.