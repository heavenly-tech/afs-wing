#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}${PYTHONPATH:+:${PYTHONPATH}}"

export DEBIAN_FRONTEND=noninteractive
export AFS_WING_REQUIRE_MYSTRAN=1
# Allow small MYSTRAN Hz drift across aarch64 vs committed baseline bytes.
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

make all
python3 "${ROOT}/scripts/verify-generated-artifacts.py" --self-check
# Legacy make results may touch README; WING=thesis runs pytest git-clean.
git checkout -- README.md 2>/dev/null || true
echo "==> make all WING=thesis"
make all WING=thesis
echo "==> verify-wing-thesis-build"
python3 "${ROOT}/scripts/verify-wing-thesis-build.py"
echo "==> ci-woodpecker-test.sh complete"