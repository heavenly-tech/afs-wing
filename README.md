# afs-wing

**afs-wing** is an open, parametric **aeroservoelastic** framework for **cantilever-wing flutter suppression**. You supply a wing configuration; the pipeline produces structural modes, unsteady aerodynamic operators, the flutter boundary, and a **comparison of controller designs** under actuator limits—with generated JSON/CSV results, pytest tolerances, and Typst reports. Everything is meant to be **reproducible** (pinned Docker/CI, `make all`).

Implemented today: **modal analysis** (Rayleigh–Ritz, 1-D coupled beam FE, MYSTRAN SOL 103). Planned next: quasi-steady and unsteady aero kernels, $V$–$g$ flutter solvers, multi-controller synthesis, and piezo actuator limits—driven by the same wing configs and reports.

## Validation cases

| Case | Config | Modal | Aero / flutter | Control | Notes |
| --- | --- | --- | --- | --- | --- |
| Bristol AFS cantilever wing | [`wings/thesis.yaml`](wings/thesis.yaml) | **Implemented** | Planned | Planned | Legacy YAML preset reproducing committed modal results; thesis numbers are **rough references**, not ground truth |
| Goland uniform wing | `wings/goland.yaml` (planned) | Planned | Planned | — | Benchmark Goland (1945) |
| (add benchmarks) | `wings/*.yaml` | — | — | — | See [`CONTRIBUTING.md`](CONTRIBUTING.md) |

Policy for all cases: build from stated physics; **never tune** to match literature or thesis outputs. Published values appear only as **comparison columns**.

## Headline results (Bristol case, modal analysis — generated)

<!-- results:frequency-table:start -->

| Mode | RR baseline (Hz) | Beam FE (Hz) | MYSTRAN (Hz) | Thesis analytical ref (Hz) | % diff vs thesis |
| --- | ---: | ---: | ---: | --- | ---: |
| 1st torsion | 15.38 | 14.98 | 14.98 | 16.9 — thesis Table 5 caption: "possible 1st bending" (not energy-based mode ID) | -9.0% |
| 1st bending: coupled, 62.3% bending | 43.59 | 42.53 | 42.53 | 49.7 — thesis Table 5 caption: "possible 1st torsion" (not energy-based mode ID) | -12.3% |
| 2nd torsion | 80.08 | 62.79 | 62.77 | 79.2 — thesis Table 5 caption: "possible 2nd bending" (not energy-based mode ID) | +1.1% |
| 2nd bending: coupled, 50.4% bending | 347.16 | 225.61 | 225.34 | 386.5 — thesis Table 5 caption: "possible 2nd torsion" (not energy-based mode ID) | -10.2% |

Note: `RR baseline` (Rayleigh–Ritz rebuilt from Appendix B, p.23) is the structural baseline, with `Beam FE converged` and `MYSTRAN` as cross-checks. `RR printed matrices` (thesis p.24) is a diagnostic check only. Thesis Table 5 (p.13) analytical numbers are rough, plausible reference values, not ground truth; `% diff = (model - thesis) / thesis * 100`. Rows follow ascending physical frequency (strain-energy mode ID). Thesis Table 5 (p.13) lists the same four analytical eigenvalues with tentative "possible ..." labels that often disagree with energy-based type (e.g. 16.9 Hz called possible 1st bending is paired here with 1st torsion; 79.2 Hz called possible 2nd bending with 2nd torsion). Each thesis value is matched to the printed-matrix eigenvalue index (parentheses = thesis wording).

*Generated from `02-analytical/results/comparison.md` by `make results`; do not edit by hand.*
<!-- results:frequency-table:end -->

