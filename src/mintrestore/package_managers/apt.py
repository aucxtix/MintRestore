"""APT manual package and third-party repository inventory adapter."""

from pathlib import Path
import shutil

from mintrestore.package_managers.base import BasePackageManager, PackageEntry, PackageInventory


class AptPackageManager(BasePackageManager):
    """Detects manually installed APT packages and third-party repository definitions."""

    name = "apt"

    def __init__(self, sources_dir: Path = Path("/etc/apt/sources.list.d")) -> None:
        self.sources_dir = sources_dir

    def is_available(self) -> bool:
        return shutil.which("apt-mark") is not None and shutil.which("apt-get") is not None

    def export_inventory(self) -> PackageInventory:
        inv = PackageInventory(manager=self.name)
        rc, out, _ = self._run(["apt-mark", "showmanual"])
        if rc == 0:
            for pkg in sorted({line.strip() for line in out.splitlines() if line.strip()}):
                inv.packages.append(PackageEntry(name=pkg, manager=self.name, manual=True))

        if self.sources_dir.exists():
            for entry in sorted(self.sources_dir.iterdir()):
                if entry.suffix in {".list", ".sources"} and entry.is_file():
                    inv.sources.append(entry.name)
        return inv

    def build_install_commands(self, packages: list[str]) -> list[list[str]]:
        if not packages:
            return []
        return [["sudo", "apt-get", "update"], ["sudo", "apt-get", "install", "-y", *packages]]
