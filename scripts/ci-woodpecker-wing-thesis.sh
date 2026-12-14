#!/usr/bin/env bash
# Thesis wing preset: staged pipeline, Typst PDF, Hz drift check vs committed results.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}${PYTHONPATH:+:${PYTHONPATH}}"

export DEBIAN_FRONTEND=noninteractive
export AFS_WING_REQUIRE_MYSTRAN=1
export AFS_WING_VERIFY_MYSTRAN_HZ_ATOL="${AFS_WING_VERIFY_MYSTRAN_HZ_ATOL:-0.05}"
export AFS_WING_VERIFY_MYSTRAN_RTOL="${AFS_WING_VERIFY_MYSTRAN_RTOL:-1e-4}"

apt-get update
apt-get install -y --no-install-recommends \
  make \
  gfortran \
  g++ \
  gcc \
  cmake \
  git \
  ca-certificates \
  curl \
  xz-utils \
  libfreetype6 \
  libpng16-16 \
  fonts-dejavu-core
rm -rf /var/lib/apt/lists/*

python -m pip install --no-cache-dir --upgrade pip
python -m pip install --no-cache-dir -r requirements.txt

# shellcheck source=/dev/null
source "${ROOT}/scripts/ensure-mystran.sh"

bash "${ROOT}/scripts/install-typst.sh" /usr/local

# Shared workspace may still hold edits from the legacy CI step.
git reset --hard HEAD
make all WING=thesis
python3 "${ROOT}/scripts/measure-mystran-verify-drift.py"
python3 "${ROOT}/scripts/verify-wing-thesis-build.py"
ls -la build/thesis/pdfs/