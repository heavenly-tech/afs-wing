# afs-wing

Active Flutter Suppression of a Cantilever Wing — an open-tools rebuild of the 2016–17 University of Bristol MEng thesis *Active Flutter Suppression of a Cantilever Wing* (AENGM0032; supervisor Prof. Jonathan E. Cooper).

## Story

The thesis studies an unswept, untapered **NACA 0020** cantilever wing with **semi-span 1.5 m** and chord 0.50 m, a mid-span trailing-edge control surface, and a piezo stack actuator, in a low-speed wind-tunnel setting. It couples a low-order structural model with quasi-steady aerodynamics and gain-scheduled feedback; the reported **open-loop flutter speed is 67.8 m/s** (thesis p.1, p.10 — comparison value only, not tuned to in this repo).

This repository rebuilds that trajectory with scriptable Python, MYSTRAN/pyNastran, Typst reports, and (in later stages) solid CAD, unsteady aero kernels, and a broader **control comparison** than the original MATLAB LQR/LQG work. Thesis-reported numbers stay in **comparison columns**; corrected-physics baselines are built from Appendix B and carried forward without matching thesis outputs by tuning.

## Headline results (Stage 1, generated)

<!-- results:frequency-table:start -->

| Mode | RR rebuilt (baseline, Hz) | Beam FE (Hz) | MYSTRAN (Hz) | Thesis analytical (Hz, comparison) | % diff vs thesis |
| --- | ---: | ---: | ---: | --- | ---: |
| 43.59 | 42.53 | not run | 49.7 (possible 1st torsion) | -12.3% | 21.1 |
| 15.38 | 14.98 | not run | 16.9 (possible 1st bending) | -9.0% | 246.7 |
| 347.16 | 225.61 | not run | 386.5 (possible 2nd torsion) | -10.2% | 104.9 |
| 80.08 | 62.79 | not run | 79.2 (possible 2nd bending) | +1.1% | 250.1 |

Note: Corrected physics (`RR rebuilt` from App. B, p.23) is the baseline, with `Beam FE converged` and `MYSTRAN` as higher-fidelity checks. `RR printed matrices` (thesis p.24) is a diagnostic check only. Thesis Table 5 (p.13) numbers are rough, plausible reference values, not ground truth; `% diff = (model - thesis) / thesis * 100`. Modes are paired by physical type and order from eigenvector energy (1st torsion < 1st bending < 2nd torsion < 2nd bending), with each thesis analytical value matched to its printed-matrix eigenvalue index (thesis wording in parentheses).

*Generated from `02-analytical/results/comparison.md` by `make results`; do not edit by hand.*
<!-- results:frequency-table:end -->

Paired FE mode shapes (converged 1-D beam, \(N=96\)):

![1st bending and torsion mode shapes from converged beam FE](docs/assets/mode_shapes_fe.png)

