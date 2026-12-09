"""Markdown and JSON backup/restore report generators."""

import json
from pathlib import Path

from mintrestore.core.manifest import BackupManifest
from mintrestore.restore.engine import RestoreResult


def generate_backup_report(manifest: BackupManifest, out_dir: Path | None = None) -> str:
    """Generate a Markdown backup report and optionally write MD + JSON reports."""
    lines = [
        f"# MintRestore Backup Report ({manifest.version_tag})",
        "",
        f"- **Created:** {manifest.created_at}",
        f"- **Schema Version:** {manifest.schema_version}",
        f"- **Source OS:** {manifest.system_info.get('distro_name', '')} {manifest.system_info.get('distro_version', '')}",
        f"- **Desktop:** {manifest.desktop_info.get('desktop_env', '')}",
        f"- **Categories:** {', '.join(manifest.categories) or 'none'}",
        f"- **Total Assets:** {len(manifest.assets)} ({manifest.total_bytes} bytes)",
        f"- **Incremental Reused:** {manifest.incremental_reused}",
        f"- **Warnings:** {len(manifest.warnings)}",
        f"- **Skipped Sensitive/Oversized:** {len(manifest.skipped)}",
        "",
        "## Warnings",
        *([f"- {w}" for w in manifest.warnings] or ["- None"]),
        "",
    ]
    md = "\n".join(lines)
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "latest-backup-report.md").write_text(md, encoding="utf-8")
        (out_dir / "latest-backup-report.json").write_text(
            json.dumps(manifest.to_dict(), indent=2) + "\n", encoding="utf-8"
        )
    return md


def generate_restore_report(result: RestoreResult, out_dir: Path | None = None) -> str:
    """Generate a Markdown restore verification report."""
    lines = [
        f"# MintRestore Restore Report ({result.version_tag})",
        "",
        f"- **Status:** {result.status}",
        f"- **Dry Run:** {result.dry_run}",
        f"- **Restored Items:** {len(result.restored_items)}",
        f"- **Verified Paths:** {len(result.verified_paths)}",
        f"- **Failed Items:** {len(result.failed_items)}",
        f"- **Rollback Snapshot:** {result.rollback_snapshot or 'N/A'}",
        "",
    ]
    md = "\n".join(lines)
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "latest-restore-report.md").write_text(md, encoding="utf-8")
    return md
