#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

echo "[MintRestore Check] Compiling Python modules..."
python3 -m compileall -q src tests

echo "[MintRestore Check] Running full unittest suite..."
PYTHONPATH="${REPO_ROOT}/src" python3 -m unittest discover -s tests -v

echo "[MintRestore Check] Validating shell script syntax..."
bash -n scripts/bootstrap.sh scripts/install.sh scripts/check.sh

echo "[MintRestore Check] Commit count: $(git rev-list --count HEAD)"
