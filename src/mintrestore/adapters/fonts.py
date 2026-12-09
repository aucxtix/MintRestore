"""Custom fonts and fontconfig rendering adapter."""

import json
from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset


class FontsAdapter(BaseAdapter):
    """Captures custom font files, fontconfig rules, and Cinnamon font settings."""

    name = "fonts"
    category = "fonts"
    description = "Custom installed fonts, fontconfig, and rendering preferences"

    META_REL = Path("fonts/font-settings.json")

    def _font_sources(self) -> list[tuple[Path, Path]]:
        return [
            (self.home / ".local" / "share" / "fonts", Path("fonts/local-fonts")),
            (self.home / ".fonts", Path("fonts/dot-fonts")),
            (self.home / ".config" / "fontconfig", Path("fonts/fontconfig")),
        ]

    def detect(self) -> bool:
        return any(src.exists() for src, _ in self._font_sources())

    def _get(self, schema: str, key: str) -> str:
        rc, out, _ = self.run_cmd(["gsettings", "get", schema, key])
        return out.strip().strip("'") if rc == 0 else ""

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        for src, prefix in self._font_sources():
            if src.exists():
                self.collect_path(src, prefix, backup_root, result, previous_hashes)

        settings = {
            "font_name": self._get("org.cinnamon.desktop.interface", "font-name"),
            "monospace_font": self._get("org.gnome.desktop.interface", "monospace-font-name"),
            "document_font": self._get("org.gnome.desktop.interface", "document-font-name"),
            "titlebar_font": self._get("org.cinnamon.desktop.wm.preferences", "titlebar-font"),
            "antialiasing": self._get("org.cinnamon.settings-daemon.plugins.xsettings", "antialiasing"),
            "hinting": self._get("org.cinnamon.settings-daemon.plugins.xsettings", "hinting"),
            "rgba_order": self._get("org.cinnamon.settings-daemon.plugins.xsettings", "rgba-order"),
        }
        result.metadata = settings
        meta_dst = backup_root / self.META_REL
        meta_dst.parent.mkdir(parents=True, exist_ok=True)
        meta_dst.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        result.assets.append(
            BackupAsset(
                category=self.category,
                adapter=self.name,
                relative_path=self.META_REL.as_posix(),
                target_path="gsettings:fonts",
                sha256=sha256_file(meta_dst),
                size_bytes=meta_dst.stat().st_size,
            )
        )
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        file_assets = [a for a in assets if not a.target_path.startswith("gsettings:")]
        restored = super().restore(backup_root, file_assets, dry_run=dry_run)
        if not dry_run and file_assets:
            self.run_cmd(["fc-cache", "-f"])

        meta_asset = next((a for a in assets if a.target_path == "gsettings:fonts"), None)
        if meta_asset and (backup_root / meta_asset.relative_path).exists():
            cfg = json.loads((backup_root / meta_asset.relative_path).read_text(encoding="utf-8"))
            pairs = [
                ("org.cinnamon.desktop.interface", "font-name", cfg.get("font_name", "")),
                ("org.gnome.desktop.interface", "monospace-font-name", cfg.get("monospace_font", "")),
                ("org.gnome.desktop.interface", "document-font-name", cfg.get("document_font", "")),
                ("org.cinnamon.desktop.wm.preferences", "titlebar-font", cfg.get("titlebar_font", "")),
                ("org.cinnamon.settings-daemon.plugins.xsettings", "antialiasing", cfg.get("antialiasing", "")),
                ("org.cinnamon.settings-daemon.plugins.xsettings", "hinting", cfg.get("hinting", "")),
                ("org.cinnamon.settings-daemon.plugins.xsettings", "rgba-order", cfg.get("rgba_order", "")),
            ]
            for schema, key, val in pairs:
                if val:
                    if not dry_run:
                        self.run_cmd(["gsettings", "set", schema, key, val])
                    restored.append(f"{schema}:{key}={val}")
        return restored
