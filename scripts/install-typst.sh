#!/usr/bin/env bash
# Install pinned Typst CLI (arm64 + amd64 Linux).
set -euo pipefail

PREFIX="${1:-/usr/local}"
VERSION="${TYPST_VERSION:-0.13.1}"
ARCH="$(uname -m)"
case "${ARCH}" in
  aarch64|arm64) TYPST_TRIPLE="aarch64-unknown-linux-musl" ;;
  x86_64|amd64) TYPST_TRIPLE="x86_64-unknown-linux-musl" ;;
  *)
    echo "ERROR: unsupported arch ${ARCH}" >&2
    exit 1
    ;;
esac

URL="https://github.com/typst/typst/releases/download/v${VERSION}/typst-${TYPST_TRIPLE}.tar.xz"
WORKDIR="$(mktemp -d)"
trap 'rm -rf "${WORKDIR}"' EXIT

curl -fsSL "${URL}" -o "${WORKDIR}/typst.tar.xz"
tar -xJf "${WORKDIR}/typst.tar.xz" -C "${WORKDIR}"
BIN="$(find "${WORKDIR}" -type f -name typst -perm -111 | head -1)"
install -d "${PREFIX}/bin"
install -m 0755 "${BIN}" "${PREFIX}/bin/typst"
echo "Installed Typst ${VERSION} (${TYPST_TRIPLE}) to ${PREFIX}/bin/typst"
typst --version