"""Unit tests for Phase 1 foundation modules."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.core.config import AppPaths, UserSettings
from mintrestore.core.exceptions import SecurityValidationError
from mintrestore.core.fs_utils import copy_preserving_metadata, ensure_disk_space, sha256_file
from mintrestore.core.manifest import BackupAsset, BackupManifest
from mintrestore.database.store import MetadataStore
from mintrestore.detection.desktop import detect_desktop
from mintrestore.detection.system import detect_system, parse_os_release
from mintrestore.logging.logger import setup_logger
from mintrestore.security.sanitizer import is_sensitive_path, redact_secrets, validate_safe_subpath


class TestFoundation(unittest.TestCase):
    def test_os_release_and_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            os_rel = Path(tmp) / "os-release"
            os_rel.write_text(
                'NAME="Linux Mint"\nVERSION_ID="22"\nID=linuxmint\nID_LIKE="ubuntu debian"\nVERSION_CODENAME=wilma\n',
                encoding="utf-8",
            )
            parsed = parse_os_release(os_rel.read_text(encoding="utf-8"))
            self.assertEqual(parsed["ID"], "linuxmint")
            sys_info = detect_system(os_rel)
            self.assertEqual(sys_info.distro_id, "linuxmint")
            self.assertEqual(sys_info.base_distro, "ubuntu")
            self.assertEqual(sys_info.distro_codename, "wilma")

    def test_desktop_detection(self) -> None:
        de = detect_desktop({"XDG_CURRENT_DESKTOP": "X-Cinnamon", "XDG_SESSION_TYPE": "x11"})
        self.assertEqual(de.desktop_env, "cinnamon")
        self.assertEqual(de.session_type, "x11")

    def test_security_filters_and_redaction(self) -> None:
        self.assertTrue(is_sensitive_path(Path("/home/user/.ssh/id_ed25519")))
        self.assertTrue(is_sensitive_path(Path("/home/user/.mozilla/firefox/key4.db")))
        self.assertFalse(is_sensitive_path(Path("/home/user/.config/kitty/kitty.conf")))
        redacted = redact_secrets("token=ghp_abcdefghijklmnopqrstuvwxyz1234")
        self.assertIn("[REDACTED_SECRET]", redacted)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            root.mkdir()
            with self.assertRaises(SecurityValidationError):
                validate_safe_subpath(root, Path("../outside"))

    def test_settings_db_logger_and_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            paths = AppPaths(home=home)
            settings = UserSettings.load(paths)
            settings.github_repo = "aucxtix/mintrestore-backup"
            settings.save(paths)
            reloaded = UserSettings.load(paths)
            self.assertEqual(reloaded.github_repo, "aucxtix/mintrestore-backup")

            logger, mem = setup_logger(paths.log_file, name="test_mintrestore")
            logger.info("hello world")
            self.assertTrue(any("hello world" in r for r in mem.records))

            db = MetadataStore(paths.db_path)
            db.record_backup("v1", "2026-12-09T00:00:00Z", "linuxmint", "cinnamon", 3, 120, "m.json")
            rows = db.list_backups()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].version_tag, "v1")

            src = home / "a.txt"
            src.write_text("abc", encoding="utf-8")
            dst = home / "b.txt"
            copy_preserving_metadata(src, dst)
            self.assertEqual(sha256_file(src), sha256_file(dst))
            ensure_disk_space(home, 1024)

            manifest = BackupManifest(
                version_tag="v1",
                categories=["terminal"],
                assets=[
                    BackupAsset(
                        category="terminal",
                        adapter="kitty",
                        relative_path="terminal/kitty.conf",
                        target_path="~/.config/kitty/kitty.conf",
                        sha256=sha256_file(src),
                        size_bytes=3,
                    )
                ],
            )
            mpath = home / "manifest.json"
            manifest.save(mpath)
            loaded = BackupManifest.load(mpath)
            self.assertEqual(loaded.total_bytes, 3)
            self.assertEqual(loaded.assets[0].adapter, "kitty")


if __name__ == "__main__":
    unittest.main()
