"""Cinnamon desktop, panels, taskbar, applets, desklets, extensions, and shortcuts adapter."""

from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset


class CinnamonAdapter(BaseAdapter):
    """Captures and restores Linux Mint Cinnamon panels, spices, shortcuts, and dconf state."""

    name = "cinnamon"
    category = "desktop"
    description = "Cinnamon panels, taskbar, applets, desklets, extensions, and shortcuts"

    DCONF_DUMP_REL = Path("desktop/cinnamon-dconf.ini")

    def _source_dirs(self) -> list[tuple[Path, Path]]:
        return [
            (self.home / ".config" / "cinnamon" / "spices", Path("desktop/spices-config")),
            (self.home / ".local" / "share" / "cinnamon" / "applets", Path("applets")),
            (self.home / ".local" / "share" / "cinnamon" / "desklets", Path("desklets")),
            (self.home / ".local" / "share" / "cinnamon" / "extensions", Path("extensions")),
        ]

    def detect(self) -> bool:
        return any(src.exists() for src, _ in self._source_dirs())

    def verify_spices_json(self) -> list[str]:
        """Validate JSON syntax of Cinnamon applet/desklet/panel spice configs."""
        warnings: list[str] = []
        spices_dir = self.home / ".config" / "cinnamon" / "spices"
        if not spices_dir.exists():
            return warnings
        import json

        for jf in sorted(spices_dir.rglob("*.json")):
            try:
                json.loads(jf.read_text(encoding="utf-8"))
            except Exception as exc:
                warnings.append(f"Invalid Cinnamon spice JSON {jf}: {exc}")
        return warnings

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        result.warnings.extend(self.verify_spices_json())
        for src, prefix in self._source_dirs():
            if src.exists():
                self.collect_path(src, prefix, backup_root, result, previous_hashes)

        rc, out, err = self.run_cmd(["dconf", "dump", "/org/cinnamon/"])
        if rc == 0 and out.strip():
            dconf_dst = backup_root / self.DCONF_DUMP_REL
            dconf_dst.parent.mkdir(parents=True, exist_ok=True)
            dconf_dst.write_text(out, encoding="utf-8")
            result.assets.append(
                BackupAsset(
                    category=self.category,
                    adapter=self.name,
                    relative_path=self.DCONF_DUMP_REL.as_posix(),
                    target_path="dconf:/org/cinnamon/",
                    sha256=sha256_file(dconf_dst),
                    size_bytes=dconf_dst.stat().st_size,
                )
            )
        elif rc != 0:
            result.warnings.append(f"Could not dump /org/cinnamon/ via dconf: {err.strip()}")
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        file_assets = [a for a in assets if not a.target_path.startswith("dconf:")]
        restored = super().restore(backup_root, file_assets, dry_run=dry_run)

        for asset in assets:
            if asset.target_path == "dconf:/org/cinnamon/":
                src = backup_root / asset.relative_path
                if src.exists():
                    if not dry_run:
                        self.run_cmd(["dconf", "load", "/org/cinnamon/"], stdin_text=src.read_text(encoding="utf-8"))
                    restored.append("dconf:/org/cinnamon/")
        return restored
