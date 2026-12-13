#!/usr/bin/env bash
# Compile all component report.typ files to build/pdfs/ (Typst only, no Python).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

BUILD_DATE="${BUILD_DATE:-$(date -u +%Y-%m-%d)}"
PDF_DIR="${ROOT}/build/pdfs"
mkdir -p "${PDF_DIR}"

STAGES=(00-cad 01-structure 02-analytical 03-aero 04-flutter 05-control 06-actuator)

for stage in "${STAGES[@]}"; do
  src="${ROOT}/${stage}/report.typ"
  out="${PDF_DIR}/${stage}.pdf"
  echo "Compiling ${src} -> ${out}"
  typst compile --root "${ROOT}" --input "build_date=${BUILD_DATE}" "${src}" "${out}"
done

echo "PDF outputs:"
ls -la "${PDF_DIR}"/*.pdf