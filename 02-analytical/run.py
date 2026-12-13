#!/usr/bin/env python3
"""Entry point for Stage 1 analytical + structural modal pipeline (02-analytical)."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
STRUCT_SRC = ROOT / "01-structure" / "src"
ANALYTICAL_SRC = Path(__file__).resolve().parent / "src"
for p in (ROOT, STRUCT_SRC, ANALYTICAL_SRC):
    p_str = str(p)
    if p_str not in sys.path:
        sys.path.insert(0, p_str)

from pipeline.modal_pipeline import main

if __name__ == "__main__":
    main()