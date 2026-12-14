# Wing configuration (`wings/*.yaml`)

Wing presets are YAML files validated by `afs_wing.schema.wing.WingConfig` (JSON Schema: [`schemas/wing.schema.json`](../schemas/wing.schema.json)).

## Quick start

1. Copy [`wings/template.yaml`](../wings/template.yaml) to `wings/<your-wing>.yaml`.
2. Replace every `REPLACE_ME` token (validation rejects placeholders).
3. Run `make all WING=<your-wing>` — outputs land in `build/<your-wing>/` with a `manifest.json` input-hash cache.

## Legacy thesis preset

[`wings/thesis.yaml`](../wings/thesis.yaml) encodes thesis Appendix B lumped beam inputs (labelled legacy; $\rho_A$ erroneous per thesis p.17–18). It must reproduce PR #1 modal results in `02-analytical/results/`.

## Top-level fields

| Field | Type | Description |
| --- | --- | --- |
| `meta` | Meta | Preset name, author, and short description (use `legacy` in description for thesis reproduction). |
| `planform` | Planform | Semi-span, chord(s), sweep/dihedral/twist (latter three validated; beam pipeline supports uniform chord only until lofting). |
| `airfoil` | list | Spanwise profile stations (`naca_code` or `coordinate_file`). |
| `materials` | map | Named material cards (`E_pa`, `rho_kg_m3`, plus `G_pa` or `nu`). |
| `spars` | list | Spanwise lumped beam segments (`prescribed_beam_section`) at `x_over_c`; must cover the semi-span without gaps or overlaps per chordwise line. |
| `skin` | Skin | Skin thickness and material (validated; not consumed until geometric sections exist). |
| `ribs` | list | Rib stations (validated; not consumed by the 1-D pipeline yet). |
| `control_surface` | ControlSurface | Hinge line and chord fraction for downstream aero stages. |
| `actuator` | Actuator | Point mass location for the control-surface actuator. |
| `point_masses` | list | Extra concentrated masses on the beam mesh nodes. |
| `boundary` | object | `clamped` or `root_springs` (transverse, bending-slope, torsion stiffness). |
| `analysis` | Analysis | `n_modes`, `beam_n_elements`, `run_mystran`, and analysis knobs. |
| `flow` | Flow | Flutter flow speed range (validated; unsteady stage consumes later). |

## Staleness check

After editing `afs_wing/schema/`, run:

```bash
python3 scripts/export_wing_schema.py
python3 scripts/check_wing_schema_staleness.py
```

CI and `make schema-check` fail if the exported schema fingerprint drifts.
