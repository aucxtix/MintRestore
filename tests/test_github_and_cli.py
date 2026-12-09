"""Tests for GitHub sync, size-guard, version tags, and CLI workflow."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.cli.main import main as cli_main
from mintrestore.core.exceptions import GitHubSyncError
from mintrestore.github.sync import GitBackupSync


class TestGitHubAndCLI(unittest.TestCase):
    def test_git_sync_tags_and_size_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp) / "backup_repo"
            sync = GitBackupSync(repo_dir, max_file_mb=1)
            sync.init_repo()
            (repo_dir / "config.txt").write_text("ok", encoding="utf-8")
            committed = sync.commit_snapshot("v1.0.0")
            self.assertTrue(committed)
            self.assertIn("v1.0.0", sync.list_versions())

            # Exceeding max size triggers GitHubSyncError
            (repo_dir / "huge.bin").write_bytes(b"0" * (2 * 1024 * 1024))
            with self.assertRaises(GitHubSyncError):
                sync.commit_snapshot("v1.0.1")

    def test_cli_scan_backup_compat_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            bkp = Path(tmp) / "bkp"
            home.mkdir()
            (home / ".bashrc").write_text("export TEST=1\n", encoding="utf-8")

            rc_scan = cli_main(["scan"], home=home)
            self.assertEqual(rc_scan, 0)

            rc_bkp = cli_main(["backup", "--categories", "shell", "--dir", str(bkp), "--tag", "vcli1"], home=home)
            self.assertEqual(rc_bkp, 0)
            self.assertTrue((bkp / "metadata" / "backup-manifest.json").exists())

            rc_cmp = cli_main(["compat", "--dir", str(bkp)], home=home)
            self.assertEqual(rc_cmp, 0)

            rc_rst = cli_main(["restore", "--dir", str(bkp), "--dry-run"], home=home)
            self.assertEqual(rc_rst, 0)

            rc_hist = cli_main(["history"], home=home)
            self.assertEqual(rc_hist, 0)
            manifest = json.loads((bkp / "metadata" / "backup-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["version_tag"], "vcli1")


if __name__ == "__main__":
    unittest.main()