**What these checks mean (Bristol case, PR #1):** Section inputs ($EI$, $GJ$, $x_f$, $\rho_A$, actuator mass) are the **thesis Appendix B table** in [`common/thesis_data.py`](common/thesis_data.py) ($\rho_A$ is known to disagree with the thesis’s printed mass matrix on p.24). This milestone checks **numerical consistency across methods** (RR baseline, converged 1-D beam FE, MYSTRAN) on those inputs—not independent physical validation. **PR #2** will derive section stiffness, mass, and shear centre from CAD geometry and materials (build123d + section solver, cross-checked with CalculiX solid FE), keeping thesis values as reference only.

**Reading the table:** The 4-mode RR polynomial basis is coarse on 2nd modes, so **RR baseline runs ~28–35% above converged beam FE on 2nd torsion and 2nd bending** (see `results/validation.json`). A close RR vs thesis analytical % on 2nd torsion is therefore **coincidental**, not evidence of agreement. Thesis Table 5 captions in the last column (e.g. “possible 1st torsion”) are **thesis wording on the same printed-matrix eigenvalue index**, not our energy-based mode ID—parentheses are misleading if read as mode names.

Paired FE mode shapes (converged 1-D beam, $N=96$; copied from `make results` into `docs/assets/`):

![1st bending and torsion mode shapes from converged beam FE](docs/assets/mode_shapes_fe.png)

**Typst reports** are published from **`main`** at [https://afs-wing.heavenly.cl](https://afs-wing.heavenly.cl) (e.g. [modal analysis](https://afs-wing.heavenly.cl/reports/02-analytical.pdf), [beam FE / MYSTRAN](https://afs-wing.heavenly.cl/reports/01-structure.pdf)). Build the same PDFs locally with `make all` (outputs under `build/pdfs/`).

## Pipeline (by capability)

Repository folders are numbered for build order; names below describe **what each part does**.

### `00-cad` — Wing geometry and meshing

| | |
| --- | --- |
| **Tools (planned)** | build123d or CadQuery; Gmsh; STEP/IGES export |
| **Role** | Parametric outer mould, spars, ribs, control surface; meshes for solid FE |
| **Report** | [`00-cad/report.typ`](00-cad/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/00-cad.pdf) |

### `01-structure` — Finite-element modal analysis

| | |
| --- | --- |
| **Tools** | **MYSTRAN** SOL 103 (pyNastran BDF); 1-D coupled beam FE; **planned:** CalculiX on Gmsh meshes |
| **Role** | Converged cantilever modes; MYSTRAN cross-check vs lumped beam FE |
| **Report** | [`01-structure/report.typ`](01-structure/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/01-structure.pdf) |

### `02-analytical` — Rayleigh–Ritz and reduced-order modal models

| | |
| --- | --- |
| **Tools** | NumPy/SciPy Rayleigh–Ritz; **planned:** SymPy; typical-section unsteady strip (Theodorsen / Wagner via `03-aero`) |
| **Role** | Low-order $M/K$ from wing inputs; mesh convergence; cross-method comparison tables |
| **Report** | [`02-analytical/report.typ`](02-analytical/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/02-analytical.pdf) |

### `03-aero` — Generalized unsteady / quasi-steady aerodynamics

| | |
| --- | --- |
| **Tools (planned)** | Strip theory (Katz & Plotkin 2001); Theodorsen (NACA TR-496); Wagner (1925) |
| **Role** | $B_\mathrm{aero}(U)$, damping, control and gust inputs for flutter / control |
| **Report** | [`03-aero/report.typ`](03-aero/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/03-aero.pdf) |

### `04-flutter` — Flutter boundary and benchmarks

| | |
| --- | --- |
| **Tools (planned)** | DLM (Albano & Rodden 1969) + Roger RFA; **SHARPy**; Goland benchmark |
| **Role** | $V$–$g$ / $V$–$f$ solvers; open-loop flutter speed and frequency per wing config |
| **Report** | [`04-flutter/report.typ`](04-flutter/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/04-flutter.pdf) |

### `05-control` — Controller comparison under the same plant

| | |
| --- | --- |
| **Tools (planned)** | python-control / **slycot**, **CVXPY**, **acados** / **do-mpc**; Skogestad & Postlethwaite; Zhou–Doyle–Glover |
| **Role** | Compare LQR/LQG, $H_\infty$, LPV, MPC, etc. on identical aeroservoelastic models |

| Design | Margin vs speed | Gust response |
| --- | --- | --- |
| LQR (literature baseline for Bristol case) | | |
| LQG | | |
| H∞ | | |
| μ-synthesis | | |
| LPV | | |
| MPC with piezo limits | | |
| MRAC / L1 | | |
| NES (optional) | | |

**Report:** [`05-control/report.typ`](05-control/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/05-control.pdf)

### `06-actuator` — Control-surface and actuator limits

| | |
| --- | --- |
| **Tools (planned)** | Horn kinematics, hinge moment, rate/bandwidth from stack data |
| **Role** | Deflection and rate limits fed back into closed-loop flutter / gust cases |
| **Report** | [`06-actuator/report.typ`](06-actuator/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/06-actuator.pdf) |

## Configure your wing

Wing presets live under [`wings/*.yaml`](wings/). Copy [`wings/template.yaml`](wings/template.yaml) (placeholders must be filled — validation rejects `REPLACE_ME`), see [`docs/WING-CONFIG.md`](docs/WING-CONFIG.md).

| Preset | Role |
| --- | --- |
| [`wings/thesis.yaml`](wings/thesis.yaml) | **Legacy** Bristol Appendix B lumped beam inputs ($\rho_A$ erroneous per thesis p.17–18); reproduces PR #1 modal results |

```bash
make all WING=thesis    # build/<name>/ staged pipeline + Typst PDFs + drift checks
python3 scripts/export_wing_schema.py   # refresh schemas/wing.schema.json after schema edits
```

`build/<name>/manifest.json` stores per-stage input hashes; aero / flutter / control / actuator stages are present but **not implemented** (`not_implemented` JSON).

Without `WING=`, `make all` still uses committed `02-analytical/results/` from [`common/thesis_data.py`](common/thesis_data.py). PDFs are not committed; CI and `make pdfs` write `build/pdfs/`.

## Capability status

| Capability | Folder | Status |
| --- | --- | --- |
| Parametric CAD & mesh export | `00-cad` | Planned |
| Beam + MYSTRAN modal analysis | `01-structure` | **Available** |
| Rayleigh–Ritz & modal pipeline | `02-analytical` | **Available** |
| Quasi-steady / unsteady generalized aero | `03-aero` | Planned (targets stub) |
| Flutter boundary solvers | `04-flutter` | Planned |
| Multi-controller comparison | `05-control` | Planned |
| Actuator kinematics & limits | `06-actuator` | Planned (kinematics baseline in `targets.json`) |

Only **modal analysis** is implemented end-to-end today; other rows are scaffolding, stubs, and reference tables.

**PR #2 (planned):** Derive section $EI$, $GJ$, $\rho_A$, and shear-centre offset from CAD geometry and materials (build123d + 1-D section solver, cross-checked with CalculiX solid FE); thesis Appendix B stays reference-only.

**Documented Bristol-case discrepancies** (physics baseline kept; not “fixed” to match literature):

1. **$M_{11}$ / $M_{33}$** — Appendix B rebuild vs printed matrix (Andalaft p.24); $\rho_A$ caveat (p.17–18). See `02-analytical/results/validation.json`.
2. **Actuator deflection** — $\arctan(a_t/b_t)$ vs Table 3 **20°** comparison (p.11). See `06-actuator/results/targets.json`.

## How it was validated (modal analysis)

- Uniform beam FE vs closed-form bending/torsion (**&lt; 0.1%**).
- Mesh convergence monotonicity; chosen mesh vs finest (**&lt; 0.1%** on paired modes).
- Rayleigh–Ritz $K$ vs printed-matrix diagnostic (p.24) to four decimals; $M$ mismatch analyzed.
- MYSTRAN SOL 103 vs lumped beam FE (**&lt; 2%**) when `mystran` is on `PATH`.
- Comparison CSV/MD column order and %diff convention locked in pytest (`test_structmodal.py`, 10 tests).
- Four stage stub tests are **skipped** (`not reproduced`) until aero/flutter/control/actuator are implemented.
- Typst reports read only generated JSON (no hand-typed frequencies).

## Build and CI

**Woodpecker** ([ci.heavenly.cl](https://ci.heavenly.cl/repos/12), [`.woodpecker/`](.woodpecker/)) — untrusted repo: no privileged mode, host networking, or cache volumes.

| Pipeline | Runner | When |
| --- | --- | --- |
| [`pipeline.yaml`](.woodpecker/pipeline.yaml) | `host: macmini` (arm64) | **PRs** and branch **push** — pytest, MYSTRAN, `make results`, Typst PDFs |
| [`publish.yaml`](.woodpecker/publish.yaml) | macmini | **`main` push** only → [afs-wing.heavenly.cl](https://afs-wing.heavenly.cl) (`site_deploy_key`) |
| [`image-build-arm64.yaml`](.woodpecker/image-build-arm64.yaml) | macmini | **tags** only — Kaniko → `ghcr.io/heavenly-tech/afs-wing` (native arm64) |
| [`image-build-amd64.yaml`](.woodpecker/image-build-amd64.yaml) | `host: omarchibald` (amd64, shared) | **tags** only (**never PR / main push / manual**) — native amd64 Kaniko |
| [`verify-amd64.yaml`](.woodpecker/verify-amd64.yaml) | `host: omarchibald` | **`main` push** or **manual** only (**never PR**) — step `amd64-make-all-verify`: `make all` + verify `--self-check` (60m timeout) |
| [`image.yaml`](.woodpecker/image.yaml) | macmini | **tags** only — after both arch builds, **crane** manifest merge (`ghcr_push_token`) |

**Secrets / Woodpecker 3.x:** A missing `from_secret` does **not** skip a step — Woodpecker validates every secret of every workflow whose `when` matches and **rejects the whole pipeline at compile time**. Today the repo has `site_deploy_key` (used by `publish` on `main` push). Image workflows reference `ghcr_push_token`, which is **not** configured yet, so they are **tag-only** until that secret is added. After adding `ghcr_push_token` in the Woodpecker repo settings, restore `event: push` / `branch: [main]` (and optional `manual`) on the three image YAML files to publish images on main again. Kaniko-per-arch + manifest merge logic is unchanged.

Container image: `ghcr.io/heavenly-tech/afs-wing` (multi-arch after merge). [`Dockerfile`](Dockerfile) builds natively on arm64 and amd64.

### Reproducible environment

| Piece | Pin |
| --- | --- |
| Python | 3.12 (`python:3.12-slim` / `Dockerfile`) |
| Pip | [`requirements.txt`](requirements.txt) |
| MYSTRAN | tag **19.0.0** ([`scripts/install-mystran.sh`](scripts/install-mystran.sh)) |
| Typst | **0.13.1** ([`scripts/install-typst.sh`](scripts/install-typst.sh)) |

```bash
docker build -t afs-wing:dev .
docker run --rm -v "$PWD":/app -w /app afs-wing:dev make all
```

```bash
pip install -r requirements.txt
bash scripts/ensure-mystran.sh && set -a && . ./.woodpecker-path.env && set +a
make all
```

**Outputs:** `02-analytical/results/comparison.md`, `build/pdfs/*.pdf`, README frequency block. **Drift check:** `make all` runs `scripts/verify-generated-artifacts.py` (`MYSTRAN` Hz: `rtol=1e-6`, `atol=3e-4` Hz default via `AFS_WING_VERIFY_MYSTRAN_*` (see cross-arch spread in [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md)); Woodpecker prints measured regen-vs-HEAD `max_abs_hz` at the current HEAD—see [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md)). Custom wings: `make all WING=tests/fixtures/wings/fake_test` (PDF under `build/fake_test/pdfs/`). Without `mystran` locally, one pytest skips; CI builds MYSTRAN.

## References and bibliography

Primary literature and software manuals: [`common/refs.bib`](common/refs.bib). Typst reports use `#bibliography` via [`common/report-template.typ`](common/report-template.typ). Verified vs omitted entries: [`docs/REFERENCE-VERIFICATION.md`](docs/REFERENCE-VERIFICATION.md).

Bristol validation case provenance (comparison only): Andalaft (2017), *Active Flutter Suppression of a Cantilever Wing* (University of Bristol MEng; BibTeX `andalaft2017afs` in [`common/refs.bib`](common/refs.bib)) — geometry p.10/p.23, Table 5 p.13, matrices p.24, flutter thesis-reference values in generated `*/results/targets.json`, actuator Table 3 p.11. Input values and citations: [`docs/INPUTS.md`](docs/INPUTS.md). Regeneration tolerances: [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md).

## How to cite

**This framework (preferred):**

```bibtex
@software{andalaft2026afswing,
  author = {Andalaft, Pablo},
  title = {afs-wing: open parametric aeroservoelastic framework for cantilever-wing flutter suppression},
  year = {2026},
  url = {https://github.com/heavenly-tech/afs-wing},
  license = {MIT}
}
```

[`CITATION.cff`](CITATION.cff) · [`.zenodo.json`](.zenodo.json) (Zenodo template, no DOI yet).

**Bristol validation thesis** (reference numbers only; use `common/refs.bib` key `andalaft2017afs`).

## Origin and acknowledgements

The first full wing preset follows the University of Bristol MEng project *Active Flutter Suppression of a Cantilever Wing* (AENGM0032, 2017, supervisor Prof. Jonathan E. Cooper) — cited as one **validation case**, not as the product definition of afs-wing. MIT license on this repository’s code.

[`CONTRIBUTING.md`](CONTRIBUTING.md) — add `wings/*.yaml` presets, benchmarks, controllers, tests, and citations in pull requests.