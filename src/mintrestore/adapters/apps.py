"""Extensible third-party applications, autostart, and package inventory adapter."""

import json
from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset
from mintrestore.package_managers.apt import AptPackageManager
from mintrestore.package_managers.universal import AppImageInventory, FlatpakManager, SnapManager


class ApplicationsAdapter(BaseAdapter):
    """Captures package inventories (APT/Flatpak/Snap/AppImage) and user autostart configs."""

    name = "applications"
    category = "applications"
    description = "Installed application inventories, autostart entries, and app configs"

    INV_REL = Path("applications/package-inventory.json")

    APP_CONFIG_DIRS = [
        ("htop", Path(".config/htop")),
        ("neovim", Path(".config/nvim")),
        ("gtk-bookmarks", Path(".config/gtk-3.0/bookmarks")),
        ("autostart", Path(".config/autostart")),
    ]

    def detect(self) -> bool:
        return True

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        for label, rel in self.APP_CONFIG_DIRS:
            src = self.home / rel
            if src.exists():
                self.collect_path(src, Path("applications") / label, backup_root, result, previous_hashes)

        managers = [
            AptPackageManager(),
            FlatpakManager(),
            SnapManager(),
            AppImageInventory(home=self.home),
        ]
        inventory: dict = {}
        for mgr in managers:
            if mgr.is_available():
                inv = mgr.export_inventory()
                inventory[mgr.name] = {
                    "packages": [p.to_dict() for p in inv.packages],
                    "sources": inv.sources,
                }
            else:
                inventory[mgr.name] = {"packages": [], "sources": []}

        result.metadata = inventory
        inv_dst = backup_root / self.INV_REL
        inv_dst.parent.mkdir(parents=True, exist_ok=True)
        inv_dst.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
        result.assets.append(
            BackupAsset(
                category=self.category,
                adapter=self.name,
                relative_path=self.INV_REL.as_posix(),
                target_path="packages:inventory",
                sha256=sha256_file(inv_dst),
                size_bytes=inv_dst.stat().st_size,
            )
        )
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        file_assets = [a for a in assets if a.target_path != "packages:inventory"]
        return super().restore(backup_root, file_assets, dry_run=dry_run)
