| Mode | RR baseline (Hz) | Beam FE converged (Hz) | MYSTRAN (Hz) | Thesis analytical ref (Hz, p.13) | % diff RR baseline vs thesis analytical | RR printed matrices (diagnostic, Hz) | % diff RR printed vs thesis analytical |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| 1st torsion | 15.38 | 14.98 | 14.98 | 16.9 — thesis Table 5 caption: "possible 1st bending" (not energy-based mode ID) | -9.0% | 17.17 | +1.6% |
| 1st bending | 43.59 | 42.53 | 42.53 | 49.7 — thesis Table 5 caption: "possible 1st torsion" (not energy-based mode ID) | -12.3% | 48.61 | -2.2% |
| 2nd torsion | 80.08 | 62.79 | 62.77 | 79.2 — thesis Table 5 caption: "possible 2nd bending" (not energy-based mode ID) | +1.1% | 81.98 | +3.5% |
| 2nd bending | 347.16 | 225.61 | 225.34 | 386.5 — thesis Table 5 caption: "possible 2nd torsion" (not energy-based mode ID) | -10.2% | 322.19 | -16.6% |

Note: `RR baseline` (Rayleigh–Ritz rebuilt from Appendix B, p.23) is the structural baseline, with `Beam FE converged` and `MYSTRAN` as cross-checks. `RR printed matrices` (thesis p.24) is a diagnostic check only. Thesis Table 5 (p.13) analytical numbers are rough, plausible reference values, not ground truth; `% diff = (model - thesis) / thesis * 100`. Rows follow ascending physical frequency (strain-energy mode ID). Thesis Table 5 (p.13) lists the same four analytical eigenvalues with tentative "possible ..." labels that often disagree with energy-based type (e.g. 16.9 Hz called possible 1st bending is paired here with 1st torsion; 49.7 Hz called possible 1st torsion with 1st bending). Each thesis value is matched to the printed-matrix eigenvalue index (parentheses = thesis wording).

Thesis MSC Nastran FE (Table 5, p.13) — **reference only**; thesis row labels do not match energy-identified 1-D modes, so these values are **not** paired to the table above and **no** % difference vs Beam FE is reported.

| Thesis Table 5 label | Frequency (Hz) | Note |
| --- | ---: | --- |
| 1st bending | 21.1 | — |
| 2nd bending | 104.9 | — |
| '1st' torsion | 246.7 | torsion poorly captured (LE spar / TE motion) |
| '2nd' torsion | 250.1 | — |
