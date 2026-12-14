#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export DEBIAN_FRONTEND=noninteractive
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

make test
make results
bash "${ROOT}/scripts/ci-compile-pdfs.sh"