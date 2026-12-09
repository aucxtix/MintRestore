"""GTK, Cinnamon, window, custom icon packs, and cursor theme adapter."""

import json
from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset


class ThemesAdapter(BaseAdapter):
    """Backs up actual custom theme/icon/cursor directories and active theme names."""

    name = "themes"
    category = "themes"
    description = "GTK, Cinnamon, window, custom icon packs, and cursor themes"

    META_REL = Path("themes/active-themes.json")

    def _asset_dirs(self) -> list[tuple[Path, Path]]:
        return [
            (self.home / ".themes", Path("themes/dot-themes")),
            (self.home / ".local" / "share" / "themes", Path("themes/local-themes")),
            (self.home / ".icons", Path("icons/dot-icons")),
            (self.home / ".local" / "share" / "icons", Path("icons/local-icons")),
            (self.home / ".config" / "gtk-3.0", Path("themes/gtk-3.0")),
            (self.home / ".config" / "gtk-4.0", Path("themes/gtk-4.0")),
        ]

    def detect(self) -> bool:
        return any(src.exists() for src, _ in self._asset_dirs())

    def _read_gsetting(self, schema: str, key: str) -> str:
        rc, out, _ = self.run_cmd(["gsettings", "get", schema, key])
        return out.strip().strip("'") if rc == 0 else ""

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        for src, prefix in self._asset_dirs():
            if src.exists():
                self.collect_path(src, prefix, backup_root, result, previous_hashes)

        active = {
            "gtk_theme": self._read_gsetting("org.cinnamon.desktop.interface", "gtk-theme"),
            "icon_theme": self._read_gsetting("org.cinnamon.desktop.interface", "icon-theme"),
            "cursor_theme": self._read_gsetting("org.cinnamon.desktop.interface", "cursor-theme"),
            "cinnamon_theme": self._read_gsetting("org.cinnamon.theme", "name"),
            "wm_theme": self._read_gsetting("org.cinnamon.desktop.wm.preferences", "theme"),
        }
        result.metadata = active
        meta_dst = backup_root / self.META_REL
        meta_dst.parent.mkdir(parents=True, exist_ok=True)
        meta_dst.write_text(json.dumps(active, indent=2) + "\n", encoding="utf-8")
        result.assets.append(
            BackupAsset(
                category=self.category,
                adapter=self.name,
                relative_path=self.META_REL.as_posix(),
                target_path="gsettings:themes",
                sha256=sha256_file(meta_dst),
                size_bytes=meta_dst.stat().st_size,
            )
        )
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        file_assets = [a for a in assets if not a.target_path.startswith("gsettings:")]
        restored = super().restore(backup_root, file_assets, dry_run=dry_run)

        if not dry_run:
            # Refresh GTK icon cache for restored custom icon packs
            for icon_base in (self.home / ".icons", self.home / ".local" / "share" / "icons"):
                if icon_base.exists():
                    for pack in icon_base.iterdir():
                        if pack.is_dir() and (pack / "index.theme").exists():
                            self.run_cmd(["gtk-update-icon-cache", "-f", "-t", str(pack)])

        for asset in assets:
            if asset.target_path == "gsettings:themes":
                src = backup_root / asset.relative_path
                if src.exists():
                    active = json.loads(src.read_text(encoding="utf-8"))
                    mappings = [
                        ("org.cinnamon.desktop.interface", "gtk-theme", active.get("gtk_theme", "")),
                        ("org.cinnamon.desktop.interface", "icon-theme", active.get("icon_theme", "")),
                        ("org.gnome.desktop.interface", "icon-theme", active.get("icon_theme", "")),
                        ("org.cinnamon.desktop.interface", "cursor-theme", active.get("cursor_theme", "")),
                        ("org.cinnamon.theme", "name", active.get("cinnamon_theme", "")),
                        ("org.cinnamon.desktop.wm.preferences", "theme", active.get("wm_theme", "")),
                    ]
                    for schema, key, val in mappings:
                        if val:
                            if not dry_run:
                                self.run_cmd(["gsettings", "set", schema, key, val])
                            restored.append(f"{schema}:{key}={val}")
        return restored
