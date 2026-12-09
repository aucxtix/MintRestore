#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_DIR="${HOME}/.local/bin"
APP_DIR="${HOME}/.local/share/applications"

mkdir -p "${BIN_DIR}" "${APP_DIR}"

cat > "${BIN_DIR}/mintrestore" <<EOF
#!/usr/bin/env bash
PYTHONPATH="${REPO_ROOT}/src" exec python3 -m mintrestore.cli.main "\$@"
EOF
chmod +x "${BIN_DIR}/mintrestore"

cp "${REPO_ROOT}/packaging/mintrestore.desktop" "${APP_DIR}/mintrestore.desktop"
update-desktop-database "${APP_DIR}" >/dev/null 2>&1 || true

echo "Installed mintrestore CLI to ${BIN_DIR}/mintrestore"
echo "Installed desktop launcher to ${APP_DIR}/mintrestore.desktop"
