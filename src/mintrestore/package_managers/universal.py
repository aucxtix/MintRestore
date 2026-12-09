"""Flatpak, Snap, and AppImage inventory adapters."""

from pathlib import Path
import shutil

from mintrestore.package_managers.base import BasePackageManager, PackageEntry, PackageInventory


class FlatpakManager(BasePackageManager):
    """Detects and restores user/system Flatpak applications."""

    name = "flatpak"

    def is_available(self) -> bool:
        return shutil.which("flatpak") is not None

    def export_inventory(self) -> PackageInventory:
        inv = PackageInventory(manager=self.name)
        rc, out, _ = self._run(["flatpak", "list", "--app", "--columns=application,origin"])
        if rc == 0:
            for line in out.splitlines():
                parts = line.split("\t")
                app_id = parts[0].strip()
                origin = parts[1].strip() if len(parts) > 1 else "flathub"
                if app_id:
                    inv.packages.append(
                        PackageEntry(name=app_id, manager=self.name, source=origin, manual=True)
                    )
        return inv

    def build_install_commands(self, packages: list[str]) -> list[list[str]]:
        return [["flatpak", "install", "-y", "flathub", pkg] for pkg in packages]


class SnapManager(BasePackageManager):
    """Detects and restores Snap packages."""

    name = "snap"

    def is_available(self) -> bool:
        return shutil.which("snap") is not None

    def export_inventory(self) -> PackageInventory:
        inv = PackageInventory(manager=self.name)
        rc, out, _ = self._run(["snap", "list"])
        if rc == 0:
            for line in out.splitlines()[1:]:
                cols = line.split()
                if cols and cols[0] not in {"bare", "core", "core20", "core22", "snapd"}:
                    ver = cols[1] if len(cols) > 1 else ""
                    inv.packages.append(PackageEntry(name=cols[0], manager=self.name, version=ver))
        return inv

    def build_install_commands(self, packages: list[str]) -> list[list[str]]:
        return [["sudo", "snap", "install", pkg] for pkg in packages]


class AppImageInventory(BasePackageManager):
    """Scans common user directories for AppImage binaries."""

    name = "appimage"

    def __init__(self, home: Path | None = None) -> None:
        self.home = home or Path.home()

    def _scan_dirs(self) -> list[Path]:
        return [self.home / "Applications", self.home / ".local" / "bin", self.home / "Downloads"]

    def is_available(self) -> bool:
        return any(d.exists() for d in self._scan_dirs())

    def export_inventory(self) -> PackageInventory:
        inv = PackageInventory(manager=self.name)
        seen: set[str] = set()
        for folder in self._scan_dirs():
            if not folder.exists():
                continue
            for item in sorted(folder.iterdir()):
                if item.is_file() and item.name.lower().endswith(".appimage") and item.name not in seen:
                    seen.add(item.name)
                    inv.packages.append(
                        PackageEntry(name=item.name, manager=self.name, source=str(item), manual=True)
                    )
        return inv

    def build_install_commands(self, packages: list[str]) -> list[list[str]]:
        return []
