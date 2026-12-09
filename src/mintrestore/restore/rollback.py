"""Timestamped pre-overwrite backup snapshot and rollback manager."""

from datetime import datetime, timezone
import json
from pathlib import Path

from mintrestore.core.fs_utils import copy_preserving_metadata


class RollbackManager:
    """Saves pre-restore copies of modified files and supports full rollback."""

    def __init__(self, rollback_root: Path) -> None:
        self.rollback_root = rollback_root

    def create_snapshot(self, target_paths: list[Path], label: str = "") -> Path:
        """Copy existing target files into a timestamped rollback directory."""
        stamp = label or datetime.now(timezone.utc).strftime("rollback-%Y%m%d-%H%M%S")
        snap_dir = self.rollback_root / stamp
        snap_dir.mkdir(parents=True, exist_ok=True)

        records: list[dict[str, str]] = []
        for idx, target in enumerate(target_paths):
            if target.exists() or target.is_symlink():
                saved = snap_dir / "files" / f"{idx}_{target.name}"
                copy_preserving_metadata(target, saved, preserve_symlink=True)
                records.append({"original": str(target), "backup": str(saved), "existed": "1"})
            else:
                records.append({"original": str(target), "backup": "", "existed": "0"})

        (snap_dir / "rollback-index.json").write_text(
            json.dumps(records, indent=2) + "\n", encoding="utf-8"
        )
        return snap_dir

    def rollback(self, snap_dir: Path) -> list[str]:
        """Restore files from a rollback snapshot and remove newly created files."""
        index_path = snap_dir / "rollback-index.json"
        if not index_path.exists():
            return []
        records = json.loads(index_path.read_text(encoding="utf-8"))
        restored: list[str] = []
        for rec in records:
            orig = Path(rec["original"])
            if rec["existed"] == "1" and rec["backup"]:
                copy_preserving_metadata(Path(rec["backup"]), orig, preserve_symlink=True)
                restored.append(f"reverted:{orig}")
            elif rec["existed"] == "0" and (orig.exists() or orig.is_symlink()):
                orig.unlink()
                restored.append(f"removed:{orig}")
        return restored
