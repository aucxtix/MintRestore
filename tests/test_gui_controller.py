"""Headless tests for the MintRestore GUI controller and adapter wiring."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.core.config import AppPaths
from mintrestore.gui.controller import GuiController


class TestGuiController(unittest.TestCase):
    def test_dashboard_backup_restore_compat_and_settings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            (home / ".bashrc").write_text("alias gs='git status'\n", encoding="utf-8")
            (home / ".config" / "kitty").mkdir(parents=True)
            (home / ".config" / "kitty" / "kitty.conf").write_text("font_size 12\n", encoding="utf-8")

            paths = AppPaths(home=home)
            ctrl = GuiController(paths=paths)
            bkp_dir = Path(tmp) / "bkp"
            ctrl.save_settings(backup_dir=str(bkp_dir), retention_count=7)
            self.assertEqual(ctrl.settings.retention_count, 7)

            snap_before = ctrl.get_dashboard()
            self.assertGreaterEqual(snap_before.detected_apps_count, 2)

            manifest = ctrl.run_backup(["terminal", "shell"], dry_run=False)
            self.assertEqual(manifest.categories, ["terminal", "shell"])

            loaded, _versions = ctrl.load_backup_items()
            self.assertIsNotNone(loaded)
            compat = ctrl.check_compatibility()
            self.assertTrue(compat)

            report, items = ctrl.run_restore(["terminal"], dry_run=True)
            self.assertIn("Dry Run:** True", report)
            self.assertTrue(items)


if __name__ == "__main__":
    unittest.main()
