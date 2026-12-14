#import "/common/report-template.typ": report

#show: report.with(
  title: "00-cad: Parametric Wing Solid Model",
  subtitle: "Planning stub — build123d/CadQuery and Gmsh export",
  stage: "00-cad",
)

= Planned work

This component will host the parametric CAD for the Bristol AFS cantilever wing @andalaft2017afs and exports for downstream solid FE (MYSTRAN @mystran2024solver via pyNastran, CalculiX @calculix2024solver cross-check). No CAD or mesh files are committed yet.

= Inputs (thesis comparison only)

- Airfoil: NACA 0020, unswept, untapered.
- Semi-span $b = 1.5$ m, chord $c = 0.50$ m (thesis p.10–11).
- Three spar sections and 30% chord mid-span trailing-edge surface (thesis p.10–12); exact rib count and spar $x$-positions are **not** specified in the thesis and must be chosen explicitly in CAD.