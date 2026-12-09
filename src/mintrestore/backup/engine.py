"""Selective, incremental backup engine orchestrating all adapters."""

from datetime import datetime, timezone
import logging
from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.config import AppPaths, UserSettings
from mintrestore.core.fs_utils import ensure_disk_space
from mintrestore.core.manifest import BackupManifest
from mintrestore.database.store import MetadataStore
from mintrestore.detection.desktop import detect_desktop
from mintrestore.detection.system import detect_system


class BackupEngine:
    """Scans the system, runs selected adapters, and emits versioned manifests."""

    def __init__(
        self,
        paths: AppPaths,
        settings: UserSettings,
        adapters: list[BaseAdapter],
        logger: logging.Logger | None = None,
    ) -> None:
        self.paths = paths
        self.settings = settings
        self.adapters = adapters
        self.logger = logger or logging.getLogger("mintrestore.backup")

    def scan(self) -> dict[str, bool]:
        """Return availability map of adapter_name -> detected."""
        return {adapter.name: adapter.detect() for adapter in self.adapters}

    def run(
        self,
        categories: list[str] | None = None,
        backup_dir: Path | None = None,
        version_tag: str = "",
        dry_run: bool = False,
    ) -> BackupManifest:
        """Execute a selective incremental backup and persist manifest + SQLite metadata."""
        target_dir = backup_dir or Path(self.settings.backup_dir)
        ensure_disk_space(target_dir, 5 * 1024 * 1024)

        manifest_path = target_dir / "metadata" / "backup-manifest.json"
        previous_hashes: dict[str, str] = {}
        if manifest_path.exists():
            try:
                prev = BackupManifest.load(manifest_path)
                previous_hashes = {a.relative_path: a.sha256 for a in prev.assets}
            except Exception as exc:
                self.logger.warning("Failed to read previous manifest for incremental check: %s", exc)

        sys_info = detect_system().to_dict()
        de_info = detect_desktop().to_dict()
        selected_cats = set(categories) if categories else None

        manifest = BackupManifest(
            version_tag=version_tag or datetime.now(timezone.utc).strftime("v%Y%m%d-%H%M%S"),
            system_info=sys_info,
            desktop_info=de_info,
        )

        if not dry_run:
            target_dir.mkdir(parents=True, exist_ok=True)
            (target_dir / "metadata").mkdir(parents=True, exist_ok=True)

        work_root = target_dir if not dry_run else (self.paths.state_dir / "dry_run_tmp")
        if dry_run:
            work_root.mkdir(parents=True, exist_ok=True)

        seen_categories: list[str] = []
        for adapter in self.adapters:
            if selected_cats is not None and adapter.category not in selected_cats:
                continue
            if not adapter.detect():
                continue

            self.logger.info("Running backup adapter: %s (%s)", adapter.name, adapter.category)
            res: AdapterResult = adapter.backup(work_root, previous_hashes=previous_hashes)
            manifest.assets.extend(res.assets)
            manifest.warnings.extend(res.warnings)
            manifest.skipped.extend(res.skipped)
            manifest.incremental_reused += res.incremental_reused
            if res.metadata:
                manifest.packages[adapter.name] = res.metadata
            if adapter.category not in seen_categories:
                seen_categories.append(adapter.category)

        manifest.categories = seen_categories
        if not dry_run:
            manifest.save(manifest_path)
            (target_dir / "metadata" / "system-info.json").write_text(
                __import__("json").dumps({"system": sys_info, "desktop": de_info}, indent=2) + "\n",
                encoding="utf-8",
            )
            db = MetadataStore(self.paths.db_path)
            db.record_backup(
                version_tag=manifest.version_tag,
                created_at=manifest.created_at,
                distro=sys_info.get("distro_id", "unknown"),
                desktop_env=de_info.get("desktop_env", "unknown"),
                total_files=len(manifest.assets),
                total_bytes=manifest.total_bytes,
                manifest_path=str(manifest_path),
            )
        return manifest
