"""Abstract PackageManager interface and inventory structures."""

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
import shutil
import subprocess


@dataclass
class PackageEntry:
    """Represents an installed package or application."""

    name: str
    manager: str
    version: str = ""
    manual: bool = True
    source: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PackageInventory:
    """Collected packages and third-party sources for a package manager."""

    manager: str
    packages: list[PackageEntry] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)


class BasePackageManager(ABC):
    """Abstract base class for system and universal package managers."""

    name: str = "base"

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the package manager is installed."""

    @abstractmethod
    def export_inventory(self) -> PackageInventory:
        """Return manually installed packages and third-party sources."""

    @abstractmethod
    def build_install_commands(self, packages: list[str]) -> list[list[str]]:
        """Build safe install commands for the requested packages."""

    @staticmethod
    def _run(cmd: list[str]) -> tuple[int, str, str]:
        if not shutil.which(cmd[0]):
            return 127, "", f"{cmd[0]} not found"
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=False)
        return res.returncode, res.stdout, res.stderr
