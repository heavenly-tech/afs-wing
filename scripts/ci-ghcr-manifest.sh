#!/usr/bin/env bash
# Merge per-arch GHCR images into a multi-arch manifest (crane). Woodpecker tag events only
# (until ghcr_push_token exists; a missing from_secret rejects the whole pipeline at compile).
set -euo pipefail

TOKEN="${GHCR_PUSH_TOKEN:-}"
if [[ -z "${TOKEN}" ]]; then
  echo "no ghcr_push_token, skipping manifest publish"
  exit 0
fi

SHA="${CI_COMMIT_SHA:-}"
if [[ -z "${SHA}" ]]; then
  echo "CI_COMMIT_SHA unset, cannot publish manifest" >&2
  exit 1
fi

IMAGE="ghcr.io/heavenly-tech/afs-wing"
ARM="${IMAGE}:${SHA}-arm64"
AMD="${IMAGE}:${SHA}-amd64"

export PATH="/usr/local/bin:${PATH}"

echo "${TOKEN}" | crane auth login ghcr.io -u heavenly-tech --password-stdin

echo "Waiting for both arch images..."
for i in $(seq 1 30); do
  if crane manifest "${ARM}" >/dev/null 2>&1 && crane manifest "${AMD}" >/dev/null 2>&1; then
    break
  fi
  sleep 10
done

crane manifest "${ARM}" >/dev/null
crane manifest "${AMD}" >/dev/null

TAGS=( "${SHA}" latest )
if [[ -n "${CI_COMMIT_TAG:-}" ]]; then
  TAGS+=( "${CI_COMMIT_TAG}" )
fi

for TAG in "${TAGS[@]}"; do
  crane index append \
    -m "${ARM}" \
    -m "${AMD}" \
    -t "${IMAGE}:${TAG}"
  echo "Published manifest ${IMAGE}:${TAG}"
done