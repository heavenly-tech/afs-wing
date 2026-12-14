#import "/common/report-template.typ": report

#show: report.with(
  title: "Parametric wing solid model and mesh export",
  subtitle: "Planning stub — build123d/CadQuery and Gmsh",
  stage: "Wing geometry",
)

= Planned work

This component will host the parametric CAD for the Bristol AFS cantilever wing @andalaft2017afs and exports for downstream solid FE (MYSTRAN @mystran2024solver via pyNastran, CalculiX @calculix2024solver cross-check). No CAD or mesh files are committed yet.

= Wing preset inputs (Bristol validation case — comparison)

- Airfoil: NACA 0020, unswept, untapered.
- Semi-span $b = 1.5$ m, chord $c = 0.50$ m (thesis p.10–11).
- Three spar sections and 30% chord mid-span trailing-edge surface (thesis p.10–12); exact rib count and spar $x$-positions are **not** specified in the thesis and must be chosen explicitly in CAD.