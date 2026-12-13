# afs-wing

**Active Flutter Suppression of a Cantilever Wing** — open-tools rebuild and verification of the 2016–17 University of Bristol MEng project AENGM0032 (supervisor: Prof. Jonathan E. Cooper).

## Repository layout (one folder per component)

| Folder | Status | Role |
| --- | --- | --- |
| `00-cad/` | Stub | Parametric solid model (build123d/CadQuery, Gmsh) — planned |
| `01-structure/` | **Stage 1 (FE)** | 1-D beam FE + MYSTRAN SOL 103 (`src/structure/`) |
| `02-analytical/` | **Stage 1 (RR + integration)** | 4-mode Rayleigh–Ritz from App. B, comparison table, Typst report |
| `03-aero/` | Stub | Quasi-steady strip aero targets |
| `04-flutter/` | Stub | Flutter speed/frequency targets |
| `05-control/` | Stub | LQR/LQG control targets |
| `06-actuator/` | Stub | Piezo actuator kinematics (`16.1°` baseline vs thesis `20°` comparison) |

Shared inputs and Typst template: `common/`.

**Thesis numbers are rough reference values, not ground truth.** Models use corrected physics (`M_rebuilt` from Appendix B) and are never tuned to match thesis outputs.

### Why Stage 1 is split across `01-structure` and `02-analytical`

- **01-structure** owns mesh-based solvers (beam FE, MYSTRAN) that PR 2 will extend toward solid CAD/FE.
- **02-analytical** owns the Rayleigh–Ritz rebuild and the integrated comparison narrative (RR vs FE vs MYSTRAN vs thesis Table 5).

## Reproduce

Prerequisites: Python 3.12+, `requirements.txt`, Typst ≥ 0.13, and optionally MYSTRAN 19.0.0 on `PATH`.

```bash
pip install -r requirements.txt
bash scripts/install-mystran.sh ~/.local/mystran-19.0.0   # optional locally; CI builds MYSTRAN
export PATH="$HOME/.local/mystran-19.0.0/bin:$PATH"

make test      # pytest (all components)
make results   # regenerate results JSON, CSV/MD, figures
make pdfs      # compile every NN-*/report.typ → build/pdfs/NN-*.pdf
make all       # test + pdfs
```

If `mystran` is absent, the pipeline writes the SOL 103 deck and records `not_run` for the solver step.

## Known thesis discrepancies (documented in `02-analytical/report.pdf`)

1. **Mass matrix $M_{11}$ / $M_{33}$** — rebuilt App. B values vs thesis-printed matrix (p.24); thesis sectional $\rho_A$ caveat (p.17–18).
2. **Actuator deflection** — $\arctan(0.5/1.737) = 16.1^\circ$ baseline vs thesis Table 3 `20°` comparison (`06-actuator/`).

## Credit

Original MEng thesis: Pablo A. Andalaft Tarodo, University of Bristol, 2017.