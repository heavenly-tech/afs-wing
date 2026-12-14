#!/usr/bin/env bash
# Assemble dist/ and rsync to afs-wing.heavenly.cl (main push only; write-only rrsync).
set -euo pipefail
set +x

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PDF_DIR="${ROOT}/build/pdfs"
DIST="${ROOT}/dist"

if [[ -z "${DEPLOY_KEY:-}" ]]; then
  echo "site_deploy_key not set, skipping report deploy"
  exit 0
fi

if ! ls "${PDF_DIR}"/*.pdf >/dev/null 2>&1; then
  echo "No PDFs in ${PDF_DIR}; run make pdfs first" >&2
  exit 1
fi

rm -rf "${DIST}"
mkdir -p "${DIST}/reports"
cp "${PDF_DIR}"/*.pdf "${DIST}/reports/"

cat > "${DIST}/index.html" <<'HTML'
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>afs-wing reports</title>
</head>
<body>
  <h1>afs-wing reports</h1>
  <p>Published from the <code>main</code> branch.</p>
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

KEY="$(mktemp)"
KNOWN_HOSTS="$(mktemp)"
trap 'rm -f "${KEY}" "${KNOWN_HOSTS}"; unset DEPLOY_KEY' EXIT

umask 077
printf '%s\n' "${DEPLOY_KEY}" > "${KEY}"
chmod 600 "${KEY}"
unset DEPLOY_KEY

printf '%s\n' 'afs-wing.heavenly.cl ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGg6JmAVXzVkUmqpmvP0Zl8gYSqF0YrqCJ+XDapaWJXz' > "${KNOWN_HOSTS}"
chmod 600 "${KNOWN_HOSTS}"

cd "${ROOT}"
# --delete replaces the whole web root on the server; any future site build must ship reports/ too.
rsync -rlt --delete --chmod=D755,F644 \
  -e "ssh -i ${KEY} -o UserKnownHostsFile=${KNOWN_HOSTS}" \
  dist/ afswing-deploy@afs-wing.heavenly.cl:/

echo "Published dist/ to afs-wing.heavenly.cl"