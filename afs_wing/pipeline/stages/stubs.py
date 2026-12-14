"""Placeholder stages for unimplemented capabilities."""

from __future__ import annotations

from pathlib import Path

from afs_wing.pipeline.outputs import StubStageOutput
from afs_wing.schema.wing import WingConfig


def run_stub(stage: str, _config: WingConfig, _upstream: dict[str, Path], out_dir: Path) -> StubStageOutput:
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = StubStageOutput(message=f"{stage} not implemented in PR 1b.")
    (out_dir / f"{stage}.json").write_text(payload.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return payload