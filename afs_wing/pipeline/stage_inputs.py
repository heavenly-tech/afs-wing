"""Per-stage cache inputs: config slices, source files, upstream artifact hashes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from afs_wing.pipeline.manifest import sha256_file, sha256_json
from afs_wing.schema.wing import WingConfig

REPO_ROOT = Path(__file__).resolve().parents[2]

STAGE_OUTPUT_MARKERS: dict[str, tuple[str, ...]] = {
    "geometry": ("geometry.json",),
    "section_properties": ("section_properties.json",),
    "structure_modal": ("structure_modal.json", "results/summary.json"),
    "aero": ("aero.json",),
    "flutter": ("flutter.json",),
    "control": ("control.json",),
    "actuator": ("actuator.json",),
}

STAGE_SOURCE_FILES: dict[str, tuple[str, ...]] = {
    "geometry": ("afs_wing/pipeline/stages/geometry.py",),
    "section_properties": (
        "afs_wing/pipeline/stages/section_properties.py",
        "afs_wing/schema/wing.py",
    ),
    "structure_modal": (
        "afs_wing/pipeline/stages/structure_modal.py",
        "02-analytical/src/pipeline/modal_pipeline.py",
        "02-analytical/src/analytical/rayleigh_ritz.py",
        "02-analytical/src/analytical/analytical.py",
        "01-structure/src/structure/beam_fe.py",
        "01-structure/src/structure/mystran_model.py",
        "common/wing_runtime.py",
        "common/mode_labeling.py",
        "common/thesis_data.py",
        "common/output_paths.py",
    ),
    "aero": ("afs_wing/pipeline/stages/stubs.py",),
    "flutter": ("afs_wing/pipeline/stages/stubs.py",),
    "control": ("afs_wing/pipeline/stages/stubs.py",),
    "actuator": ("afs_wing/pipeline/stages/stubs.py",),
}


def _config_slice(stage: str, config: WingConfig) -> dict[str, Any]:
    if stage == "geometry":
        return {"planform": config.planform.model_dump(), "airfoil": [a.model_dump() for a in config.airfoil]}
    if stage == "section_properties":
        return {"spars": [s.model_dump() for s in config.spars]}
    if stage == "structure_modal":
        return {
            "sections_from_spars": [s.model_dump() for s in config.spars],
            "point_masses": [p.model_dump() for p in config.point_masses],
            "actuator": config.actuator.model_dump(),
            "boundary": config.boundary.model_dump(),
            "analysis": config.analysis.model_dump(),
        }
    if stage in ("aero", "flutter", "control", "actuator"):
        return {"meta": config.meta.model_dump(), "flow": config.flow.model_dump()}
    return {}


def _sources_hash(stage: str) -> str:
    h = hashlib.sha256()
    for rel in STAGE_SOURCE_FILES.get(stage, ()):
        path = REPO_ROOT / rel
        h.update(rel.encode())
        h.update(sha256_file(path).encode())
    return h.hexdigest()


def _upstream_output_hash(upstream: dict[str, Path]) -> dict[str, str]:
    out: dict[str, str] = {}
    for name, stage_dir in upstream.items():
        markers = STAGE_OUTPUT_MARKERS.get(name, ())
        h = hashlib.sha256()
        for marker in markers:
            p = stage_dir / marker
            h.update(marker.encode())
            if p.is_file():
                h.update(sha256_file(p).encode())
            else:
                h.update(b"missing")
        out[name] = h.hexdigest()
    return out


def stage_inputs_hash(stage: str, config: WingConfig, upstream: dict[str, Path]) -> str:
    return sha256_json(
        {
            "stage": stage,
            "config_slice": _config_slice(stage, config),
            "sources_sha256": _sources_hash(stage),
            "upstream_outputs": _upstream_output_hash(upstream),
        }
    )


def stage_outputs_present(stage: str, stage_dir: Path) -> bool:
    return all((stage_dir / marker).is_file() for marker in STAGE_OUTPUT_MARKERS.get(stage, ()))