"""Brave and Chromium safe preferences, bookmarks, and extension inventory adapter."""

import json
from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset


class ChromiumBrowsersAdapter(BaseAdapter):
    """Safely exports Brave & Chromium appearance, bookmarks, and extension IDs (no secrets)."""

    name = "chromium_browsers"
    category = "browsers"
    description = "Brave and Chromium safe preferences, bookmarks, and extensions"

    BROWSER_DIRS = {
        "brave": Path(".config/BraveSoftware/Brave-Browser/Default"),
        "chromium": Path(".config/chromium/Default"),
        "chrome": Path(".config/google-chrome/Default"),
    }

    SAFE_PREF_KEYS = ("browser", "bookmark_bar", "extensions", "homepage", "session")

    def detect(self) -> bool:
        return any((self.home / rel).exists() for rel in self.BROWSER_DIRS.values())

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        summary: dict = {}

        for bname, rel_dir in self.BROWSER_DIRS.items():
            prof = self.home / rel_dir
            if not prof.exists():
                continue

            bdata: dict = {"safe_prefs": {}, "has_bookmarks": False}
            prefs_file = prof / "Preferences"
            if prefs_file.exists():
                try:
                    raw = json.loads(prefs_file.read_text(encoding="utf-8", errors="ignore"))
                    bdata["safe_prefs"] = {k: raw[k] for k in self.SAFE_PREF_KEYS if k in raw}
                except Exception as exc:
                    result.warnings.append(f"Failed reading {bname} Preferences: {exc}")

            bm_file = prof / "Bookmarks"
            if bm_file.exists():
                bdata["has_bookmarks"] = True
                self.collect_path(
                    bm_file,
                    Path("browsers") / bname / "Bookmarks",
                    backup_root,
                    result,
                    previous_hashes,
                )

            summary[bname] = bdata
            out_rel = Path("browsers") / bname / "safe-preferences.json"
            out_dst = backup_root / out_rel
            out_dst.parent.mkdir(parents=True, exist_ok=True)
            out_dst.write_text(json.dumps(bdata["safe_prefs"], indent=2) + "\n", encoding="utf-8")
            result.assets.append(
                BackupAsset(
                    category=self.category,
                    adapter=self.name,
                    relative_path=out_rel.as_posix(),
                    target_path=f"{bname}:safe-prefs",
                    sha256=sha256_file(out_dst),
                    size_bytes=out_dst.stat().st_size,
                )
            )

        result.metadata = summary
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        file_assets = [a for a in assets if not a.target_path.endswith(":safe-prefs")]
        restored = super().restore(backup_root, file_assets, dry_run=dry_run)
        for asset in assets:
            if asset.target_path.endswith(":safe-prefs"):
                bname = asset.target_path.split(":", 1)[0]
                rel_dir = self.BROWSER_DIRS.get(bname)
                if not rel_dir:
                    continue
                target_pref = self.home / rel_dir / "Preferences"
                src = backup_root / asset.relative_path
                if target_pref.parent.exists() and src.exists():
                    if not dry_run:
                        existing = {}
                        if target_pref.exists():
                            try:
                                existing = json.loads(target_pref.read_text(encoding="utf-8"))
                            except Exception:
                                existing = {}
                        existing.update(json.loads(src.read_text(encoding="utf-8")))
                        target_pref.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
                    restored.append(str(target_pref))
        return restored
