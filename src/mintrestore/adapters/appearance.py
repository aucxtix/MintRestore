"""Wallpaper and dark/light color-scheme preferences adapter."""

import json
from pathlib import Path
from urllib.parse import unquote, urlparse

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset


class AppearanceAdapter(BaseAdapter):
    """Captures active wallpaper file and dark/light appearance settings."""

    name = "appearance"
    category = "wallpapers"
    description = "Desktop wallpaper asset and dark/light color-scheme preferences"

    META_REL = Path("wallpapers/appearance.json")

    def _get_setting(self, schema: str, key: str) -> str:
        rc, out, _ = self.run_cmd(["gsettings", "get", schema, key])
        return out.strip().strip("'") if rc == 0 else ""

    @staticmethod
    def _uri_to_path(uri: str) -> Path | None:
        if not uri:
            return None
        if uri.startswith("file://"):
            return Path(unquote(urlparse(uri).path))
        p = Path(uri)
        return p if p.exists() else None

    def detect(self) -> bool:
        return bool(self._get_setting("org.cinnamon.desktop.background", "picture-uri"))

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        pic_uri = self._get_setting("org.cinnamon.desktop.background", "picture-uri")
        pic_opts = self._get_setting("org.cinnamon.desktop.background", "picture-options")
        color_scheme = self._get_setting("org.gnome.desktop.interface", "color-scheme")

        wp_path = self._uri_to_path(pic_uri)
        backed_wp = ""
        if wp_path and wp_path.exists() and wp_path.is_file():
            rel_wp = Path("wallpapers") / wp_path.name
            self.collect_path(wp_path, rel_wp, backup_root, result, previous_hashes)
            backed_wp = rel_wp.as_posix()

        meta = {
            "picture_uri": pic_uri,
            "picture_options": pic_opts,
            "color_scheme": color_scheme,
            "backed_wallpaper_rel": backed_wp,
        }
        result.metadata = meta
        meta_dst = backup_root / self.META_REL
        meta_dst.parent.mkdir(parents=True, exist_ok=True)
        meta_dst.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        result.assets.append(
            BackupAsset(
                category=self.category,
                adapter=self.name,
                relative_path=self.META_REL.as_posix(),
                target_path="gsettings:appearance",
                sha256=sha256_file(meta_dst),
                size_bytes=meta_dst.stat().st_size,
            )
        )
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        restored: list[str] = []
        meta_asset = next((a for a in assets if a.target_path == "gsettings:appearance"), None)
        if not meta_asset:
            return restored

        meta_src = backup_root / meta_asset.relative_path
        if not meta_src.exists():
            return restored
        meta = json.loads(meta_src.read_text(encoding="utf-8"))

        wp_rel = meta.get("backed_wallpaper_rel", "")
        if wp_rel and (backup_root / wp_rel).exists():
            wp_dst = self.home / ".local" / "share" / "wallpapers" / Path(wp_rel).name
            if not dry_run:
                wp_dst.parent.mkdir(parents=True, exist_ok=True)
                wp_dst.write_bytes((backup_root / wp_rel).read_bytes())
                self.run_cmd(["gsettings", "set", "org.cinnamon.desktop.background", "picture-uri", wp_dst.as_uri()])
            restored.append(str(wp_dst))

        if meta.get("picture_options") and not dry_run:
            self.run_cmd(["gsettings", "set", "org.cinnamon.desktop.background", "picture-options", meta["picture_options"]])
        if meta.get("color_scheme"):
            if not dry_run:
                self.run_cmd(["gsettings", "set", "org.gnome.desktop.interface", "color-scheme", meta["color_scheme"]])
            restored.append(f"color-scheme={meta['color_scheme']}")
        return restored
