"""Base adapter classes and shared file collection/restoration helpers."""

from dataclasses import dataclass, field
import logging
import os
from pathlib import Path
import shutil
import subprocess

from mintrestore.core.config import UserSettings
from mintrestore.core.fs_utils import copy_preserving_metadata, sha256_file
from mintrestore.core.manifest import BackupAsset
from mintrestore.security.sanitizer import is_sensitive_path, validate_safe_subpath


@dataclass
class AdapterResult:
    """Result returned by a backup adapter scan or collection."""

    adapter: str
    category: str
    assets: list[BackupAsset] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    incremental_reused: int = 0


class BaseAdapter:
    """Shared base class for all MintRestore backup/restore adapters."""

    name: str = "base"
    category: str = "misc"
    description: str = ""

    def __init__(
        self,
        home: Path | None = None,
        settings: UserSettings | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self.home = home or Path.home()
        self.settings = settings or UserSettings()
        self.logger = logger or logging.getLogger("mintrestore.adapter")

    def detect(self) -> bool:
        """Return True if this adapter has relevant configs/assets on the host."""
        return False

    def backup(
        self,
        backup_root: Path,
        previous_hashes: dict[str, str] | None = None,
    ) -> AdapterResult:
        """Collect configuration and assets into backup_root."""
        return AdapterResult(adapter=self.name, category=self.category)

    def restore(
        self,
        backup_root: Path,
        assets: list[BackupAsset],
        dry_run: bool = False,
    ) -> list[str]:
        """Restore backed-up assets cleanly to the target home directory."""
        restored: list[str] = []
        for asset in assets:
            src = validate_safe_subpath(backup_root, Path(asset.relative_path))
            if not src.exists() and not src.is_symlink():
                continue
            dst = self._resolve_target(asset.target_path)
            if not dry_run:
                copy_preserving_metadata(src, dst, preserve_symlink=True)
            restored.append(str(dst))
        return restored

    def _resolve_target(self, target_path: str) -> Path:
        if target_path.startswith("~/"):
            return self.home / target_path[2:]
        return Path(target_path)

    def _to_target_str(self, path: Path) -> str:
        try:
            rel = path.relative_to(self.home)
            return f"~/{rel.as_posix()}"
        except ValueError:
            return str(path)

    def collect_path(
        self,
        source: Path,
        dest_rel_prefix: Path,
        backup_root: Path,
        result: AdapterResult,
        previous_hashes: dict[str, str] | None = None,
    ) -> None:
        """Recursively copy a file or directory into backup_root with safety & incremental checks."""
        if not source.exists() and not source.is_symlink():
            return

        if source.is_file() or source.is_symlink():
            self._collect_single_file(source, dest_rel_prefix, backup_root, result, previous_hashes)
            return

        for root_str, dirs, files in os.walk(source, followlinks=False):
            root_path = Path(root_str)
            dirs[:] = [
                d for d in sorted(dirs)
                if not is_sensitive_path(root_path / d, self.settings.exclude_patterns)
            ]
            for fname in sorted(files):
                fpath = root_path / fname
                rel_sub = fpath.relative_to(source)
                self._collect_single_file(
                    fpath, dest_rel_prefix / rel_sub, backup_root, result, previous_hashes
                )

    def _collect_single_file(
        self,
        fpath: Path,
        rel_path: Path,
        backup_root: Path,
        result: AdapterResult,
        previous_hashes: dict[str, str] | None,
    ) -> None:
        if is_sensitive_path(fpath, self.settings.exclude_patterns):
            result.skipped.append({"path": str(fpath), "reason": "sensitive_or_excluded"})
            return

        max_bytes = self.settings.max_file_size_mb * 1024 * 1024
        is_link = fpath.is_symlink()
        size = 0 if is_link else fpath.stat().st_size
        if size > max_bytes:
            result.skipped.append({"path": str(fpath), "reason": f"exceeds_{self.settings.max_file_size_mb}mb"})
            return

        dst = validate_safe_subpath(backup_root, rel_path)
        sha = "symlink" if is_link else sha256_file(fpath)
        rel_key = rel_path.as_posix()

        if previous_hashes and previous_hashes.get(rel_key) == sha and dst.exists():
            result.incremental_reused += 1
        else:
            copy_preserving_metadata(fpath, dst, preserve_symlink=True)

        result.assets.append(
            BackupAsset(
                category=self.category,
                adapter=self.name,
                relative_path=rel_key,
                target_path=self._to_target_str(fpath),
                sha256=sha,
                size_bytes=size,
                mode=0o777 if is_link else (fpath.stat().st_mode & 0o777),
                is_symlink=is_link,
                symlink_target=os.readlink(fpath) if is_link else "",
            )
        )

    @staticmethod
    def run_cmd(cmd: list[str], stdin_text: str | None = None) -> tuple[int, str, str]:
        """Run a system command safely if its binary exists."""
        if not shutil.which(cmd[0]):
            return 127, "", f"{cmd[0]} not found"
        res = subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        return res.returncode, res.stdout, res.stderr
