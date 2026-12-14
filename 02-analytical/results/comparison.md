| Mode | RR rebuilt (baseline, Hz) | Beam FE converged (Hz) | MYSTRAN (Hz) | Thesis analytical (Hz, p.13) | % diff RR rebuilt vs thesis analytical | Thesis FE Nastran (Hz, p.13) | % diff beam FE vs thesis FE | RR printed matrices (diagnostic, Hz) | % diff RR printed vs thesis analytical |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1st torsion | 15.38 | 14.98 | not run | 16.9 (possible 1st bending) | -9.0% | 246.7 | -93.9% | 17.17 | +1.6% |
| 1st bending | 43.59 | 42.53 | not run | 49.7 (possible 1st torsion) | -12.3% | 21.1 | +101.6% | 48.61 | -2.2% |
| 2nd torsion | 80.08 | 62.79 | not run | 79.2 (possible 2nd bending) | +1.1% | 250.1 | -74.9% | 81.98 | +3.5% |
| 2nd bending | 347.16 | 225.61 | not run | 386.5 (possible 2nd torsion) | -10.2% | 104.9 | +115.1% | 322.19 | -16.6% |

Note: Corrected physics (`RR rebuilt` from App. B, p.23) is the baseline, with `Beam FE converged` and `MYSTRAN` as higher-fidelity checks. `RR printed matrices` (thesis p.24) is a diagnostic check only. Thesis Table 5 (p.13) numbers are rough, plausible reference values, not ground truth; `% diff = (model - thesis) / thesis * 100`. Rows follow ascending physical frequency (strain-energy mode ID). Thesis Table 5 (p.13) lists the same four analytical eigenvalues with tentative "possible ..." labels that often disagree with energy-based type (e.g. 16.9 Hz called possible 1st bending is paired here with 1st torsion; 49.7 Hz called possible 1st torsion with 1st bending). Each thesis value is matched to the printed-matrix eigenvalue index (parentheses = thesis wording).
