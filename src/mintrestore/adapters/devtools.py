"""Git configuration and custom developer desktop launchers adapter."""

from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter


class DevToolsAdapter(BaseAdapter):
    """Captures .gitconfig, .gitignore_global, and user-level .desktop app launchers."""

    name = "devtools"
    category = "developer-tools"
    description = "Git config and user-level custom .desktop application launchers"

    FILES = [".gitconfig", ".gitignore_global", ".tmux.conf"]

    def detect(self) -> bool:
        return any((self.home / f).exists() for f in self.FILES) or (
            self.home / ".local" / "share" / "applications"
        ).exists()

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        for fname in self.FILES:
            src = self.home / fname
            if src.exists():
                self.collect_path(
                    src, Path("developer-tools/git") / fname, backup_root, result, previous_hashes
                )

        local_apps = self.home / ".local" / "share" / "applications"
        if local_apps.exists():
            for entry in sorted(local_apps.glob("*.desktop")):
                self.collect_path(
                    entry,
                    Path("applications/desktop-entries") / entry.name,
                    backup_root,
                    result,
                    previous_hashes,
                )
        return result
