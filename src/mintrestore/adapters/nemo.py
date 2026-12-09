"""Nemo file manager and desktop icon preferences adapter."""

from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset


class NemoAdapter(BaseAdapter):
    """Captures and restores Nemo file manager preferences, actions, and scripts."""

    name = "nemo"
    category = "desktop"
    description = "Nemo file manager preferences, custom actions, and scripts"

    DCONF_REL = Path("desktop/nemo-dconf.ini")

    def _paths(self) -> list[tuple[Path, Path]]:
        return [
            (self.home / ".local" / "share" / "nemo" / "actions", Path("desktop/nemo-actions")),
            (self.home / ".local" / "share" / "nemo" / "scripts", Path("desktop/nemo-scripts")),
            (self.home / ".config" / "nemo", Path("desktop/nemo-config")),
        ]

    def detect(self) -> bool:
        return any(src.exists() for src, _ in self._paths())

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        for src, prefix in self._paths():
            if src.exists():
                self.collect_path(src, prefix, backup_root, result, previous_hashes)

        rc, out, _ = self.run_cmd(["dconf", "dump", "/org/nemo/"])
        if rc == 0 and out.strip():
            dst = backup_root / self.DCONF_REL
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(out, encoding="utf-8")
            result.assets.append(
                BackupAsset(
                    category=self.category,
                    adapter=self.name,
                    relative_path=self.DCONF_REL.as_posix(),
                    target_path="dconf:/org/nemo/",
                    sha256=sha256_file(dst),
                    size_bytes=dst.stat().st_size,
                )
            )
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        file_assets = [a for a in assets if not a.target_path.startswith("dconf:")]
        restored = super().restore(backup_root, file_assets, dry_run=dry_run)
        for asset in assets:
            if asset.target_path == "dconf:/org/nemo/":
                src = backup_root / asset.relative_path
                if src.exists():
                    if not dry_run:
                        self.run_cmd(["dconf", "load", "/org/nemo/"], stdin_text=src.read_text(encoding="utf-8"))
                    restored.append("dconf:/org/nemo/")
        return restored
