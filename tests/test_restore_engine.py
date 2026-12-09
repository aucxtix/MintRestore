"""End-to-end mocked restore, dry-run, verification, and rollback tests."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.adapters.kitty import KittyAdapter
from mintrestore.adapters.shell import ShellAdapter
from mintrestore.adapters.vscode import VSCodeAdapter
from mintrestore.backup.engine import BackupEngine
from mintrestore.core.config import AppPaths, UserSettings
from mintrestore.core.reports import generate_backup_report, generate_restore_report
from mintrestore.restore.engine import RestoreEngine
from mintrestore.restore.rollback import RollbackManager


class TestRestoreEngine(unittest.TestCase):
    def test_backup_dry_run_restore_verify_and_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_home = Path(tmp) / "old_home"
            new_home = Path(tmp) / "new_home"
            bkp_dir = Path(tmp) / "repo"
            old_home.mkdir()
            new_home.mkdir()

            (old_home / ".config" / "kitty").mkdir(parents=True)
            (old_home / ".config" / "kitty" / "kitty.conf").write_text("background #111111\n", encoding="utf-8")
            (old_home / ".bashrc").write_text("export EDITOR=nvim\n", encoding="utf-8")
            (old_home / ".config" / "Code" / "User").mkdir(parents=True)
            (old_home / ".config" / "Code" / "User" / "settings.json").write_text('{"tab":2}', encoding="utf-8")

            old_paths = AppPaths(home=old_home)
            old_settings = UserSettings(backup_dir=str(bkp_dir))
            bkp_engine = BackupEngine(
                old_paths,
                old_settings,
                [KittyAdapter(old_home, old_settings), ShellAdapter(old_home, old_settings), VSCodeAdapter(old_home, old_settings)],
            )
            manifest = bkp_engine.run(backup_dir=bkp_dir, version_tag="v10")
            bkp_md = generate_backup_report(manifest, bkp_dir / "reports")
            self.assertIn("MintRestore Backup Report", bkp_md)

            # Seed conflicting existing config on fresh machine
            (new_home / ".bashrc").write_text("export EDITOR=nano\n", encoding="utf-8")
            new_paths = AppPaths(home=new_home)
            new_settings = UserSettings(backup_dir=str(bkp_dir))
            rst_engine = RestoreEngine(
                new_paths,
                new_settings,
                [KittyAdapter(new_home, new_settings), ShellAdapter(new_home, new_settings), VSCodeAdapter(new_home, new_settings)],
            )

            dry = rst_engine.execute(bkp_dir, dry_run=True)
            self.assertTrue(dry.dry_run)
            self.assertEqual((new_home / ".bashrc").read_text(encoding="utf-8"), "export EDITOR=nano\n")

            live = rst_engine.execute(bkp_dir, categories=["terminal", "shell"], dry_run=False)
            self.assertEqual((new_home / ".config" / "kitty" / "kitty.conf").read_text(encoding="utf-8"), "background #111111\n")
            self.assertEqual((new_home / ".bashrc").read_text(encoding="utf-8"), "export EDITOR=nvim\n")
            self.assertFalse((new_home / ".config" / "Code" / "User" / "settings.json").exists())
            self.assertTrue(live.verified_paths)

            rst_md = generate_restore_report(live, bkp_dir / "reports")
            self.assertIn("completed", rst_md)

            # Rollback brings back original nano bashrc
            RollbackManager(new_paths.rollback_dir).rollback(Path(live.rollback_snapshot))
            self.assertEqual((new_home / ".bashrc").read_text(encoding="utf-8"), "export EDITOR=nano\n")


if __name__ == "__main__":
    unittest.main()
