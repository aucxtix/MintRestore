"""Unit tests for compatibility matrix, distro adapters, and schema migrations."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mintrestore.compatibility.distros import get_distro_adapter
from mintrestore.compatibility.matrix import CompatibilityStatus, evaluate_compatibility
from mintrestore.core.manifest import BackupManifest
from mintrestore.detection.desktop import DesktopInfo
from mintrestore.detection.system import SystemInfo
from mintrestore.migrations.manifest_migrator import migrate_manifest_dict


class TestCompatibilityAndMigrations(unittest.TestCase):
    def test_compatibility_matrix(self) -> None:
        manifest = BackupManifest(
            system_info={"distro_id": "linuxmint"},
            desktop_info={"desktop_env": "cinnamon"},
            categories=["desktop", "terminal", "applications"],
        )
        mint_sys = SystemInfo("linuxmint", "Linux Mint", "22", "wilma", "ubuntu", "6.8", "x86_64", "pc", "apt", True, False)
        mint_de = DesktopInfo("cinnamon", "x11", "6.2", "3.24", True, True)
        items = evaluate_compatibility(manifest, mint_sys, mint_de)
        self.assertTrue(all(i.status == CompatibilityStatus.COMPATIBLE for i in items))

        gnome_de = DesktopInfo("gnome", "wayland", "", "4.14", True, True)
        items_gnome = evaluate_compatibility(manifest, mint_sys, gnome_de)
        desktop_eval = next(i for i in items_gnome if i.category == "desktop")
        self.assertEqual(desktop_eval.status, CompatibilityStatus.UNSUPPORTED)

    def test_distro_adapters_and_migrations(self) -> None:
        deb = get_distro_adapter("debian")
        self.assertEqual(deb.translate_package("xed"), "mousepad")
        ubu = get_distro_adapter("ubuntu")
        self.assertEqual(ubu.translate_package("xviewer"), "eog")

        legacy = {
            "schema_version": "0.9",
            "assets": [{"relative_path": "a", "target_path": "~/a", "category": "shell", "adapter": "shell", "sha256": "x", "size_bytes": 1}],
            "custom_future_field": "preserve_me",
        }
        migrated, notes = migrate_manifest_dict(legacy)
        self.assertEqual(migrated["schema_version"], "1.0")
        self.assertEqual(migrated["custom_future_field"], "preserve_me")
        self.assertTrue(notes)


if __name__ == "__main__":
    unittest.main()
