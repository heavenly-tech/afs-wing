"""Structure modal stage: Rayleigh–Ritz, beam FE, MYSTRAN (wired from 02-analytical)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from afs_wing.pipeline.outputs import StructureModalOutput
from afs_wing.schema.wing import WingConfig

REPO_ROOT = Path(__file__).resolve().parents[3]


def run_structure_modal(
    config: WingConfig,
    upstream: dict[str, Path],
    out_dir: Path,
) -> StructureModalOutput:
    from afs_wing.pipeline.outputs import SectionPropertiesOutput as SPO

    sec_root = upstream.get("section_properties")
    if sec_root is None:
        return _fail(out_dir, "section_properties stage output missing")

    sec_file = sec_root / "section_properties.json"
    if not sec_file.is_file():
        return _fail(out_dir, "section_properties.json missing")

    sec_data = SPO.model_validate_json(sec_file.read_text(encoding="utf-8"))
    if sec_data.status != "ok" or not sec_data.strips:
        return _fail(out_dir, sec_data.message or "no section strips")

    for p in (REPO_ROOT, REPO_ROOT / "01-structure" / "src", REPO_ROOT / "02-analytical" / "src"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))

    from common import wing_runtime

    wing_runtime.clear()
    wing_runtime.activate_from_config(config, sec_data.strips)

    out_dir.mkdir(parents=True, exist_ok=True)
    prev = os.environ.get("AFS_WING_BUILD_STAGE_ROOT")
    os.environ["AFS_WING_BUILD_STAGE_ROOT"] = str(out_dir)
    try:
        from pipeline.modal_pipeline import run_all

        summary = run_all()
    finally:
        if prev is None:
            os.environ.pop("AFS_WING_BUILD_STAGE_ROOT", None)
        else:
            os.environ["AFS_WING_BUILD_STAGE_ROOT"] = prev
        wing_runtime.clear()

    mys = summary["mystran"]
    status = "ok" if mys["status"] in ("ok", "not_run") else "failed"
    out = StructureModalOutput(
        status=status,
        results_dir=str(out_dir / "results"),
        message=str(mys.get("reason") or ""),
        summary_keys=sorted(summary.keys()),
    )
    (out_dir / "structure_modal.json").write_text(out.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return out


def _fail(out_dir: Path, message: str) -> StructureModalOutput:
    out_dir.mkdir(parents=True, exist_ok=True)
    out = StructureModalOutput(status="not_implemented", message=message)
    (out_dir / "structure_modal.json").write_text(out.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return out