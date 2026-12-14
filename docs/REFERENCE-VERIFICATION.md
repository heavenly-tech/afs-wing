# Reference verification (PR 1)

Entries in [`common/refs.bib`](../common/refs.bib) were checked against publisher pages, DOI resolvers, or official project URLs as of 2026-12-13.

## Included (verified)

| Key | Verification |
| --- | --- |
| `andalaft2017afs` | Matches `common/thesis_data.py` header (title, AENGM0032, Bristol 2017); thesis PDF not redistributed |
| `theodorsen1935naca496` | NTRS [19930090935](https://ntrs.nasa.gov/citations/19930090935) (NACA-TR-496); Franklin Institute reprint DOI 10.1016/s0016-0032(35)92022-1 |
| `wagner1925dynamic` | DOI 10.1002/zamm.19250050103 |
| `roger1977rfa` | AGARD-CP-228 pp. 4.1–4.11 (bibliographic record; no DOI found) |
| `goland1945flutter` | DOI 10.1115/1.4009489 |
| `albano1969dlm` | DOI 10.2514/3.5086 |
| `katzplotkin2001lowspeed` | DOI 10.1017/CBO9780511810329 |
| `bisplinghoff1955aeroelasticity` | Standard monograph; no DOI verified for 1st ed. |
| `mystran2024solver` | https://www.mystran.com/ and GitHub documentation repo |
| `calculix2024solver` | http://www.calculix.de/ (planned use only) |
| `delcarre2019sharpy` | DOI 10.21105/joss.01885 |
| `skogestad2005multivariable` | ISBN 9780470011683 (planned control stage) |
| `zhou1996robust` | Prentice Hall 1996; ISBN 9780134565675 per library catalogs (planned control stage) |

## Unverified, omitted from `refs.bib`

| Requested | Reason |
| --- | --- |
| Goland & Luke (joint work separate from Goland 1945) | Could not confirm a single canonical bibliographic record distinct from `@goland1945flutter` without thesis page pointer in-repo |
| Wright & Cooper (aeroelasticity/loads text) | Specific edition/year not confirmed from primary publisher record in this pass |
| DLR Loads Kernel (official citation) | No verified handbook/paper URL or DOI retrieved in this pass; planned for `04-flutter` |
| NASA/Industry “Loads Kernel” Roger follow-ons beyond AGARD CP-228 | Omitted pending DLR/NASA document ID |

Re-add omitted items in a follow-up PR once a primary URL or DOI is confirmed.