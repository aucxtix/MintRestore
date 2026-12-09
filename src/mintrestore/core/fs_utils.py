"""Filesystem safety helpers: hashing, disk-space checks, permissions, and symlinks."""

import hashlib
import os
from pathlib import Path
import shutil

from mintrestore.core.exceptions import BackupError


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_disk_space(target_dir: Path, required_bytes: int, safety_margin_mb: int = 25) -> None:
    """Verify sufficient free disk space exists before writing files."""
    probe = target_dir if target_dir.exists() else target_dir.parent
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    usage = shutil.disk_usage(probe)
    needed = required_bytes + safety_margin_mb * 1024 * 1024
    if usage.free < needed:
        raise BackupError(
            f"Insufficient disk space at {probe}: free={usage.free}B, needed={needed}B"
        )


def copy_preserving_metadata(src: Path, dst: Path, preserve_symlink: bool = True) -> None:
    """Copy a file or symlink cleanly while preserving mode bits."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        dst.unlink()
    if preserve_symlink and src.is_symlink():
        os.symlink(os.readlink(src), dst)
        return
    shutil.copy2(src, dst)


def directory_size(path: Path) -> int:
    """Return total byte size of regular files under path."""
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    total = 0
    for item in path.rglob("*"):
        if item.is_file() and not item.is_symlink():
            total += item.stat().st_size
    return total
