# 01-structure — 1-D beam FE and MYSTRAN SOL 103

Implemented code for the Stage 1 **finite-element structural** path:

- `src/structure/beam_fe.py` — Euler–Bernoulli + St-Venant coupled 1-D beam with consistent mass and mesh convergence sweeps.
- `src/structure/mystran_model.py` — MYSTRAN SOL 103 deck generation (pyNastran BDF) and frequency extraction cross-check.

The full Stage 1 orchestration (Rayleigh–Ritz rebuild, comparison table, all figures) lives in `02-analytical/`. After `02-analytical/run.py`, this folder’s `run.py` extracts the FE/MYSTRAN slice into `results/structure_summary.json` and copies FE figures into `figures/`.

**Thesis numbers are comparison columns only** — models use the Rayleigh–Ritz rebuilt baseline from Appendix B (`M_rebuilt` in `02-analytical`) and are never tuned to Table 5 (thesis p.13).