"""VS Code settings, keybindings, snippets, and extension list adapter."""

import json
from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset


class VSCodeAdapter(BaseAdapter):
    """Backs up and restores VS Code user settings, keybindings, snippets, and extensions."""

    name = "vscode"
    category = "developer-tools"
    description = "VS Code settings, keybindings, snippets, and installed extensions"

    EXT_REL = Path("developer-tools/vscode/extensions.json")

    def _user_dir(self) -> Path:
        return self.home / ".config" / "Code" / "User"

    def detect(self) -> bool:
        return self._user_dir().exists()

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        udir = self._user_dir()
        for fname in ("settings.json", "keybindings.json"):
            src = udir / fname
            if src.exists():
                self.collect_path(
                    src, Path("developer-tools/vscode") / fname, backup_root, result, previous_hashes
                )
        snippets = udir / "snippets"
        if snippets.exists():
            self.collect_path(
                snippets, Path("developer-tools/vscode/snippets"), backup_root, result, previous_hashes
            )

        rc, out, _ = self.run_cmd(["code", "--list-extensions"])
        extensions = sorted({line.strip() for line in out.splitlines() if line.strip()}) if rc == 0 else []
        result.metadata = {"extensions": extensions}

        ext_dst = backup_root / self.EXT_REL
        ext_dst.parent.mkdir(parents=True, exist_ok=True)
        ext_dst.write_text(json.dumps({"extensions": extensions}, indent=2) + "\n", encoding="utf-8")
        result.assets.append(
            BackupAsset(
                category=self.category,
                adapter=self.name,
                relative_path=self.EXT_REL.as_posix(),
                target_path="vscode:extensions",
                sha256=sha256_file(ext_dst),
                size_bytes=ext_dst.stat().st_size,
            )
        )
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        file_assets = [a for a in assets if a.target_path != "vscode:extensions"]
        restored = super().restore(backup_root, file_assets, dry_run=dry_run)
        ext_asset = next((a for a in assets if a.target_path == "vscode:extensions"), None)
        if ext_asset and (backup_root / ext_asset.relative_path).exists():
            data = json.loads((backup_root / ext_asset.relative_path).read_text(encoding="utf-8"))
            for ext in data.get("extensions", []):
                if not dry_run:
                    self.run_cmd(["code", "--install-extension", ext])
                restored.append(f"vscode-ext:{ext}")
        return restored
