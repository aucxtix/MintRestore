"""Unit tests for pre-push secret audit and clean logger handler closing."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.core.exceptions import GitHubSyncError
from mintrestore.github.sync import GitBackupSync
from mintrestore.logging.logger import setup_logger
from mintrestore.security.sanitizer import audit_directory_for_secrets


class TestSecurityAudit(unittest.TestCase):
    def test_audit_detects_secrets_and_blocks_push(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bkp = Path(tmp) / "repo"
            bkp.mkdir()
            (bkp / "kitty.conf").write_text("font_size 12\n", encoding="utf-8")
            self.assertEqual(audit_directory_for_secrets(bkp), [])

            (bkp / "leak.txt").write_text("token=ghp_1234567890abcdefghijklmnop\n", encoding="utf-8")
            findings = audit_directory_for_secrets(bkp)
            self.assertEqual(len(findings), 1)

            sync = GitBackupSync(bkp)
            sync.init_repo()
            with self.assertRaises(GitHubSyncError):
                sync.push()

    def test_logger_closes_previous_handlers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            logf = Path(tmp) / "a.log"
            logger, _ = setup_logger(logf, name="test_close")
            logger.info("one")
            logger, _ = setup_logger(logf, name="test_close")
            logger.info("two")
            for h in list(logger.handlers):
                logger.removeHandler(h)
                h.close()


if __name__ == "__main__":
    unittest.main()
