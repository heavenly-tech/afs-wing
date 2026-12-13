"""Root pytest configuration for afs-wing."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STRUCT_SRC = ROOT / "01-structure" / "src"
ANALYTICAL_SRC = ROOT / "02-analytical" / "src"

for path in (ROOT, STRUCT_SRC, ANALYTICAL_SRC):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)