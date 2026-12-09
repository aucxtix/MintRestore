"""Unit tests for Antigravity IDE, VS Code local extensions, and Cinnamon layout sync."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.adapters.antigravity import AntigravityAdapter
from mintrestore.adapters.cinnamon import CinnamonAdapter
from mintrestore.adapters.vscode import VSCodeAdapter
from mintrestore.core.config import AppPaths, UserSettings
from mintrestore.restore.engine import RestoreEngine


class TestAntigravityAndCinnamonSync(unittest.TestCase):
    def test_ide_local_extensions_and_path_rewrite_on_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_home = Path(tmp) / "alice"
            new_home = Path(tmp) / "bob"
            bkp = Path(tmp) / "bkp"
            old_home.mkdir()
            new_home.mkdir()

            # Seed Antigravity IDE with gallery + custom local extension and home-scoped setting
            ag_user = old_home / ".config" / "Antigravity IDE" / "User"
            ag_user.mkdir(parents=True)
            (ag_user / "settings.json").write_text(
                json.dumps({"wallpaper": f"file://{old_home}/.antigravity-ide/extensions/aucxtix.theme-1.0/bg.png"}),
                encoding="utf-8",
            )
            ag_ext = old_home / ".antigravity-ide" / "extensions"
            (ag_ext / "aucxtix.theme-1.0").mkdir(parents=True)
            (ag_ext / "aucxtix.theme-1.0" / "package.json").write_text('{"name":"theme"}', encoding="utf-8")
            (ag_ext / "extensions.json").write_text(
                json.dumps([
                    {"identifier": {"id": "ms-python.python"}, "relativeLocation": "ms-python", "metadata": {"source": "gallery"}},
                    {"identifier": {"id": "aucxtix.theme"}, "relativeLocation": "aucxtix.theme-1.0", "metadata": None},
                ]),
                encoding="utf-8",
            )

            ag_adp = AntigravityAdapter(old_home, UserSettings())
            self.assertTrue(ag_adp.detect())
            res = ag_adp.backup(bkp)
            self.assertEqual(res.metadata["extensions"], ["ms-python.python"])
            self.assertEqual(res.metadata["local_extensions"], ["aucxtix.theme-1.0"])
            self.assertTrue(
                any(a.relative_path == "developer-tools/antigravity/local-extensions/aucxtix.theme-1.0/package.json" for a in res.assets)
            )

            # Restore to bob's home and verify path rewrite + custom extension restoration
            target_ag = AntigravityAdapter(new_home, UserSettings())
            restored = target_ag.restore(bkp, res.assets, dry_run=False)
            self.assertTrue((new_home / ".antigravity-ide" / "extensions" / "aucxtix.theme-1.0" / "package.json").exists())
            restored_settings = (new_home / ".config" / "Antigravity IDE" / "User" / "settings.json").read_text(encoding="utf-8")
            self.assertIn(str(new_home), restored_settings)
            self.assertNotIn(str(old_home), restored_settings)
            self.assertIn("antigravity-ext:ms-python.python", restored)

            # Also ensure VSCodeAdapter subclasses cleanly
            vs = VSCodeAdapter(old_home, UserSettings())
            self.assertEqual(vs.name, "vscode")

    def test_cinnamon_applets_desklets_extensions_backup_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_home = Path(tmp) / "h1"
            new_home = Path(tmp) / "h2"
            bkp = Path(tmp) / "bkp"
            for sub in ("applets/myapplet", "desklets/mydesklet", "extensions/myext"):
                (old_home / ".local" / "share" / "cinnamon" / sub).mkdir(parents=True)
                (old_home / ".local" / "share" / "cinnamon" / sub / "applet.js").write_text("// js", encoding="utf-8")
            (old_home / ".config" / "cinnamon" / "spices" / "panel").mkdir(parents=True)
            (old_home / ".config" / "cinnamon" / "spices" / "panel" / "0.json").write_text('{"top": true}', encoding="utf-8")

            c_old = CinnamonAdapter(old_home, UserSettings())
            res = c_old.backup(bkp)
            rels = {a.relative_path for a in res.assets}
            self.assertIn("applets/myapplet/applet.js", rels)
            self.assertIn("desklets/mydesklet/applet.js", rels)
            self.assertIn("extensions/myext/applet.js", rels)

            # Restore into new_home via RestoreEngine without touching host DISPLAY
            paths = AppPaths(home=new_home)
            settings = UserSettings(backup_dir=str(bkp))
            from mintrestore.core.manifest import BackupManifest
            (bkp / "metadata").mkdir(parents=True, exist_ok=True)
            BackupManifest(categories=["desktop"], assets=res.assets).save(bkp / "metadata" / "backup-manifest.json")
            rst = RestoreEngine(paths, settings, [CinnamonAdapter(new_home, settings)])
            out = rst.execute(bkp, dry_run=True)
            self.assertTrue(out.restored_items)


if __name__ == "__main__":
    unittest.main()
