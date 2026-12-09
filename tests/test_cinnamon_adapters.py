"""Unit tests for Phase 2 Cinnamon, themes, fonts, Kitty, shell, and backup engine."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.adapters.appearance import AppearanceAdapter
from mintrestore.adapters.cinnamon import CinnamonAdapter
from mintrestore.adapters.fonts import FontsAdapter
from mintrestore.adapters.kitty import KittyAdapter
from mintrestore.adapters.nemo import NemoAdapter
from mintrestore.adapters.shell import ShellAdapter
from mintrestore.adapters.themes import ThemesAdapter
from mintrestore.backup.engine import BackupEngine
from mintrestore.core.config import AppPaths, UserSettings


class TestCinnamonAdapters(unittest.TestCase):
    def test_kitty_shell_themes_fonts_and_incremental_backup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            (home / ".config" / "kitty").mkdir(parents=True)
            (home / ".config" / "kitty" / "kitty.conf").write_text("font_size 13.0\n", encoding="utf-8")
            (home / ".config" / "kitty" / "kitty.conf.orig").write_text("old\n", encoding="utf-8")
            (home / ".bashrc").write_text("alias ll='ls -la'\n", encoding="utf-8")
            (home / ".local" / "bin").mkdir(parents=True)
            (home / ".local" / "bin" / "mytool").write_text("#!/bin/sh\necho hi\n", encoding="utf-8")
            (home / ".icons" / "Naruto-Akatsuki-Dark").mkdir(parents=True)
            (home / ".icons" / "Naruto-Akatsuki-Dark" / "index.theme").write_text("[Icon Theme]\n", encoding="utf-8")
            (home / ".local" / "share" / "fonts").mkdir(parents=True)
            (home / ".local" / "share" / "fonts" / "custom.ttf").write_bytes(b"TTFDATA")
            (home / ".config" / "cinnamon" / "spices").mkdir(parents=True)
            (home / ".config" / "cinnamon" / "spices" / "panel.json").write_text("{}", encoding="utf-8")
            (home / ".config" / "nemo").mkdir(parents=True)
            (home / ".config" / "nemo" / "actions").mkdir(parents=True)

            paths = AppPaths(home=home)
            settings = UserSettings.load(paths)
            backup_dir = Path(tmp) / "backup"

            adapters = [
                CinnamonAdapter(home, settings),
                NemoAdapter(home, settings),
                ThemesAdapter(home, settings),
                AppearanceAdapter(home, settings),
                FontsAdapter(home, settings),
                KittyAdapter(home, settings),
                ShellAdapter(home, settings),
            ]
            engine = BackupEngine(paths, settings, adapters)
            scan_map = engine.scan()
            self.assertTrue(scan_map["kitty"])
            self.assertTrue(scan_map["shell"])
            self.assertTrue(scan_map["themes"])
            self.assertTrue(scan_map["fonts"])

            manifest1 = engine.run(backup_dir=backup_dir, version_tag="v1")
            rels = {a.relative_path for a in manifest1.assets}
            self.assertIn("terminal/kitty/kitty.conf", rels)
            self.assertNotIn("terminal/kitty/kitty.conf.orig", rels)
            self.assertIn("shell/.bashrc", rels)
            self.assertIn("scripts/local-bin/mytool", rels)
            self.assertIn("icons/dot-icons/Naruto-Akatsuki-Dark/index.theme", rels)
            self.assertIn("fonts/local-fonts/custom.ttf", rels)

            # Second backup reuses identical files incrementally
            manifest2 = engine.run(backup_dir=backup_dir, version_tag="v2")
            self.assertGreater(manifest2.incremental_reused, 0)


if __name__ == "__main__":
    unittest.main()
