"""Unit tests for package install planner and rollback retention pruning."""

import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.package_managers.runner import build_package_install_plan, execute_package_plan
from mintrestore.restore.retention import prune_old_rollbacks


class TestPackageRunnerAndRetention(unittest.TestCase):
    def test_package_install_plan_translation_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            inv = Path(tmp) / "package-inventory.json"
            inv.write_text(
                json.dumps(
                    {
                        "apt": {"packages": [{"name": "xed"}, {"name": "kitty"}]},
                        "flatpak": {"packages": [{"name": "io.github.jeffshee.Hidamari"}]},
                    }
                ),
                encoding="utf-8",
            )
            plan = build_package_install_plan(inv, target_distro="debian")
            self.assertEqual(plan.translated_packages["apt"], ["mousepad", "kitty"])
            self.assertEqual(plan.translated_packages["flatpak"], ["io.github.jeffshee.Hidamari"])
            dry_res = execute_package_plan(plan, dry_run=True)
            self.assertEqual(dry_res.executed, 0)

    def test_retention_pruning_keeps_newest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rb_root = Path(tmp) / "rollbacks"
            rb_root.mkdir()
            now = time.time()
            for idx in range(5):
                d = rb_root / f"snap_{idx}"
                d.mkdir()
                os.utime(d, (now + idx * 10, now + idx * 10))
            removed = prune_old_rollbacks(rb_root, keep=2)
            self.assertEqual(len(removed), 3)
            remaining = sorted(p.name for p in rb_root.iterdir())
            self.assertEqual(remaining, ["snap_3", "snap_4"])


if __name__ == "__main__":
    unittest.main()
