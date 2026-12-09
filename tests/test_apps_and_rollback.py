"""Unit tests for Phase 3 package managers, browsers, dev tools, and rollback."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.adapters.apps import ApplicationsAdapter
from mintrestore.adapters.browsers import ChromiumBrowsersAdapter
from mintrestore.adapters.devtools import DevToolsAdapter
from mintrestore.adapters.firefox import FirefoxAdapter
from mintrestore.adapters.vscode import VSCodeAdapter
from mintrestore.package_managers.apt import AptPackageManager
from mintrestore.package_managers.universal import AppImageInventory
from mintrestore.restore.rollback import RollbackManager


class TestAppsAndRollback(unittest.TestCase):
    def test_browsers_exclude_secrets_and_preserve_safe_prefs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            bkp = Path(tmp) / "backup"
            ff_prof = home / ".mozilla" / "firefox" / "abc.default-release"
            ff_prof.mkdir(parents=True)
            (ff_prof / "prefs.js").write_text(
                'user_pref("browser.startup.homepage", "https://example.com");\n'
                'user_pref("security.password", "secret123");\n',
                encoding="utf-8",
            )
            (ff_prof / "logins.json").write_text('{"logins":[]}', encoding="utf-8")
            (ff_prof / "extensions.json").write_text(
                json.dumps({"addons": [{"id": "ublock@rayhill", "type": "extension", "active": True}]}),
                encoding="utf-8",
            )

            brave_prof = home / ".config" / "BraveSoftware" / "Brave-Browser" / "Default"
            brave_prof.mkdir(parents=True)
            (brave_prof / "Preferences").write_text(
                json.dumps({"bookmark_bar": {"show_on_all_tabs": True}, "account_info": [{"email": "x"}]}),
                encoding="utf-8",
            )
            (brave_prof / "Login Data").write_bytes(b"SECRET")

            ff = FirefoxAdapter(home)
            ff_res = ff.backup(bkp)
            self.assertEqual(ff_res.metadata["safe_prefs"]["browser.startup.homepage"], '"https://example.com"')
            self.assertNotIn("security.password", ff_res.metadata["safe_prefs"])
            self.assertEqual(ff_res.metadata["extensions"], ["ublock@rayhill"])

            cb = ChromiumBrowsersAdapter(home)
            cb_res = cb.backup(bkp)
            self.assertIn("bookmark_bar", cb_res.metadata["brave"]["safe_prefs"])
            self.assertNotIn("account_info", cb_res.metadata["brave"]["safe_prefs"])

    def test_vscode_devtools_appimage_apt_and_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            bkp = Path(tmp) / "backup"
            (home / ".config" / "Code" / "User").mkdir(parents=True)
            (home / ".config" / "Code" / "User" / "settings.json").write_text('{"editor.tabSize": 4}', encoding="utf-8")
            (home / ".gitconfig").write_text("[user]\n\tname = aucxtix\n", encoding="utf-8")
            (home / "Applications").mkdir(parents=True)
            (home / "Applications" / "Obsidian.AppImage").write_bytes(b"APP")
            (home / ".config" / "htop").mkdir(parents=True)
            (home / ".config" / "htop" / "htoprc").write_text("fields=0 48\n", encoding="utf-8")

            vs = VSCodeAdapter(home)
            self.assertTrue(vs.detect())
            vs_res = vs.backup(bkp)
            self.assertTrue(any(a.relative_path == "developer-tools/vscode/settings.json" for a in vs_res.assets))

            dt = DevToolsAdapter(home)
            dt_res = dt.backup(bkp)
            self.assertTrue(any(a.relative_path == "developer-tools/git/.gitconfig" for a in dt_res.assets))

            appimg = AppImageInventory(home=home)
            inv = appimg.export_inventory()
            self.assertEqual([p.name for p in inv.packages], ["Obsidian.AppImage"])

            apt = AptPackageManager()
            cmds = apt.build_install_commands(["kitty", "vlc"])
            self.assertEqual(cmds[1][-2:], ["kitty", "vlc"])

            apps = ApplicationsAdapter(home)
            app_res = apps.backup(bkp)
            self.assertTrue(any(a.relative_path == "applications/htop/htoprc" for a in app_res.assets))

            # Rollback test
            target = home / "demo.conf"
            target.write_text("before", encoding="utf-8")
            new_file = home / "created.conf"
            rb = RollbackManager(home / "rollbacks")
            snap = rb.create_snapshot([target, new_file])
            target.write_text("after", encoding="utf-8")
            new_file.write_text("new", encoding="utf-8")
            actions = rb.rollback(snap)
            self.assertEqual(target.read_text(encoding="utf-8"), "before")
            self.assertFalse(new_file.exists())
            self.assertEqual(len(actions), 2)


if __name__ == "__main__":
    unittest.main()
