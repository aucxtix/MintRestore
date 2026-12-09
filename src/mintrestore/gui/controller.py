"""Shared GUI controller separating UI presentation from backup/restore engines."""

from dataclasses import dataclass
from pathlib import Path
import threading
from typing import Callable

from mintrestore.backup.engine import BackupEngine
from mintrestore.cli.main import build_default_adapters
from mintrestore.compatibility.matrix import CompatibilityItem, evaluate_compatibility
from mintrestore.core.config import AppPaths, UserSettings
from mintrestore.core.manifest import BackupManifest
from mintrestore.core.reports import generate_backup_report, generate_restore_report
from mintrestore.database.store import MetadataStore
from mintrestore.detection.desktop import detect_desktop
from mintrestore.detection.system import detect_system
from mintrestore.github.auth import check_gh_auth
from mintrestore.github.sync import GitBackupSync
from mintrestore.logging.logger import setup_logger
from mintrestore.restore.engine import RestoreEngine


@dataclass
class DashboardSnapshot:
    """Real-time dashboard metrics derived from host & local SQLite metadata."""

    os_label: str
    de_label: str
    last_backup_date: str
    last_backup_tag: str
    backup_size_label: str
    detected_apps_count: int
    saved_configs_count: int
    repo_status: str


class GuiController:
    """Thread-safe facade used by both GTK4 and GTK3 MintRestore frontends."""

    def __init__(self, paths: AppPaths | None = None) -> None:
        self.paths = paths or AppPaths()
        self.paths.ensure_dirs()
        self.settings = UserSettings.load(self.paths)
        self.logger, self.log_handler = setup_logger(self.paths.log_file, name="mintrestore.gui")
        self.adapters = build_default_adapters(self.paths.home, self.settings, self.logger)

    def get_dashboard(self) -> DashboardSnapshot:
        sys_info = detect_system()
        de_info = detect_desktop()
        scan_map = {a.name: a.detect() for a in self.adapters}
        db = MetadataStore(self.paths.db_path)
        rows = db.list_backups(limit=1)
        auth = check_gh_auth()

        if rows:
            latest = rows[0]
            last_date = latest.created_at
            last_tag = latest.version_tag
            size_mb = latest.total_bytes / (1024 * 1024)
            size_label = f"{size_mb:.2f} MB"
            saved_cnt = latest.total_files
        else:
            last_date = "Never"
            last_tag = "None"
            size_label = "0.00 MB"
            saved_cnt = 0

        repo_label = (
            f"{self.settings.github_repo} ({'ready' if auth.authenticated else 'auth required'})"
            if self.settings.github_repo
            else f"Local ({self.settings.backup_dir})"
        )
        return DashboardSnapshot(
            os_label=f"{sys_info.distro_name} {sys_info.distro_version} ({sys_info.architecture})",
            de_label=f"{de_info.desktop_env.title()} {de_info.cinnamon_version}".strip(),
            last_backup_date=last_date,
            last_backup_tag=last_tag,
            backup_size_label=size_label,
            detected_apps_count=sum(1 for v in scan_map.values() if v),
            saved_configs_count=saved_cnt,
            repo_status=repo_label,
        )

    def list_categories(self) -> list[tuple[str, str, bool]]:
        """Return (category, adapter_description, detected) tuples."""
        seen: dict[str, tuple[str, bool]] = {}
        for adp in self.adapters:
            det = adp.detect()
            if adp.category not in seen:
                seen[adp.category] = (adp.description, det)
            else:
                desc, prev_det = seen[adp.category]
                seen[adp.category] = (desc, prev_det or det)
        return [(cat, desc, det) for cat, (desc, det) in seen.items()]

    def run_backup(self, categories: list[str] | None, dry_run: bool = False, push: bool = False) -> BackupManifest:
        bkp_dir = Path(self.settings.backup_dir)
        engine = BackupEngine(self.paths, self.settings, self.adapters, self.logger)
        manifest = engine.run(categories=categories, backup_dir=bkp_dir, dry_run=dry_run)
        if not dry_run:
            generate_backup_report(manifest, bkp_dir / "reports")
            if push:
                sync = GitBackupSync(bkp_dir, self.settings.max_file_size_mb, self.settings.enable_git_lfs)
                sync.commit_snapshot(manifest.version_tag)
                sync.push()
        return manifest

    def load_backup_items(self, repo_url: str = "") -> tuple[BackupManifest | None, list[str]]:
        bkp_dir = Path(self.settings.backup_dir)
        if repo_url:
            url = repo_url if "://" in repo_url or repo_url.startswith("git@") else f"https://github.com/{repo_url}.git"
            GitBackupSync(bkp_dir).clone_or_pull(url)
        mpath = bkp_dir / "metadata" / "backup-manifest.json"
        if not mpath.exists():
            return None, []
        manifest = BackupManifest.load(mpath)
        versions = GitBackupSync(bkp_dir).list_versions()
        return manifest, versions

    def run_restore(
        self,
        categories: list[str] | None,
        dry_run: bool = True,
        with_packages: bool = False,
    ) -> tuple[str, list[str]]:
        bkp_dir = Path(self.settings.backup_dir)
        engine = RestoreEngine(self.paths, self.settings, self.adapters, self.logger)
        res = engine.execute(bkp_dir, categories=categories, dry_run=dry_run, with_packages=with_packages)
        report = generate_restore_report(res, bkp_dir / "reports" if not dry_run else None)
        return report, res.restored_items

    def read_latest_report(self) -> str:
        rep = Path(self.settings.backup_dir) / "reports" / "latest-backup-report.md"
        return rep.read_text(encoding="utf-8") if rep.exists() else "No backup report generated yet."

    def check_compatibility(self) -> list[CompatibilityItem]:
        manifest, _ = self.load_backup_items()
        if manifest is None:
            return []
        return evaluate_compatibility(manifest, detect_system(), detect_desktop())

    def save_settings(self, **kwargs) -> None:
        for k, v in kwargs.items():
            if hasattr(self.settings, k):
                setattr(self.settings, k, v)
        self.settings.save(self.paths)

    @staticmethod
    def run_async(fn: Callable[[], object], on_done: Callable[[object, Exception | None], None]) -> None:
        def _worker() -> None:
            try:
                res = fn()
                on_done(res, None)
            except Exception as exc:
                on_done(None, exc)

        threading.Thread(target=_worker, daemon=True).start()
