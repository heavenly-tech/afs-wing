#!/usr/bin/env bash
# Publish build/pdfs/*.pdf + index.html to the self-hosted report site (main push only).
#
# TODO(infra): configure Woodpecker secret `afs_wing_publish_secret` (SSH private key)
# and set pipeline environment variables:
#   AFS_WING_PUBLISH_HOST  — e.g. afs-wing.heavenly.cl
#   AFS_WING_PUBLISH_USER  — SSH user on the host
#   AFS_WING_PUBLISH_PATH  — destination directory (reports/ under web root)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PDF_DIR="${ROOT}/build/pdfs"
STAGING="${ROOT}/build/publish"

if [[ -z "${AFS_WING_PUBLISH_SECRET:-}" ]]; then
  echo "no afs_wing_publish_secret, skipping report deploy"
  exit 0
fi

HOST="${AFS_WING_PUBLISH_HOST:-TODO_SET_AFS_WING_PUBLISH_HOST}"
USER="${AFS_WING_PUBLISH_USER:-TODO_SET_AFS_WING_PUBLISH_USER}"
REMOTE_PATH="${AFS_WING_PUBLISH_PATH:-TODO_SET_AFS_WING_PUBLISH_PATH}"

if [[ "${HOST}" == TODO_* ]] || [[ "${USER}" == TODO_* ]] || [[ "${REMOTE_PATH}" == TODO_* ]]; then
  echo "AFS_WING_PUBLISH_HOST/USER/PATH not configured (still TODO placeholders), skipping"
  exit 0
fi

if ! ls "${PDF_DIR}"/*.pdf >/dev/null 2>&1; then
  echo "No PDFs in ${PDF_DIR}; run make pdfs first" >&2
  exit 1
fi

mkdir -p "${STAGING}/reports"
cp "${PDF_DIR}"/*.pdf "${STAGING}/reports/"

cat > "${STAGING}/index.html" <<'HTML'
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>afs-wing reports</title>
</head>
<body>
  <h1>afs-wing reports</h1>
  <p>Published from <code>main</code> by Woodpecker (<a href="https://github.com/heavenly-tech/afs-wing">heavenly-tech/afs-wing</a>).</p>
  <ul>
    <li><a href="reports/00-cad.pdf">00-cad — Wing geometry</a></li>
    <li><a href="reports/01-structure.pdf">01-structure — Beam FE / MYSTRAN</a></li>
    <li><a href="reports/02-analytical.pdf">02-analytical — Rayleigh–Ritz modal analysis</a></li>
    <li><a href="reports/03-aero.pdf">03-aero — Generalized aerodynamics</a></li>
    <li><a href="reports/04-flutter.pdf">04-flutter — Flutter boundary</a></li>
    <li><a href="reports/05-control.pdf">05-control — Controller comparison</a></li>
    <li><a href="reports/06-actuator.pdf">06-actuator — Actuator limits</a></li>
  </ul>
</body>
</html>
HTML

export GIT_SSH_COMMAND="ssh -i ${HOME}/.ssh/afs_wing_deploy -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
mkdir -p "${HOME}/.ssh"
chmod 700 "${HOME}/.ssh"
umask 077
printf '%s\n' "${AFS_WING_PUBLISH_SECRET}" > "${HOME}/.ssh/afs_wing_deploy"
chmod 600 "${HOME}/.ssh/afs_wing_deploy"

DEST="${USER}@${HOST}:${REMOTE_PATH}/"
echo "Syncing reports to ${DEST}"
rsync -az --delete \
  -e "ssh -i ${HOME}/.ssh/afs_wing_deploy -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new" \
  "${STAGING}/" "${DEST}"

echo "Published reports to https://${HOST}/"