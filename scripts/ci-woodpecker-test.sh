#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}${PYTHONPATH:+:${PYTHONPATH}}"

export DEBIAN_FRONTEND=noninteractive
export AFS_WING_REQUIRE_MYSTRAN=1
export AFS_WING_VERIFY_MYSTRAN_HZ_ATOL="${AFS_WING_VERIFY_MYSTRAN_HZ_ATOL:-0.30}"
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

make all
python3 "${ROOT}/scripts/measure-mystran-verify-drift.py"
python3 "${ROOT}/scripts/verify-generated-artifacts.py" --self-check
# make results writes committed trees; restore so the wing-thesis Woodpecker step starts clean.
git checkout -- README.md docs/assets \
  02-analytical/results 02-analytical/figures \
  01-structure/results 01-structure/figures 2>/dev/null || true