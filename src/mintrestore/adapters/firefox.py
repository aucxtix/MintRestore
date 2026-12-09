"""Safe Firefox preferences, bookmarks, and extension inventory adapter."""

import json
from pathlib import Path
import re

from mintrestore.adapters.base import AdapterResult, BaseAdapter
from mintrestore.core.fs_utils import sha256_file
from mintrestore.core.manifest import BackupAsset


SAFE_PREF_PREFIXES = (
    "browser.startup.",
    "browser.search.",
    "browser.theme.",
    "browser.toolbars.",
    "browser.tabs.",
    "browser.uidensity",
    "toolkit.legacyUserProfileCustomizations",
    "layout.css.prefers-color-scheme",
    "ui.systemUsesDarkTheme",
)

USER_PREF_RE = re.compile(r'^user_pref\("([^"]+)",\s*(.+)\);\s*$')


class FirefoxAdapter(BaseAdapter):
    """Exports safe Firefox preferences, extension IDs, and chrome CSS without credentials."""

    name = "firefox"
    category = "browsers"
    description = "Firefox safe preferences, extension IDs, and userChrome CSS (no secrets)"

    EXPORT_REL = Path("browsers/firefox/firefox-safe-profile.json")

    def _profiles_root(self) -> Path:
        return self.home / ".mozilla" / "firefox"

    def _find_default_profile(self) -> Path | None:
        root = self._profiles_root()
        if not root.exists():
            return None
        for pattern in ("*.default-release", "*.default*"):
            matches = sorted(p for p in root.glob(pattern) if p.is_dir())
            if matches:
                return matches[0]
        return None

    def detect(self) -> bool:
        return self._find_default_profile() is not None

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        profile = self._find_default_profile()
        if not profile:
            return result

        safe_prefs: dict[str, str] = {}
        prefs_file = profile / "prefs.js"
        if prefs_file.exists():
            for line in prefs_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                m = USER_PREF_RE.match(line.strip())
                if m and m.group(1).startswith(SAFE_PREF_PREFIXES):
                    safe_prefs[m.group(1)] = m.group(2)

        ext_ids: list[str] = []
        ext_file = profile / "extensions.json"
        if ext_file.exists():
            try:
                data = json.loads(ext_file.read_text(encoding="utf-8"))
                ext_ids = sorted(
                    a["id"]
                    for a in data.get("addons", [])
                    if a.get("type") == "extension" and a.get("active") and not a.get("hidden")
                )
            except Exception as exc:
                result.warnings.append(f"Could not parse Firefox extensions.json: {exc}")

        chrome_dir = profile / "chrome"
        if chrome_dir.exists():
            self.collect_path(
                chrome_dir, Path("browsers/firefox/chrome"), backup_root, result, previous_hashes
            )

        export = {"safe_prefs": safe_prefs, "extensions": ext_ids}
        result.metadata = export
        dst = backup_root / self.EXPORT_REL
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(json.dumps(export, indent=2) + "\n", encoding="utf-8")
        result.assets.append(
            BackupAsset(
                category=self.category,
                adapter=self.name,
                relative_path=self.EXPORT_REL.as_posix(),
                target_path="firefox:safe-profile",
                sha256=sha256_file(dst),
                size_bytes=dst.stat().st_size,
            )
        )
        return result

    def restore(self, backup_root: Path, assets: list[BackupAsset], dry_run: bool = False) -> list[str]:
        restored: list[str] = []
        profile = self._find_default_profile()
        if not profile:
            return restored

        for asset in assets:
            if asset.target_path == "firefox:safe-profile":
                src = backup_root / asset.relative_path
                if not src.exists():
                    continue
                data = json.loads(src.read_text(encoding="utf-8"))
                prefs = data.get("safe_prefs", {})
                if prefs:
                    user_js = profile / "user.js"
                    lines = [f'user_pref("{k}", {v});' for k, v in sorted(prefs.items())]
                    if not dry_run:
                        user_js.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    restored.append(str(user_js))
            elif asset.relative_path.startswith("browsers/firefox/chrome/"):
                rel_inner = Path(asset.relative_path).relative_to("browsers/firefox/chrome")
                dst = profile / "chrome" / rel_inner
                if not dry_run:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes((backup_root / asset.relative_path).read_bytes())
                restored.append(str(dst))
        return restored
