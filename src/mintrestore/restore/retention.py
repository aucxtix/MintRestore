"""Retention pruning helpers for rollback snapshots and temporary artifacts."""

from pathlib import Path
import shutil


def prune_old_rollbacks(rollback_root: Path, keep: int = 5) -> list[str]:
    """Delete oldest rollback snapshot directories beyond the retention count."""
    if not rollback_root.exists() or keep < 1:
        return []
    snaps = sorted(
        (p for p in rollback_root.iterdir() if p.is_dir()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed: list[str] = []
    for old in snaps[keep:]:
        shutil.rmtree(old, ignore_errors=True)
        removed.append(str(old))
    return removed
