#!/usr/bin/env bash
# Populate PATH with a version-keyed MYSTRAN install (arm64-safe). Reuses
# ${REPO_ROOT}/.ci-cache/ when the install script hash matches.
# Intended to be sourced: source scripts/ensure-mystran.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TAG="19.0.0"
ARCH="$(uname -m)"
CACHE_DIR="${ROOT}/.ci-cache/mystran-${TAG}-${ARCH}"
STAMP="${CACHE_DIR}/.install-sh-sha256"
INSTALL_SH="${ROOT}/scripts/install-mystran.sh"

if [[ ! -f "${INSTALL_SH}" ]]; then
  echo "ERROR: missing ${INSTALL_SH}" >&2
  exit 1
fi

HASH="$(sha256sum "${INSTALL_SH}" | awk '{print $1}')"

if [[ -x "${CACHE_DIR}/bin/mystran" && -f "${STAMP}" && "$(cat "${STAMP}")" == "${HASH}" ]]; then
  echo "MYSTRAN cache hit: ${CACHE_DIR}/bin/mystran"
else
  echo "MYSTRAN cache miss — building ${TAG} for ${ARCH} into ${CACHE_DIR}"
  rm -rf "${CACHE_DIR}"
  mkdir -p "${CACHE_DIR}"
  bash "${INSTALL_SH}" "${CACHE_DIR}"
  echo "${HASH}" > "${STAMP}"
fi

export PATH="${CACHE_DIR}/bin:${PATH}"
ENV_FILE="${ROOT}/.woodpecker-path.env"
printf 'export PATH="%s/bin:${PATH}"\n' "${CACHE_DIR}" > "${ENV_FILE}"

if ! command -v mystran >/dev/null; then
  echo "ERROR: mystran not on PATH after install" >&2
  exit 1
fi
mystran -v 2>/dev/null || mystran 2>/dev/null || true
echo "mystran on PATH: $(command -v mystran)"