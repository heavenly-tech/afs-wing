#!/usr/bin/env bash
set -euo pipefail

# Build and install MYSTRAN 19.0.0 from source into a prefix directory.
# Usage: scripts/install-mystran.sh [PREFIX]
# Requires: git, cmake, gfortran, g++

PREFIX="${1:-/usr/local}"
TAG="19.0.0"
REPO_URL="https://github.com/MystranSolver/MYSTRANSolver.git"
WORK_DIR="$(mktemp -d)"

cleanup() {
    rm -rf "$WORK_DIR"
}
trap cleanup EXIT

echo "Cloning MYSTRAN tag ${TAG} into ${WORK_DIR}/MYSTRANSolver..."
git clone --depth 1 --branch "${TAG}" "${REPO_URL}" "${WORK_DIR}/MYSTRANSolver"

echo "Configuring MYSTRAN with CMake..."
CMAKE_C_COMPILER="${CC:-gcc}"
CMAKE_CXX_COMPILER="${CXX:-g++}"
CMAKE_Fortran_COMPILER="${FC:-gfortran}"
cmake -S "${WORK_DIR}/MYSTRANSolver" -B "${WORK_DIR}/build" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="${PREFIX}" \
    -DCMAKE_C_COMPILER="${CMAKE_C_COMPILER}" \
    -DCMAKE_CXX_COMPILER="${CMAKE_CXX_COMPILER}" \
    -DCMAKE_Fortran_COMPILER="${CMAKE_Fortran_COMPILER}"

echo "Building MYSTRAN..."
JOBS="${CMAKE_BUILD_PARALLEL_LEVEL:-2}"
cmake --build "${WORK_DIR}/build" -j "${JOBS}"

echo "Installing MYSTRAN to ${PREFIX}/bin/mystran..."
mkdir -p "${PREFIX}/bin"

BIN_PATH=""
for search_dir in "${WORK_DIR}/MYSTRANSolver/Binaries" "${WORK_DIR}/build"; do
    if [ ! -d "${search_dir}" ]; then
        continue
    fi
    for direct in "${search_dir}/mystran" "${search_dir}/MYSTRAN"; do
        if [ -f "${direct}" ] && [ -x "${direct}" ]; then
            BIN_PATH="${direct}"
            break 2
        fi
    done
    candidate="$(find "${search_dir}" -type f -executable \( -name 'mystran' -o -name 'MYSTRAN' \) -print -quit 2>/dev/null || true)"
    if [ -n "${candidate}" ]; then
        BIN_PATH="${candidate}"
        break
    fi
done

if [ -z "${BIN_PATH}" ]; then
    echo "ERROR: could not find built mystran executable in ${WORK_DIR}/MYSTRANSolver/Binaries or ${WORK_DIR}/build" >&2
    exit 1
fi

echo "Found MYSTRAN binary at ${BIN_PATH}"
install -m 0755 "${BIN_PATH}" "${PREFIX}/bin/mystran"

if [ ! -x "${PREFIX}/bin/mystran" ]; then
    echo "ERROR: mystran binary was not installed to ${PREFIX}/bin/mystran" >&2
    exit 1
fi

echo "Installed MYSTRAN ${TAG} to ${PREFIX}/bin/mystran"
