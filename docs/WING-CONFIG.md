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
| `actuator` | Actuator |  |
| `airfoil` | object |  |
| `analysis` | Analysis |  |
| `boundary` | object |  |
| `control_surface` | ControlSurface |  |
| `flow` | Flow |  |
| `materials` | object |  |
| `meta` | Meta |  |
| `planform` | Planform |  |
| `point_masses` | object |  |
| `ribs` | object |  |
| `skin` | Skin |  |
| `spars` | object |  |

## Staleness check

After editing `afs_wing/schema/`, run:

```bash
python3 scripts/export_wing_schema.py
python3 scripts/check_wing_schema_staleness.py
```

CI and `make schema-check` fail if the exported schema fingerprint drifts.
