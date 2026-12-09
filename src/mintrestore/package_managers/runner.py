"""Package installation runner with distro translation and dry-run planning."""

from dataclasses import dataclass, field
import json
from pathlib import Path
import shutil
import subprocess

from mintrestore.compatibility.distros import get_distro_adapter
from mintrestore.detection.system import detect_system
from mintrestore.package_managers.apt import AptPackageManager
from mintrestore.package_managers.universal import FlatpakManager, SnapManager


@dataclass
class PackageInstallPlan:
    """Commands and packages prepared for installation on the target host."""

    commands: list[list[str]] = field(default_factory=list)
    translated_packages: dict[str, list[str]] = field(default_factory=dict)
    executed: int = 0
    failed: list[str] = field(default_factory=list)


def build_package_install_plan(
    inventory_path: Path,
    selected_managers: list[str] | None = None,
    target_distro: str | None = None,
) -> PackageInstallPlan:
    """Translate backed-up package inventories into target install commands."""
    plan = PackageInstallPlan()
    if not inventory_path.exists():
        return plan

    raw = json.loads(inventory_path.read_text(encoding="utf-8"))
    distro = target_distro or detect_system().distro_id
    adapter = get_distro_adapter(distro)
    managers = {
        "apt": AptPackageManager(),
        "flatpak": FlatpakManager(),
        "snap": SnapManager(),
    }
    allowed = set(selected_managers) if selected_managers else set(managers.keys())

    for mgr_name, mgr in managers.items():
        if mgr_name not in allowed or mgr_name not in raw:
            continue
        pkgs = [p["name"] for p in raw[mgr_name].get("packages", []) if p.get("name")]
        if mgr_name == "apt":
            pkgs = [adapter.translate_package(p) for p in pkgs]
        plan.translated_packages[mgr_name] = pkgs
        plan.commands.extend(mgr.build_install_commands(pkgs))
    return plan


def execute_package_plan(plan: PackageInstallPlan, dry_run: bool = True) -> PackageInstallPlan:
    """Execute planned install commands or simulate when dry_run=True."""
    if dry_run:
        return plan
    for cmd in plan.commands:
        exe = cmd[0]
        if not shutil.which(exe):
            plan.failed.append(f"missing:{exe}")
            continue
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0:
            plan.executed += 1
        else:
            plan.failed.append(f"{' '.join(cmd)}: {res.stderr.strip()}")
    return plan
