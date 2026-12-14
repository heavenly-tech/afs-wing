# 00-cad — Wing solid model (planned)

Status: **stub** — parametric CAD for the unswept NACA 0020 cantilever wing has not been started in this repository.

## Planned scope (follow-up PR 2)

- Parametric outer mould, spar stacks, ribs, and trailing-edge control surface using **build123d** or **CadQuery**.
- Export to STEP/IGES and meshing scripts (**Gmsh**) for MYSTRAN/CalculiX solid models.
- Document assumptions missing from the thesis (rib spacing, chordwise spar positions) called out on thesis p.11–12.

Thesis geometry reference (comparison only): semi-span $b = 1.5\ \mathrm{m}$, chord $c = 0.50\ \mathrm{m}$, NACA 0020 (thesis p.10–11).