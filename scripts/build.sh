#!/usr/bin/env bash
# Full local/CI pipeline: tests, regenerate all results, compile Typst PDFs.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -x .venv/bin/python ]; then
  PYTHON=.venv/bin/python
else
  PYTHON=python3
fi

STAGES=(
  "00-cad"
  "01-structure"
  "02-analytical"
  "03-aero"
  "04-flutter"
  "05-control"
  "06-actuator"
)

echo "==> Running pytest"
make test

echo "==> Regenerating component results"
make results

echo "==> Compiling Typst reports"
make pdfs

echo "==> PDF outputs:"
for stage in "${STAGES[@]}"; do
  pdf="build/pdfs/${stage}.pdf"
  if [[ -f "$pdf" ]]; then
    echo "  $pdf"
  fi
done