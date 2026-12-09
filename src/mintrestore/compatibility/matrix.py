"""Distribution and desktop environment compatibility matrix."""

from dataclasses import asdict, dataclass
from enum import Enum

from mintrestore.core.manifest import BackupManifest
from mintrestore.detection.desktop import DesktopInfo
from mintrestore.detection.system import SystemInfo


class CompatibilityStatus(str, Enum):
    COMPATIBLE = "compatible"
    PARTIAL = "partially_compatible"
    UNSUPPORTED = "unsupported"
    MANUAL_ACTION = "requires_manual_action"


@dataclass
class CompatibilityItem:
    """Compatibility evaluation for a single backup category or adapter."""

    category: str
    status: CompatibilityStatus
    reason: str
    missing_dependencies: list[str]

    def to_dict(self) -> dict:
        data = asdict(self)
        data["status"] = self.status.value
        return data


def evaluate_compatibility(
    manifest: BackupManifest,
    target_sys: SystemInfo,
    target_de: DesktopInfo,
) -> list[CompatibilityItem]:
    """Evaluate manifest compatibility against the target OS and desktop environment."""
    src_distro = manifest.system_info.get("distro_id", "unknown")
    src_de = manifest.desktop_info.get("desktop_env", "unknown")
    items: list[CompatibilityItem] = []

    for cat in manifest.categories:
        missing: list[str] = []
        if cat in {"desktop", "applets", "desklets", "extensions"}:
            if target_de.desktop_env != "cinnamon":
                items.append(
                    CompatibilityItem(
                        category=cat,
                        status=CompatibilityStatus.UNSUPPORTED,
                        reason=f"Source DE '{src_de}' requires Cinnamon; target is '{target_de.desktop_env}'.",
                        missing_dependencies=["cinnamon"],
                    )
                )
                continue
            if not target_de.has_dconf:
                missing.append("dconf-cli")
        elif cat == "themes":
            if not target_de.has_gsettings:
                missing.append("libglib2.0-bin")
        elif cat == "applications":
            if target_sys.package_manager != "apt" and src_distro == "linuxmint":
                items.append(
                    CompatibilityItem(
                        category=cat,
                        status=CompatibilityStatus.PARTIAL,
                        reason=f"APT packages cannot auto-install on '{target_sys.package_manager}'; Flatpak/AppImage still supported.",
                        missing_dependencies=[],
                    )
                )
                continue

        if missing:
            items.append(
                CompatibilityItem(
                    category=cat,
                    status=CompatibilityStatus.MANUAL_ACTION,
                    reason="Target is missing required helper binaries.",
                    missing_dependencies=missing,
                )
            )
        elif src_distro != target_sys.distro_id and target_sys.base_distro in {"ubuntu", "debian"}:
            items.append(
                CompatibilityItem(
                    category=cat,
                    status=CompatibilityStatus.PARTIAL,
                    reason=f"Cross-distro restore ({src_distro} -> {target_sys.distro_id}); verifying package names.",
                    missing_dependencies=[],
                )
            )
        else:
            items.append(
                CompatibilityItem(
                    category=cat,
                    status=CompatibilityStatus.COMPATIBLE,
                    reason="Fully compatible with target environment.",
                    missing_dependencies=[],
                )
            )
    return items
