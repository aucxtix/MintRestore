"""OS, distribution, kernel, architecture, and package manager detection."""

from dataclasses import asdict, dataclass
from pathlib import Path
import platform
import shutil


@dataclass
class SystemInfo:
    """Detected host OS, hardware architecture, and package manager."""

    distro_id: str
    distro_name: str
    distro_version: str
    distro_codename: str
    base_distro: str
    kernel: str
    architecture: str
    hostname: str
    package_manager: str
    has_flatpak: bool
    has_snap: bool

    def to_dict(self) -> dict:
        return asdict(self)


def parse_os_release(content: str) -> dict[str, str]:
    """Parse /etc/os-release key-value content cleanly."""
    data: dict[str, str] = {}
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        data[key.strip()] = val.strip().strip('"').strip("'")
    return data


def detect_package_manager() -> str:
    """Identify the primary system package manager."""
    for pm in ("apt-get", "dnf", "pacman", "zypper"):
        if shutil.which(pm):
            return "apt" if pm == "apt-get" else pm
    return "unknown"


def detect_system(os_release_path: Path = Path("/etc/os-release")) -> SystemInfo:
    """Detect OS release metadata, architecture, and available package managers."""
    raw = os_release_path.read_text(encoding="utf-8") if os_release_path.exists() else ""
    parsed = parse_os_release(raw)

    distro_id = parsed.get("ID", "unknown").lower()
    id_like = parsed.get("ID_LIKE", "").lower()
    if distro_id == "linuxmint" or "ubuntu" in id_like:
        base_distro = "ubuntu"
    elif "debian" in id_like or distro_id == "debian":
        base_distro = "debian"
    else:
        base_distro = distro_id

    return SystemInfo(
        distro_id=distro_id,
        distro_name=parsed.get("NAME", "Linux"),
        distro_version=parsed.get("VERSION_ID", "unknown"),
        distro_codename=parsed.get("VERSION_CODENAME", parsed.get("UBUNTU_CODENAME", "")),
        base_distro=base_distro,
        kernel=platform.release(),
        architecture=platform.machine(),
        hostname=platform.node(),
        package_manager=detect_package_manager(),
        has_flatpak=shutil.which("flatpak") is not None,
        has_snap=shutil.which("snap") is not None,
    )
