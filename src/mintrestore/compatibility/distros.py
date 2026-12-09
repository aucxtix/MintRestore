"""Modular distribution adapters for Linux Mint, Ubuntu, and Debian."""

from abc import ABC, abstractmethod


class DistroAdapter(ABC):
    """Abstract base for distribution-specific package and feature translation."""

    distro_id: str = "base"
    supported_features: set[str] = set()
    package_map: dict[str, str] = {}

    @abstractmethod
    def translate_package(self, package_name: str) -> str:
        """Map a source package name to the target distribution's equivalent."""

    def supports_feature(self, feature: str) -> bool:
        return feature in self.supported_features


class LinuxMintAdapter(DistroAdapter):
    """Primary adapter for Linux Mint Cinnamon."""

    distro_id = "linuxmint"
    supported_features = {
        "cinnamon_dconf",
        "nemo",
        "themes",
        "icons",
        "fonts",
        "kitty",
        "shell",
        "apt",
        "flatpak",
        "browsers",
        "vscode",
    }

    def translate_package(self, package_name: str) -> str:
        return self.package_map.get(package_name, package_name)


class UbuntuAdapter(DistroAdapter):
    """Adapter for Ubuntu and Ubuntu Cinnamon/Flavors."""

    distro_id = "ubuntu"
    supported_features = {
        "themes",
        "icons",
        "fonts",
        "kitty",
        "shell",
        "apt",
        "flatpak",
        "snap",
        "browsers",
        "vscode",
    }
    package_map = {
        "xed": "gedit",
        "xviewer": "eog",
        "xreader": "evince",
    }

    def translate_package(self, package_name: str) -> str:
        return self.package_map.get(package_name, package_name)


class DebianAdapter(DistroAdapter):
    """Adapter for Debian stable/testing systems."""

    distro_id = "debian"
    supported_features = {
        "themes",
        "icons",
        "fonts",
        "kitty",
        "shell",
        "apt",
        "flatpak",
        "browsers",
        "vscode",
    }
    package_map = {
        "xed": "mousepad",
        "xviewer": "ristretto",
        "xreader": "evince",
        "mintinstall": "gnome-software",
    }

    def translate_package(self, package_name: str) -> str:
        return self.package_map.get(package_name, package_name)


def get_distro_adapter(distro_id: str) -> DistroAdapter:
    """Return the matching distribution adapter with safe fallback."""
    mapping: dict[str, DistroAdapter] = {
        "linuxmint": LinuxMintAdapter(),
        "ubuntu": UbuntuAdapter(),
        "debian": DebianAdapter(),
    }
    return mapping.get(distro_id.lower(), UbuntuAdapter())
