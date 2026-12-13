# 02-analytical — 4-mode Rayleigh–Ritz and Stage 1 integration

Stage 1 **analytical structural baseline** and integration:

- `src/analytical/rayleigh_ritz.py` — 4-mode model from thesis Appendix B (corrected `M_rebuilt`, `K`); thesis-printed $M$/$K$ (p.24) as diagnostic only.
- `src/analytical/analytical.py` — uniform cantilever checks for the beam FE path.
- `src/pipeline/modal_pipeline.py` — runs RR + beam FE + MYSTRAN, writes `results/comparison.md`, figures, and `summary.json`.
- `run.py` — CLI entry point.

`01-structure/src/structure/` holds the FE/MYSTRAN solvers imported by the pipeline.

**Policy:** thesis frequencies (Table 5, p.13) and printed matrices are **comparison columns only**; nothing is tuned to match them.