Published PDFs (after merge to `main` with GitHub Pages on `gh-pages`): [https://heavenly-tech.github.io/afs-wing/](https://heavenly-tech.github.io/afs-wing/) — e.g. [02-analytical](https://heavenly-tech.github.io/afs-wing/pdfs/02-analytical.pdf), [01-structure](https://heavenly-tech.github.io/afs-wing/pdfs/01-structure.pdf).

## Components

### `00-cad` — CAD and geometry

| | |
| --- | --- |
| **Tools (planned)** | build123d or CadQuery; Gmsh meshing; STEP/IGES export |
| **Reproduces / validates** | Outer mould, spars, ribs, and control surface; mesh inputs for solid FE. Thesis leaves rib spacing and spar chordwise positions unspecified (p.11–12). |
| **Report** | [`00-cad/report.typ`](00-cad/report.typ) · [PDF](https://heavenly-tech.github.io/afs-wing/pdfs/00-cad.pdf) |

### `01-structure` — Structure

| | |
| --- | --- |
| **Tools** | **MYSTRAN** SOL 103 (via pyNastran BDF); 1-D coupled beam FE; **planned:** CalculiX cross-check on Gmsh meshes |
| **Reproduces / validates** | Converged cantilever beam modes; MYSTRAN cross-check vs lumped beam FE. Solid shell rebuild of the thesis 2892-element Nastran model remains blocked by missing thesis geometry. |
| **Report** | [`01-structure/report.typ`](01-structure/report.typ) · [PDF](https://heavenly-tech.github.io/afs-wing/pdfs/01-structure.pdf) |

### `02-analytical` — Analytical

| | |
| --- | --- |
| **Tools** | NumPy/SciPy Rayleigh–Ritz today; **planned:** SymPy derivation; typical section with **Theodorsen / Wagner** unsteady corrections on strip theory (`03-aero` targets fold in here) |
| **Reproduces / validates** | 4-mode model rebuilt from thesis Appendix B (`M_rebuilt` baseline); thesis-printed \(M/K\) (p.24) diagnostic only; full modal comparison table vs thesis Table 5 (p.13). |
| **Report** | [`02-analytical/report.typ`](02-analytical/report.typ) · [PDF](https://heavenly-tech.github.io/afs-wing/pdfs/02-analytical.pdf) |

### `04-flutter` — Unsteady aero and flutter

| | |
| --- | --- |
| **Tools (planned)** | DLR Loads Kernel **DLM + Roger RFA** and/or **SHARPY** UVLM; \(p\)–\(k\) / \(V\)–\(g\) solvers; **Goland** wing benchmark |
| **Reproduces / validates** | Open-loop flutter speed and frequency from corrected physics vs thesis **67.8 m/s** and **30.3 Hz** (comparison only). Quasi-steady strip inputs are staged under [`03-aero/`](03-aero/) until coupled into flutter. |
| **Report** | [`04-flutter/report.typ`](04-flutter/report.typ) · [PDF](https://heavenly-tech.github.io/afs-wing/pdfs/04-flutter.pdf) |

### `05-control` — Control comparison

| | |
| --- | --- |
| **Tools (planned)** | python-control / **slycot**, **CVXPY**, **acados** / **do-mpc** |
| **Reproduces / validates** | Speed-scheduled LQR/LQG from the thesis vs additional designs on the same \(M_{\text{rebuilt}}\) plant; gust cases (e.g. thesis 1-cos SSM at 125% \(U_f\), comparison only). |

Design matrix (to be filled as each method is implemented):

| Design | Margin vs speed | Gust response |
| --- | --- | --- |
| LQR (thesis baseline) | | |
| LQG | | |
| H∞ | | |
| μ-synthesis | | |
| LPV | | |
| MPC with piezo limits | | |
| MRAC / L1 | | |
| NES (optional) | | |

**Report:** [`05-control/report.typ`](05-control/report.typ) · [PDF](https://heavenly-tech.github.io/afs-wing/pdfs/05-control.pdf)

### `06-actuator` — Actuator

| | |
| --- | --- |
| **Tools (planned)** | Horn kinematics, hinge moment, rate/bandwidth limits tied to stack data (thesis Tables 3–4, p.11–12) |
| **Reproduces / validates** | Baseline deflection \(\arctan(0.5/1.737) = 16.1^\circ\) vs thesis Table 3 **20°** comparison; mass budget vs Stage 1 point mass. |
| **Report** | [`06-actuator/report.typ`](06-actuator/report.typ) · [PDF](https://heavenly-tech.github.io/afs-wing/pdfs/06-actuator.pdf) |

Supporting folder [`03-aero/`](03-aero/) holds quasi-steady thesis targets until merged into analytical/flutter solvers.

Shared thesis inputs: [`common/thesis_data.py`](common/thesis_data.py). PDFs are not committed (`*.pdf` in `.gitignore`); CI and `make pdfs` write them under `build/pdfs/`.

## Status

| Stage | Folder | Status | Notes |
| --- | --- | --- | --- |
| CAD / geometry | `00-cad` | Planned | Stub README + report |
| Structure (modal FE) | `01-structure` | **Reproduced** (with `02-analytical`) | Part of Stage 1 structure-modal port |
| Analytical (Rayleigh–Ritz) | `02-analytical` | **Reproduced** | Baseline \(M_{\text{rebuilt}}\); see [M11 discrepancy](02-analytical/report.typ) |
| Quasi-steady aero | `03-aero` | Planned | Targets only |
| Flutter | `04-flutter` | Planned | 67.8 m/s / 30.3 Hz comparison targets |
| Control | `05-control` | Planned | Table above empty |
| Actuator | `06-actuator` | Planned | [16.1° vs 20°](06-actuator/report.typ) documented |

**Known discrepancies (reproduced and explained, not “fixed” to match thesis):**

1. **\(M_{11}\) / \(M_{33}\)** — rebuilt Appendix B mass vs thesis-printed matrix (p.24); thesis \(\rho_A\) caveat (p.17–18). Details in `02-analytical/results/validation.json` and report.
2. **Actuator angle** — computed **16.1°** baseline vs thesis **20°** (Table 3, p.11). Details in `06-actuator/results/targets.json`.

Nothing beyond Stage 1 structure-modal is claimed reproduced.

## How it was validated

Stage 1 (**reproduced**):

- Uniform beam FE vs closed-form bending/torsion (< 0.1%).
- Mesh convergence monotonicity and chosen mesh vs finest mesh (< 0.1% on paired modes).
- Rayleigh–Ritz \(K\) vs thesis-printed \(K\) (p.24) to 4 decimal places; \(M\) mismatch documented.
- MYSTRAN SOL 103 vs lumped beam FE (< 2%) when `mystran` is on `PATH`.
- Comparison CSV/MD column order and %diff convention locked in pytest.
- Typst reports consume only generated JSON/CSV (no hand-typed thesis frequencies).

Later stages list thesis comparison values in `targets.json` stubs only until solvers land.

## Build and CI

**Woodpecker** ([ci.heavenly.cl](https://ci.heavenly.cl/repos/12), [`.woodpecker/`](.woodpecker/)) on `labels: { host: macmini }` (`linux/arm64`):

- `pipeline.yaml` — every push/PR: `scripts/ci-woodpecker-test.sh` → pytest, `make results`, Typst PDFs (paths listed in the log).
- `gh-pages.yaml` — `push` to `main` or **manual** only: rebuild PDFs, then [`scripts/publish-gh-pages.sh`](scripts/publish-gh-pages.sh) over SSH with Woodpecker secret `gh_pages_deploy_key` (skips with `no deploy key, skipping` if unset). Requires GitHub Pages enabled from branch `gh-pages`.

PR pipelines are untrusted: no privileged mode, host networking, or secrets.

### Reproducible environment

| Piece | Pin |
| --- | --- |
| Python | 3.12 (`python:3.12-slim` / `Dockerfile`) |
| Pip | [`requirements.txt`](requirements.txt) (exact versions) |
| MYSTRAN | tag **19.0.0** ([`scripts/install-mystran.sh`](scripts/install-mystran.sh)) |
| Typst | **0.13.1** ([`scripts/install-typst.sh`](scripts/install-typst.sh)) |

**Docker (arm64 or amd64):**

```bash
docker build -t afs-wing:dev .
docker run --rm -v "$PWD":/app -w /app afs-wing:dev make all
```

**Local (same scripts as CI):**

```bash
pip install -r requirements.txt
bash scripts/ensure-mystran.sh && set -a && . ./.woodpecker-path.env && set +a
bash scripts/install-typst.sh /usr/local   # if typst not installed

make all    # pytest + results + README table sync + PDFs
```

**Expected outputs:** `02-analytical/results/comparison.md`, `build/pdfs/*.pdf`, updated README frequency block. **Test tolerances:** uniform beam FE vs analytical **&lt; 0.1%**; mesh convergence **&lt; 0.1%** vs finest mesh; MYSTRAN vs lumped beam FE **&lt; 2%**; RR printed frequencies **&lt; 0.5%**; RR \(K\) vs thesis-printed **4-decimal match**.

If `mystran` is absent locally, MYSTRAN is skipped (`not_run`) and one pytest is skipped; CI builds MYSTRAN.

## References and bibliography

Primary sources for equations and comparison values are listed in [`common/refs.bib`](common/refs.bib). Typst reports compile a shared IEEE-style bibliography via [`common/report-template.typ`](common/report-template.typ). Verified vs omitted entries are documented in [`docs/REFERENCE-VERIFICATION.md`](docs/REFERENCE-VERIFICATION.md).

Key Stage 1 provenance (never tuned to match thesis outputs):

| Item | Source |
| --- | --- |
| Wing \(b=1.5\) m, \(c=0.50\) m, NACA 0020 | Andalaft 2017, thesis p.10, p.23 (`common/thesis_data.py`) |
| Appendix B section \(E I\), \(G J\), \(\rho_A\), \(x_f\) | thesis p.8 Eq. 6, p.23 |
| Open-loop flutter **67.8 m/s**, **30.3 Hz** (comparison) | thesis p.1, p.10, p.17 |
| Table 5 modal frequencies | thesis p.13 |
| Printed \(M\), \(K\) matrices | thesis p.24 |
| Quasi-steady strip Eqs. 9–10 | thesis p.8 |
| Actuator \(a_t\), \(b_t\), Table 3 **20°** (comparison) | thesis p.11; baseline \(\delta=\arctan(a_t/b_t)=16.1°\) from p.5 |

## How to cite

**This repository (software port):**

```bibtex
@software{andalaft2026afswing,
  author = {Andalaft, Pablo},
  title = {afs-wing: Active Flutter Suppression of a Cantilever Wing (open-tools port)},
  year = {2026},
  url = {https://github.com/heavenly-tech/afs-wing},
  license = {MIT}
}
```

Machine-readable metadata: [`CITATION.cff`](CITATION.cff). Zenodo deposit template (no DOI yet): [`.zenodo.json`](.zenodo.json).

**Original thesis (comparison references only; PDF not in repo):**

```bibtex
@mastersthesis{andalaft2017afs,
  author = {Andalaft Tarodo, Pablo A.},
  title = {Active Flutter Suppression of a Cantilever Wing},
  school = {University of Bristol, Department of Aerospace Engineering},
  number = {AENGM0032},
  year = {2017}
}
```

## Credit

Original thesis: Pablo A. Andalaft Tarodo, University of Bristol, 2017 (MIT license on this repo’s code). See [`CONTRIBUTING.md`](CONTRIBUTING.md) for how to add presets, validation cases, and citations in pull requests.