# afs-wing

**afs-wing** is an open, parametric **aeroservoelastic** framework for **cantilever-wing flutter suppression**. You supply a wing configuration; the pipeline produces structural modes, unsteady aerodynamic operators, the flutter boundary, and a **comparison of controller designs** under actuator limits—with generated JSON/CSV results, pytest tolerances, and Typst reports. Everything is meant to be **reproducible** (pinned Docker/CI, `make all`).

Implemented today: **modal analysis** (Rayleigh–Ritz, 1-D coupled beam FE, MYSTRAN SOL 103). Planned next: quasi-steady and unsteady aero kernels, \(V\)–\(g\) flutter solvers, multi-controller synthesis, and piezo actuator limits—driven by the same wing configs and reports.

## Validation cases

| Case | Config | Modal | Aero / flutter | Control | Notes |
| --- | --- | --- | --- | --- | --- |
| Bristol AFS cantilever wing | `wings/thesis.yaml` (PR **1b**) | **Implemented** | Planned | Planned | Inputs in [`common/thesis_data.py`](common/thesis_data.py) until YAML lands; @andalaft2017afs numbers are **rough references**, not ground truth |
| Goland uniform wing | `wings/goland.yaml` (planned) | Planned | Planned | — | Benchmark @goland1945flutter |
| (add benchmarks) | `wings/*.yaml` | — | — | — | See [`CONTRIBUTING.md`](CONTRIBUTING.md) |

Policy for all cases: build from stated physics; **never tune** to match literature or thesis outputs. Published values appear only as **comparison columns**.

## Headline results (Bristol case, modal analysis — generated)

<!-- results:frequency-table:start -->

| Mode | RR rebuilt (baseline, Hz) | Beam FE (Hz) | MYSTRAN (Hz) | Thesis analytical (Hz, comparison) | % diff vs thesis |
| --- | ---: | ---: | ---: | --- | ---: |
| 1st torsion | 15.38 | 14.98 | not run | 16.9 (possible 1st bending) | -9.0% |
| 1st bending | 43.59 | 42.53 | not run | 49.7 (possible 1st torsion) | -12.3% |
| 2nd torsion | 80.08 | 62.79 | not run | 79.2 (possible 2nd bending) | +1.1% |
| 2nd bending | 347.16 | 225.61 | not run | 386.5 (possible 2nd torsion) | -10.2% |

Note: Corrected physics (`RR rebuilt` from App. B, p.23) is the baseline, with `Beam FE converged` and `MYSTRAN` as higher-fidelity checks. `RR printed matrices` (thesis p.24) is a diagnostic check only. Thesis Table 5 (p.13) numbers are rough, plausible reference values, not ground truth; `% diff = (model - thesis) / thesis * 100`. Rows follow ascending physical frequency (strain-energy mode ID). Thesis Table 5 (p.13) lists the same four analytical eigenvalues with tentative "possible ..." labels that often disagree with energy-based type (e.g. 16.9 Hz called possible 1st bending is paired here with 1st torsion; 49.7 Hz called possible 1st torsion with 1st bending). Each thesis value is matched to the printed-matrix eigenvalue index (parentheses = thesis wording).

*Generated from `02-analytical/results/comparison.md` by `make results`; do not edit by hand.*
<!-- results:frequency-table:end -->

Paired FE mode shapes (converged 1-D beam, \(N=96\)):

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
| **Role** | Low-order \(M/K\) from wing inputs; mesh convergence; cross-method comparison tables |
| **Report** | [`02-analytical/report.typ`](02-analytical/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/02-analytical.pdf) |

### `03-aero` — Generalized unsteady / quasi-steady aerodynamics

| | |
| --- | --- |
| **Tools (planned)** | Strip theory @katzplotkin2001lowspeed; Theodorsen @theodorsen1935naca496; Wagner @wagner1925dynamic |
| **Role** | \(B_\mathrm{aero}(U)\), damping, control and gust inputs for flutter / control |
| **Report** | [`03-aero/report.typ`](03-aero/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/03-aero.pdf) |

### `04-flutter` — Flutter boundary and benchmarks

