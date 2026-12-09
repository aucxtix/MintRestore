"""Bash/Zsh shell configuration, aliases, and custom user scripts adapter."""

from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter


class ShellAdapter(BaseAdapter):
    """Captures shell rc files, aliases, custom functions, and ~/.local/bin scripts."""

    name = "shell"
    category = "shell"
    description = "Bash/Zsh rc files, aliases, PATH tweaks, and user scripts"

    RC_FILES = [
        ".bashrc",
        ".bash_aliases",
        ".bash_profile",
        ".profile",
        ".zshrc",
        ".zprofile",
    ]

    def detect(self) -> bool:
        return any((self.home / f).exists() for f in self.RC_FILES) or (
            self.home / ".local" / "bin"
        ).exists()

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        for fname in self.RC_FILES:
            src = self.home / fname
            if src.exists():
                self.collect_path(
                    src, Path("shell") / fname, backup_root, result, previous_hashes
                )
        local_bin = self.home / ".local" / "bin"
        if local_bin.exists():
            for item in sorted(local_bin.iterdir()):
                # Back up user scripts/launchers under ~/.local/bin (skip large compiled binaries via max size)
                if item.is_file() or item.is_symlink():
                    self.collect_path(
                        item, Path("scripts/local-bin") / item.name, backup_root, result, previous_hashes
                    )
        return result
