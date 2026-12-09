"""Restore planner with dry-run preview and selective filtering."""

from dataclasses import dataclass, field
from pathlib import Path

from mintrestore.compatibility.matrix import CompatibilityItem, evaluate_compatibility
from mintrestore.core.manifest import BackupAsset, BackupManifest
from mintrestore.detection.desktop import detect_desktop
from mintrestore.detection.system import detect_system


@dataclass
class RestorePlan:
    """Structured preview of all restore operations prior to execution."""

    version_tag: str
    selected_categories: list[str]
    assets_to_restore: list[BackupAsset] = field(default_factory=list)
    compatibility: list[CompatibilityItem] = field(default_factory=list)
    target_paths: list[Path] = field(default_factory=list)
    dry_run: bool = False


def build_restore_plan(
    manifest: BackupManifest,
    home: Path,
    categories: list[str] | None = None,
    adapters: list[str] | None = None,
    dry_run: bool = False,
) -> RestorePlan:
    """Create a filtered RestorePlan and run compatibility checks."""
    cat_set = set(categories) if categories else None
    adp_set = set(adapters) if adapters else None

    chosen: list[BackupAsset] = []
    targets: list[Path] = []
    chosen_cats: list[str] = []

    for asset in manifest.assets:
        if cat_set is not None and asset.category not in cat_set:
            continue
        if adp_set is not None and asset.adapter not in adp_set:
            continue
        chosen.append(asset)
        if asset.category not in chosen_cats:
            chosen_cats.append(asset.category)
        if asset.target_path.startswith("~/"):
            targets.append(home / asset.target_path[2:])
        elif asset.target_path.startswith("/"):
            targets.append(Path(asset.target_path))

    compat = evaluate_compatibility(manifest, detect_system(), detect_desktop())
    return RestorePlan(
        version_tag=manifest.version_tag,
        selected_categories=chosen_cats,
        assets_to_restore=chosen,
        compatibility=compat,
        target_paths=targets,
        dry_run=dry_run,
    )
