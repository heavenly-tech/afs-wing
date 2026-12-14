"""Staged wing analysis pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from afs_wing.loaders import load_wing_config
from afs_wing.pipeline.manifest import read_manifest, sha256_file, write_manifest
from afs_wing.pipeline.stage_inputs import stage_inputs_hash, stage_outputs_present
from afs_wing.pipeline.stages.geometry import run_geometry
from afs_wing.pipeline.stages.section_properties import run_section_properties
from afs_wing.pipeline.stages.structure_modal import run_structure_modal
from afs_wing.pipeline.stages.stubs import run_stub
from afs_wing.schema.wing import WingConfig

StageFn = Callable[[WingConfig, dict[str, Path], Path], object]

STUB_STAGES = ("aero", "flutter", "control", "actuator")


def _stub_stage(name: str) -> StageFn:
    def _run(config: WingConfig, upstream: dict[str, Path], out_dir: Path) -> object:
        return run_stub(name, config, upstream, out_dir)

    return _run


STAGES: list[tuple[str, StageFn]] = [
    ("geometry", run_geometry),
    ("section_properties", run_section_properties),
    ("structure_modal", run_structure_modal),
    *[(name, _stub_stage(name)) for name in STUB_STAGES],
]


def build_dir(repo_root: Path, wing_config_path: Path) -> Path:
    config = load_wing_config(wing_config_path)
    return repo_root / "build" / config.meta.name


def run_pipeline(repo_root: Path, wing_config_path: Path, *, force: bool = False) -> Path:
    wing_config_path = wing_config_path.resolve()
    config = load_wing_config(wing_config_path)
    root = build_dir(repo_root, wing_config_path)
    root.mkdir(parents=True, exist_ok=True)

    manifest_path = root / "manifest.json"
    manifest = read_manifest(manifest_path)

    upstream: dict[str, Path] = {}
    stage_hashes: dict[str, str] = manifest.get("stage_hashes", {})
    for stage_name, fn in STAGES:
        stage_dir = root / stage_name
        inputs_hash = stage_inputs_hash(stage_name, config, upstream)
        if (
            not force
            and stage_hashes.get(stage_name) == inputs_hash
            and stage_outputs_present(stage_name, stage_dir)
        ):
            upstream[stage_name] = stage_dir
            continue
        fn(config, upstream, stage_dir)
        if not stage_outputs_present(stage_name, stage_dir):
            raise RuntimeError(f"stage {stage_name!r} finished without required outputs in {stage_dir}")
        upstream[stage_name] = stage_dir
        stage_hashes[stage_name] = inputs_hash

    write_manifest(
        manifest_path,
        {
            "wing_config": str(wing_config_path.relative_to(repo_root)),
            "config_sha256": sha256_file(wing_config_path),
            "stage_hashes": stage_hashes,
            "unimplemented_stages": list(STUB_STAGES),
        },
    )
    return root


def main(argv: list[str] | None = None) -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Run afs-wing staged pipeline for a wing YAML preset.")
    parser.add_argument("wing_yaml", type=Path, help="Path to wings/<preset>.yaml")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    out = run_pipeline(args.repo_root, args.wing_yaml, force=args.force)
    print(f"Pipeline complete: {out}")