"""Shared IDE adapter for VS Code and Antigravity settings, snippets, and extensions."""

import json
from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset


class BaseIdeAdapter(BaseAdapter):
    """Shared backup/restore logic for VS Code-compatible IDEs."""

    name: str = "ide"
    category: str = "developer-tools"
    cli_command: str = "code"
    user_rel: Path = Path(".config/Code/User")
    ext_root_rel: Path = Path(".vscode/extensions")
    argv_rel: Path | None = Path(".vscode/argv.json")
    backup_prefix: Path = Path("developer-tools/vscode")

    def _user_dir(self) -> Path:
        return self.home / self.user_rel

    def _ext_dir(self) -> Path:
        return self.home / self.ext_root_rel

    def detect(self) -> bool:
        return self._user_dir().exists() or self._ext_dir().exists()

    def _collect_extensions_metadata(self) -> tuple[list[str], list[str]]:
        """Return (gallery_extension_ids, local_custom_relative_dirs)."""
        gallery_ids: set[str] = set()
        local_dirs: list[str] = []

        ext_json = self._ext_dir() / "extensions.json"
        if ext_json.exists():
            try:
                entries = json.loads(ext_json.read_text(encoding="utf-8"))
                for item in entries:
                    ident = (item.get("identifier") or {}).get("id", "").strip()
                    rel_loc = (item.get("relativeLocation") or "").strip()
                    meta = item.get("metadata") or {}
                    is_gallery = bool(meta.get("source") == "gallery" or meta.get("publisherDisplayName"))
                    if not ident:
                        continue
                    if is_gallery:
                        gallery_ids.add(ident)
                    elif rel_loc and (self._ext_dir() / rel_loc).exists():
                        local_dirs.append(rel_loc)
                    else:
                        gallery_ids.add(ident)
            except Exception:
                pass

        rc, out, _ = self.run_cmd([self.cli_command, "--list-extensions"])
        if rc == 0:
            local_ids = {d.rsplit("-", 1)[0] for d in local_dirs}
            for line in out.splitlines():
                eid = line.strip()
                if eid and eid not in local_ids:
                    gallery_ids.add(eid)

        return sorted(gallery_ids), sorted(set(local_dirs))

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        udir = self._user_dir()

        for fname in ("settings.json", "keybindings.json"):
            src = udir / fname
            if src.exists():
                self.collect_path(src, self.backup_prefix / fname, backup_root, result, previous_hashes)

        snippets = udir / "snippets"
        if snippets.exists():
            self.collect_path(snippets, self.backup_prefix / "snippets", backup_root, result, previous_hashes)

        if self.argv_rel is not None:
            argv_src = self.home / self.argv_rel
            if argv_src.exists():
                self.collect_path(argv_src, self.backup_prefix / "argv.json", backup_root, result, previous_hashes)

        gallery_ids, local_dirs = self._collect_extensions_metadata()
        for rel_loc in local_dirs:
            self.collect_path(
                self._ext_dir() / rel_loc,
                self.backup_prefix / "local-extensions" / rel_loc,
                backup_root,
                result,
                previous_hashes,
            )

        meta_payload = {
            "source_home": str(self.home),
            "extensions": gallery_ids,
            "local_extensions": local_dirs,
        }
        result.metadata = meta_payload

        ext_rel = self.backup_prefix / "extensions.json"
        ext_dst = backup_root / ext_rel
        ext_dst.parent.mkdir(parents=True, exist_ok=True)
        ext_dst.write_text(json.dumps(meta_payload, indent=2) + "\n", encoding="utf-8")
        result.assets.append(
            BackupAsset(
                category=self.category,
                adapter=self.name,
                relative_path=ext_rel.as_posix(),
                target_path=f"{self.name}:extensions",
                sha256=sha256_file(ext_dst),
                size_bytes=ext_dst.stat().st_size,
            )
        )
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        ext_target = f"{self.name}:extensions"
        file_assets = [a for a in assets if a.target_path != ext_target]
        restored = super().restore(backup_root, file_assets, dry_run=dry_run)

        ext_asset = next((a for a in assets if a.target_path == ext_target), None)
        if not ext_asset or not (backup_root / ext_asset.relative_path).exists():
            return restored

        data = json.loads((backup_root / ext_asset.relative_path).read_text(encoding="utf-8"))
        source_home = data.get("source_home", "")
        settings_dst = self._user_dir() / "settings.json"
        if not dry_run and source_home and source_home != str(self.home) and settings_dst.exists():
            txt = settings_dst.read_text(encoding="utf-8", errors="ignore")
            if source_home in txt:
                settings_dst.write_text(txt.replace(source_home, str(self.home)), encoding="utf-8")

        for ext in data.get("extensions", []):
            if not dry_run:
                self.run_cmd([self.cli_command, "--install-extension", ext])
            restored.append(f"{self.name}-ext:{ext}")
        return restored


class VSCodeAdapter(BaseIdeAdapter):
    """Backs up and restores VS Code user settings, keybindings, snippets, and extensions."""

    name = "vscode"
    category = "developer-tools"
    description = "VS Code settings, keybindings, snippets, and extensions"
    cli_command = "code"
    user_rel = Path(".config/Code/User")
    ext_root_rel = Path(".vscode/extensions")
    argv_rel = Path(".vscode/argv.json")
    backup_prefix = Path("developer-tools/vscode")
