#!/usr/bin/env bash
# Publish build/pdfs/*.pdf to the gh-pages branch via SSH deploy key (main/manual only).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PDF_DIR="${ROOT}/build/pdfs"
REPO_SSH="git@github.com:heavenly-tech/afs-wing.git"

if [ -z "${DEPLOY_KEY:-}" ]; then
  echo "no deploy key, skipping"
  exit 0
fi

if ! ls "${PDF_DIR}"/*.pdf >/dev/null 2>&1; then
  echo "No PDFs in ${PDF_DIR}; run make pdfs first" >&2
  exit 1
fi

export GIT_SSH_COMMAND="ssh -i ${HOME}/.ssh/id_ed25519 -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes"

mkdir -p "${HOME}/.ssh"
chmod 700 "${HOME}/.ssh"
umask 077
printf '%s\n' "${DEPLOY_KEY}" > "${HOME}/.ssh/id_ed25519"
chmod 600 "${HOME}/.ssh/id_ed25519"

touch "${HOME}/.ssh/known_hosts"
ssh-keyscan -t ed25519 github.com >> "${HOME}/.ssh/known_hosts"

WORKDIR="$(mktemp -d)"
trap 'rm -rf "${WORKDIR}"' EXIT

if git clone --depth 1 --branch gh-pages "${REPO_SSH}" "${WORKDIR}/pages" 2>/dev/null; then
  :
else
  mkdir -p "${WORKDIR}/pages"
  git -C "${WORKDIR}/pages" init -b gh-pages
  git -C "${WORKDIR}/pages" remote add origin "${REPO_SSH}"
fi

mkdir -p "${WORKDIR}/pages/pdfs"
cp "${PDF_DIR}"/*.pdf "${WORKDIR}/pages/pdfs/"
cat > "${WORKDIR}/pages/index.html" <<'HTML'
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>afs-wing reports</title></head>
<body>
<h1>afs-wing component reports</h1>
<ul>
<li><a href="pdfs/00-cad.pdf">00-cad</a></li>
<li><a href="pdfs/01-structure.pdf">01-structure</a></li>
<li><a href="pdfs/02-analytical.pdf">02-analytical</a></li>
<li><a href="pdfs/03-aero.pdf">03-aero</a></li>
<li><a href="pdfs/04-flutter.pdf">04-flutter</a></li>
<li><a href="pdfs/05-control.pdf">05-control</a></li>
<li><a href="pdfs/06-actuator.pdf">06-actuator</a></li>
</ul>
</body>
</html>
HTML

git -C "${WORKDIR}/pages" config user.email "ci@woodpecker.local"
git -C "${WORKDIR}/pages" config user.name "Woodpecker CI"
git -C "${WORKDIR}/pages" add pdfs index.html
git -C "${WORKDIR}/pages" diff --staged --quiet && { echo "No gh-pages changes"; exit 0; }
git -C "${WORKDIR}/pages" commit -m "Publish PDFs from ${CI_COMMIT_SHA:-local}"
git -C "${WORKDIR}/pages" push origin gh-pages
echo "Published PDFs to gh-pages branch"