# afs-wing

Active Flutter Suppression of a Cantilever Wing — an open-tools rebuild of the 2016–17 University of Bristol MEng thesis *Active Flutter Suppression of a Cantilever Wing* (AENGM0032; supervisor Prof. Jonathan E. Cooper).

## Story

The thesis studies an unswept, untapered **NACA 0020** cantilever wing with **semi-span 1.5 m** and chord 0.50 m, a mid-span trailing-edge control surface, and a piezo stack actuator, in a low-speed wind-tunnel setting. It couples a low-order structural model with quasi-steady aerodynamics and gain-scheduled feedback; the reported **open-loop flutter speed is 67.8 m/s** (thesis p.1, p.10 — comparison value only, not tuned to in this repo).

This repository rebuilds that trajectory with scriptable Python, MYSTRAN/pyNastran, Typst reports, and (in later stages) solid CAD, unsteady aero kernels, and a broader **control comparison** than the original MATLAB LQR/LQG work. Thesis-reported numbers stay in **comparison columns**; corrected-physics baselines are built from Appendix B and carried forward without matching thesis outputs by tuning.

## Components

### `00-cad` — CAD and geometry

| | |
| --- | --- |
| **Tools (planned)** | build123d or CadQuery; Gmsh meshing; STEP/IGES export |
| **Reproduces / validates** | Outer mould, spars, ribs, and control surface; mesh inputs for solid FE. Thesis leaves rib spacing and spar chordwise positions unspecified (p.11–12). |
| **Report** | [`00-cad/report.typ`](00-cad/report.typ) → `build/pdfs/00-cad.pdf` after `make pdfs` |

### `01-structure` — Structure

| | |
| --- | --- |
| **Tools** | **MYSTRAN** SOL 103 (via pyNastran BDF); 1-D coupled beam FE; **planned:** CalculiX cross-check on Gmsh meshes |
| **Reproduces / validates** | Converged cantilever beam modes; MYSTRAN cross-check vs lumped beam FE. Solid shell rebuild of the thesis 2892-element Nastran model remains blocked by missing thesis geometry. |
| **Report** | [`01-structure/report.typ`](01-structure/report.typ) → `build/pdfs/01-structure.pdf` |

### `02-analytical` — Analytical

| | |
| --- | --- |
| **Tools** | NumPy/SciPy Rayleigh–Ritz today; **planned:** SymPy derivation; typical section with **Theodorsen / Wagner** unsteady corrections on strip theory (`03-aero` targets fold in here) |
| **Reproduces / validates** | 4-mode model rebuilt from thesis Appendix B (`M_rebuilt` baseline); thesis-printed \(M/K\) (p.24) diagnostic only; full modal comparison table vs thesis Table 5 (p.13). |
| **Report** | [`02-analytical/report.typ`](02-analytical/report.typ) → `build/pdfs/02-analytical.pdf` |

### `04-flutter` — Unsteady aero and flutter

| | |
| --- | --- |
| **Tools (planned)** | DLR Loads Kernel **DLM + Roger RFA** and/or **SHARPY** UVLM; \(p\)–\(k\) / \(V\)–\(g\) solvers; **Goland** wing benchmark |
| **Reproduces / validates** | Open-loop flutter speed and frequency from corrected physics vs thesis **67.8 m/s** and **30.3 Hz** (comparison only). Quasi-steady strip inputs are staged under [`03-aero/`](03-aero/) until coupled into flutter. |
| **Report** | [`04-flutter/report.typ`](04-flutter/report.typ) → `build/pdfs/04-flutter.pdf` |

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

| **Report** | [`05-control/report.typ`](05-control/report.typ) → `build/pdfs/05-control.pdf` |

### `06-actuator` — Actuator

| | |
| --- | --- |
| **Tools (planned)** | Horn kinematics, hinge moment, rate/bandwidth limits tied to stack data (thesis Tables 3–4, p.11–12) |
| **Reproduces / validates** | Baseline deflection \(\arctan(0.5/1.737) = 16.1^\circ\) vs thesis Table 3 **20°** comparison; mass budget vs Stage 1 point mass. |
| **Report** | [`06-actuator/report.typ`](06-actuator/report.typ) → `build/pdfs/06-actuator.pdf` |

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

**Woodpecker** ([ci.heavenly.cl](https://ci.heavenly.cl/repos/12), config in [`.woodpecker/`](.woodpecker/)) runs on the `macmini` agent (`linux/arm64`):

1. Cache-aware MYSTRAN 19.0.0 build ([`scripts/ensure-mystran.sh`](scripts/ensure-mystran.sh), store under `.ci-cache/`).
2. `make test` then `make results`.
3. `typst/typst` image compiles all `report.typ` files; step log lists `build/pdfs/*.pdf`.

No GitHub Actions. Untrusted pipeline: no privileged mode, host networking, or secrets.

**Local** (Python 3.12+, Typst ≥ 0.13, optional local MYSTRAN):

```bash
pip install -r requirements.txt
bash scripts/ensure-mystran.sh   # or scripts/install-mystran.sh <prefix>
set -a && . ./.woodpecker-path.env && set +a   # after ensure-mystran

make test      # pytest
make results   # regenerate JSON, figures, comparison tables
make pdfs      # compile all component PDFs to build/pdfs/
make all       # test + pdfs
```

If `mystran` is absent, decks are still written and MYSTRAN status is `not_run`.

## Credit

Original thesis: Pablo A. Andalaft Tarodo, University of Bristol, 2017 (MIT license on this repo’s code).