"""Full restore engine with pre-overwrite snapshot, verification, and rollback."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from pathlib import Path

from mintrestore.adapters.base import BaseAdapter
from mintrestore.core.config import AppPaths, UserSettings
from mintrestore.core.exceptions import RestoreError
from mintrestore.core.manifest import BackupManifest
from mintrestore.database.store import MetadataStore
from mintrestore.package_managers.runner import build_package_install_plan, execute_package_plan
from mintrestore.restore.planner import RestorePlan, build_restore_plan
from mintrestore.restore.retention import prune_old_rollbacks
from mintrestore.restore.rollback import RollbackManager


@dataclass
class RestoreResult:
    """Outcome summary produced by RestoreEngine."""

    version_tag: str
    dry_run: bool
    restored_items: list[str] = field(default_factory=list)
    verified_paths: list[str] = field(default_factory=list)
    failed_items: list[str] = field(default_factory=list)
    rollback_snapshot: str = ""
    status: str = "completed"


class RestoreEngine:
    """Executes safe, verified, rollback-capable environment restoration."""

    def __init__(
        self,
        paths: AppPaths,
        settings: UserSettings,
        adapters: list[BaseAdapter],
        logger: logging.Logger | None = None,
    ) -> None:
        self.paths = paths
        self.settings = settings
        self.adapters = {a.name: a for a in adapters}
        self.logger = logger or logging.getLogger("mintrestore.restore")

    def plan(
        self,
        backup_dir: Path,
        categories: list[str] | None = None,
        adapters: list[str] | None = None,
        dry_run: bool = False,
    ) -> tuple[BackupManifest, RestorePlan]:
        manifest_path = backup_dir / "metadata" / "backup-manifest.json"
        if not manifest_path.exists():
            raise RestoreError(f"Backup manifest not found at {manifest_path}")
        manifest = BackupManifest.load(manifest_path)
        plan = build_restore_plan(
            manifest, home=self.paths.home, categories=categories, adapters=adapters, dry_run=dry_run
        )
        return manifest, plan

    def execute(
        self,
        backup_dir: Path,
        categories: list[str] | None = None,
        adapters: list[str] | None = None,
        dry_run: bool = False,
        with_packages: bool = False,
    ) -> RestoreResult:
        """Apply a restore plan safely with pre-overwrite snapshot and post-restore verification."""
        _, plan = self.plan(backup_dir, categories=categories, adapters=adapters, dry_run=dry_run)
        result = RestoreResult(version_tag=plan.version_tag, dry_run=dry_run)

        rollback_mgr = RollbackManager(self.paths.rollback_dir)
        snap_dir: Path | None = None
        if not dry_run and self.settings.create_pre_restore_snapshot and plan.target_paths:
            snap_dir = rollback_mgr.create_snapshot(plan.target_paths)
            result.rollback_snapshot = str(snap_dir)

        by_adapter: dict[str, list] = {}
        for asset in plan.assets_to_restore:
            by_adapter.setdefault(asset.adapter, []).append(asset)

        try:
            for adapter_name, assets in by_adapter.items():
                adapter = self.adapters.get(adapter_name)
                if not adapter:
                    result.failed_items.append(f"missing_adapter:{adapter_name}")
                    continue
                self.logger.info("Restoring via %s (%d assets, dry_run=%s)", adapter_name, len(assets), dry_run)
                items = adapter.restore(backup_dir, assets, dry_run=dry_run)
                result.restored_items.extend(items)
        except Exception as exc:
            self.logger.error("Restore failed, attempting rollback: %s", exc)
            result.status = "rolled_back"
            result.failed_items.append(str(exc))
            if snap_dir is not None:
                rollback_mgr.rollback(snap_dir)
            raise RestoreError(f"Restore failed and rolled back: {exc}") from exc

        if not dry_run:
            if with_packages:
                inv_path = backup_dir / "applications" / "package-inventory.json"
                pkg_plan = execute_package_plan(build_package_install_plan(inv_path), dry_run=False)
                result.failed_items.extend(pkg_plan.failed)
                result.restored_items.append(f"packages_executed:{pkg_plan.executed}")
            prune_old_rollbacks(self.paths.rollback_dir, keep=self.settings.retention_count)
            for target in plan.target_paths:
                if target.exists() or target.is_symlink():
                    result.verified_paths.append(str(target))
            db = MetadataStore(self.paths.db_path)
            db.record_restore(
                version_tag=plan.version_tag,
                restored_at=datetime.now(timezone.utc).isoformat(),
                dry_run=dry_run,
                restored_count=len(result.restored_items),
                skipped_count=len(result.failed_items),
                rollback_path=result.rollback_snapshot or None,
                status=result.status,
            )

        return result
