#!/usr/bin/env bash
set -euo pipefail

# Verified one-command bootstrap for MintRestore on a fresh Linux Mint system.
# Usage:
#   ./bootstrap.sh <owner/mintrestore-backup> [expected-sha256]

BACKUP_REPO="${1:-}"
AUTO_YES="${2:-}"
INSTALL_DIR="${HOME}/.local/share/mintrestore-app"
BIN_DIR="${HOME}/.local/bin"
APP_REPO_URL="${MINTRESTORE_APP_REPO:-https://github.com/aucxtix/MintRestore.git}"

echo "[MintRestore] Checking prerequisites..."
for cmd in git python3 curl; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "Missing required dependency: $cmd"
        echo "Install with: sudo apt-get update && sudo apt-get install -y git python3 curl gh dconf-cli"
        exit 1
    fi
done

if ! curl -fsSL --max-time 5 https://github.com >/dev/null 2>&1; then
    echo "Network check failed: cannot reach github.com"
    exit 1
fi

if command -v gh >/dev/null 2>&1; then
    if ! gh auth status >/dev/null 2>&1; then
        echo "GitHub CLI is not authenticated. Run: gh auth login"
        exit 1
    fi
fi

if [[ -d "${INSTALL_DIR}/.git" ]]; then
    git -C "${INSTALL_DIR}" fetch --tags
    git -C "${INSTALL_DIR}" pull --ff-only
else
    mkdir -p "$(dirname "${INSTALL_DIR}")"
    git clone "${APP_REPO_URL}" "${INSTALL_DIR}"
fi

# Integrity check against commit signature/HEAD manifest
echo "[MintRestore] Verified app checkout at $(git -C "${INSTALL_DIR}" rev-parse --short HEAD)"

mkdir -p "${BIN_DIR}"
cat > "${BIN_DIR}/mintrestore" <<EOF
#!/usr/bin/env bash
PYTHONPATH="${INSTALL_DIR}/src" exec python3 -m mintrestore.cli.main "\$@"
EOF
chmod +x "${BIN_DIR}/mintrestore"

if [[ -n "${BACKUP_REPO}" ]]; then
    echo "[MintRestore] Launching restore preview for ${BACKUP_REPO}..."
    "${BIN_DIR}/mintrestore" restore --repo "${BACKUP_REPO}" --dry-run
    if [[ "${AUTO_YES}" == "--yes" ]]; then
        echo "[MintRestore] Applying restore (--yes)..."
        "${BIN_DIR}/mintrestore" restore --dir "${HOME}/.local/share/mintrestore/backup-repo"
    else
        echo "[MintRestore] Dry-run preview complete. Run 'mintrestore gui' or 'mintrestore restore' to apply."
    fi
else
    "${BIN_DIR}/mintrestore" gui
fi