| | |
| --- | --- |
| **Tools (planned)** | DLM @albano1969dlm + Roger RFA @roger1977rfa; **SHARPy** @delcarre2019sharpy; Goland @goland1945flutter |
| **Role** | \(V\)–\(g\) / \(V\)–\(f\) solvers; open-loop flutter speed and frequency per wing config |
| **Report** | [`04-flutter/report.typ`](04-flutter/report.typ) · [PDF](https://afs-wing.heavenly.cl/reports/04-flutter.pdf) |

### `05-control` — Controller comparison under the same plant

| | |
| --- | --- |
| **Tools (planned)** | python-control / **slycot**, **CVXPY**, **acados** / **do-mpc**; @skogestad2005multivariable, @zhou1998robust |
| **Role** | Compare LQR/LQG, \(H_\infty\), LPV, MPC, etc. on identical aeroservoelastic models |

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

Wing presets will live under `wings/*.yaml` (PR **1b**). Until then, the Bristol case uses [`common/thesis_data.py`](common/thesis_data.py). PDFs are not committed; CI and `make pdfs` write `build/pdfs/`.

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

**Documented Bristol-case discrepancies** (physics baseline kept; not “fixed” to match literature):

1. **\(M_{11}\) / \(M_{33}\)** — Appendix B rebuild vs printed matrix (Andalaft p.24); \(\rho_A\) caveat (p.17–18). See `02-analytical/results/validation.json`.
2. **Actuator deflection** — \(\arctan(a_t/b_t) = 16.1^\circ\) vs Table 3 **20°** comparison (p.11). See `06-actuator/results/targets.json`.

## How it was validated (modal analysis)

- Uniform beam FE vs closed-form bending/torsion (**&lt; 0.1%**).
- Mesh convergence monotonicity; chosen mesh vs finest (**&lt; 0.1%** on paired modes).
- Rayleigh–Ritz \(K\) vs printed-matrix diagnostic (p.24) to four decimals; \(M\) mismatch analyzed.
- MYSTRAN SOL 103 vs lumped beam FE (**&lt; 2%**) when `mystran` is on `PATH`.
- Comparison CSV/MD column order and %diff convention locked in pytest.
- Typst reports read only generated JSON (no hand-typed frequencies).

## Build and CI

**Woodpecker** ([ci.heavenly.cl](https://ci.heavenly.cl/repos/12), [`.woodpecker/`](.woodpecker/)) — untrusted repo: no privileged mode, host networking, or cache volumes.

| Pipeline | Runner | When |
| --- | --- | --- |
| [`pipeline.yaml`](.woodpecker/pipeline.yaml) | `host: macmini` (arm64) | **PRs** and branch **push** — pytest, MYSTRAN, `make results`, Typst PDFs |
| [`publish.yaml`](.woodpecker/publish.yaml) | macmini | **`main` push** only → [afs-wing.heavenly.cl](https://afs-wing.heavenly.cl) (`site_deploy_key`; skips if unset) |
| [`image-build-arm64.yaml`](.woodpecker/image-build-arm64.yaml) | macmini | `main` / **tags** — Kaniko → `ghcr.io/heavenly-tech/afs-wing` (native arm64) |
| [`image-build-amd64.yaml`](.woodpecker/image-build-amd64.yaml) | `host: omarchibald` (amd64, shared) | `main` / **tags** only (**never PR**) — native amd64 Kaniko |
| [`image.yaml`](.woodpecker/image.yaml) | macmini | after both arch builds — **crane** manifest merge (`ghcr_push_token`; skips if unset) |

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

**Outputs:** `02-analytical/results/comparison.md`, `build/pdfs/*.pdf`, README frequency block. **Drift check:** `make all` runs `scripts/verify-generated-artifacts.py`; numeric tolerances are in [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md). Without `mystran` locally, one pytest skips; CI builds MYSTRAN.

## References and bibliography

Primary literature and software manuals: [`common/refs.bib`](common/refs.bib). Typst reports use `#bibliography` via [`common/report-template.typ`](common/report-template.typ). Verified vs omitted entries: [`docs/REFERENCE-VERIFICATION.md`](docs/REFERENCE-VERIFICATION.md).

Bristol validation case provenance (comparison only): Andalaft 2017 @andalaft2017afs — geometry p.10/p.23, Table 5 p.13, matrices p.24, flutter thesis-reference values in generated `*/results/targets.json`, actuator Table 3 p.11. Input values and citations: [`docs/INPUTS.md`](docs/INPUTS.md). Regeneration tolerances: [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md).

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