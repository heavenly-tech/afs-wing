#!/usr/bin/env bash
# Build and push one native arch image with Kaniko (unprivileged). Woodpecker tag events only.
# Usage: ci-kaniko-push.sh <arm64|amd64>
set -euo pipefail

ARCH="${1:?usage: ci-kaniko-push.sh arm64|amd64}"
TOKEN="${GHCR_PUSH_TOKEN:-}"

if [[ -z "${TOKEN}" ]]; then
  echo "no ghcr_push_token, skipping image publish for ${ARCH}"
  exit 0
fi

case "${ARCH}" in
  arm64) PLATFORM="linux/arm64" ;;
  amd64) PLATFORM="linux/amd64" ;;
  *)
    echo "unsupported arch label: ${ARCH}" >&2
    exit 1
    ;;
esac

ROOT="${CI_WORKSPACE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
cd "${ROOT}"

SHA="${CI_COMMIT_SHA:-unknown}"
IMAGE="ghcr.io/heavenly-tech/afs-wing"
DEST="${IMAGE}:${SHA}-${ARCH}"

mkdir -p /kaniko/.docker
AUTH_B64="$(printf 'heavenly-tech:%s' "${TOKEN}" | base64 -w0 2>/dev/null || printf 'heavenly-tech:%s' "${TOKEN}" | base64 | tr -d '\n')"
printf '{"auths":{"ghcr.io":{"auth":"%s"}}}' "${AUTH_B64}" > /kaniko/.docker/config.json

echo "Kaniko push ${DEST} (platform ${PLATFORM})"
/kaniko/executor \
  --context "${ROOT}" \
  --dockerfile "${ROOT}/Dockerfile" \
  --destination "${DEST}" \
  --custom-platform "${PLATFORM}" \
  --snapshot-mode=redo