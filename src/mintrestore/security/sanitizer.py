"""Sensitive-data exclusion filter and path-traversal validator."""

import fnmatch
import os
from pathlib import Path
import re

from mintrestore.core.exceptions import SecurityValidationError


SENSITIVE_FILENAMES = {
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
    "authorized_keys",
    "known_hosts",
    "cookies.sqlite",
    "key4.db",
    "logins.json",
    "cert9.db",
    ".netrc",
    ".git-credentials",
    "gh-hosts.yml",
    "hosts.yml",
}

SENSITIVE_DIRS = {
    ".ssh",
    ".gnupg",
    "keyrings",
    "kwalletd",
}

SECRET_LINE_PATTERN = re.compile(
    r"(ghp_[A-Za-z0-9_]{20,}|gho_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"AIza[0-9A-Za-z\-_]{20,}|sk-[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)",
    re.MULTILINE,
)


def is_sensitive_path(path: Path, extra_patterns: list[str] | None = None) -> bool:
    """Return True if path matches default or custom sensitive-file exclusions."""
    parts = set(path.parts)
    if parts & SENSITIVE_DIRS:
        return True
    name = path.name
    if name in SENSITIVE_FILENAMES:
        return True
    patterns = extra_patterns or []
    for pat in patterns:
        if fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(str(path), pat):
            return True
    return False


def validate_safe_subpath(root: Path, candidate: Path) -> Path:
    """Ensure candidate resolves inside root to prevent path traversal without dereferencing leaf symlinks."""
    resolved_root = root.resolve()
    raw_target = candidate if candidate.is_absolute() else (resolved_root / candidate)
    normalized_target = Path(os.path.abspath(raw_target))
    try:
        normalized_target.relative_to(resolved_root)
    except ValueError as exc:
        raise SecurityValidationError(
            f"Path escapes target root {resolved_root}: {candidate}"
        ) from exc
    return normalized_target


def redact_secrets(text: str) -> str:
    """Redact credential/token patterns from text before writing logs or manifests."""
    return SECRET_LINE_PATTERN.sub("[REDACTED_SECRET]", text)


def audit_directory_for_secrets(root: Path) -> list[str]:
    """Scan staged backup files for accidental secret filenames or token patterns."""
    findings: list[str] = []
    if not root.exists():
        return findings
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts or not path.is_file() or path.is_symlink():
            continue
        if is_sensitive_path(path):
            findings.append(f"sensitive_filename:{path.relative_to(root)}")
            continue
        if path.stat().st_size <= 2 * 1024 * 1024:
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            if SECRET_LINE_PATTERN.search(content):
                findings.append(f"secret_token_pattern:{path.relative_to(root)}")
    return findings

