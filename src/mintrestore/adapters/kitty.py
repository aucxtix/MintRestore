"""Kitty terminal configuration, themes, tab bar scripts, and assets adapter."""

from pathlib import Path

from mintrestore.adapters.base import AdapterResult, BaseAdapter


class KittyAdapter(BaseAdapter):
    """Backs up and restores Kitty terminal configs, themes, custom scripts, and fonts."""

    name = "kitty"
    category = "terminal"
    description = "Kitty terminal configuration, themes, tab_bar scripts, and custom assets"

    def _kitty_dir(self) -> Path:
        return self.home / ".config" / "kitty"

    def detect(self) -> bool:
        return self._kitty_dir().exists()

    def backup(self, backup_root: Path, previous_hashes=None) -> AdapterResult:
        result = AdapterResult(adapter=self.name, category=self.category)
        if self.detect():
            self.collect_path(
                self._kitty_dir(), Path("terminal/kitty"), backup_root, result, previous_hashes
            )
        return result
