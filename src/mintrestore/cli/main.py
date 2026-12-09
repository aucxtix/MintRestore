"""Unified CLI entrypoint for MintRestore (scan, backup, restore, compat, github, gui)."""

import argparse
import json
from pathlib import Path
import sys

from mintrestore import __version__
from mintrestore.adapters.antigravity import AntigravityAdapter
from mintrestore.adapters.appearance import AppearanceAdapter
from mintrestore.adapters.apps import ApplicationsAdapter
from mintrestore.adapters.browsers import ChromiumBrowsersAdapter
from mintrestore.adapters.cinnamon import CinnamonAdapter
from mintrestore.adapters.devtools import DevToolsAdapter
from mintrestore.adapters.firefox import FirefoxAdapter
from mintrestore.adapters.fonts import FontsAdapter
from mintrestore.adapters.kitty import KittyAdapter
from mintrestore.adapters.nemo import NemoAdapter
from mintrestore.adapters.shell import ShellAdapter
from mintrestore.adapters.themes import ThemesAdapter
from mintrestore.adapters.vscode import VSCodeAdapter
from mintrestore.backup.engine import BackupEngine
from mintrestore.compatibility.matrix import evaluate_compatibility
from mintrestore.core.config import AppPaths, UserSettings
from mintrestore.core.manifest import BackupManifest
from mintrestore.core.reports import generate_backup_report, generate_restore_report
from mintrestore.database.store import MetadataStore
from mintrestore.detection.desktop import detect_desktop
from mintrestore.detection.system import detect_system
from mintrestore.github.auth import check_gh_auth
from mintrestore.github.sync import GitBackupSync
from mintrestore.logging.logger import setup_logger
from mintrestore.restore.engine import RestoreEngine
from mintrestore.restore.rollback import RollbackManager
from mintrestore.security.sanitizer import audit_directory_for_secrets


def build_default_adapters(home: Path, settings: UserSettings, logger):
    """Instantiate all built-in MintRestore adapters."""
    return [
        CinnamonAdapter(home, settings, logger),
        NemoAdapter(home, settings, logger),
        ThemesAdapter(home, settings, logger),
        AppearanceAdapter(home, settings, logger),
        FontsAdapter(home, settings, logger),
        KittyAdapter(home, settings, logger),
        ShellAdapter(home, settings, logger),
        VSCodeAdapter(home, settings, logger),
        AntigravityAdapter(home, settings, logger),
        DevToolsAdapter(home, settings, logger),
        FirefoxAdapter(home, settings, logger),
        ChromiumBrowsersAdapter(home, settings, logger),
        ApplicationsAdapter(home, settings, logger),
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mintrestore", description="Personal Linux Environment Backup & Restore")
    parser.add_argument("--version", action="version", version=f"MintRestore {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("scan", help="Detect system info and available customizations")

    p_bkp = sub.add_parser("backup", help="Create an incremental backup snapshot")
    p_bkp.add_argument("--categories", nargs="*", help="Limit backup to specific categories")
    p_bkp.add_argument("--dir", type=Path, help="Override backup directory")
    p_bkp.add_argument("--tag", default="", help="Custom version tag")
    p_bkp.add_argument("--dry-run", action="store_true", help="Simulate backup without writing")
    p_bkp.add_argument("--push", action="store_true", help="Commit and push snapshot to GitHub")

    p_rst = sub.add_parser("restore", help="Restore environment from backup")
    p_rst.add_argument("--categories", nargs="*", help="Limit restore to specific categories")
    p_rst.add_argument("--dir", type=Path, help="Override backup directory")
    p_rst.add_argument("--repo", default="", help="GitHub repo URL or owner/name to clone/pull first")
    p_rst.add_argument("--tag", default="", help="Specific backup version tag to checkout")
    p_rst.add_argument("--dry-run", action="store_true", help="Preview restore actions safely")
    p_rst.add_argument("--with-packages", action="store_true", help="Also install backed-up APT/Flatpak/Snap packages")

    p_rb = sub.add_parser("rollback", help="Revert files from a timestamped rollback snapshot")
    p_rb.add_argument("snapshot", type=Path, help="Path to rollback snapshot directory")

    p_aud = sub.add_parser("audit", help="Scan a backup directory for accidental secrets")
    p_aud.add_argument("--dir", type=Path, help="Backup directory to audit")

    p_cmp = sub.add_parser("compat", help="Check backup compatibility with this system")
    p_cmp.add_argument("--dir", type=Path, help="Backup directory containing manifest")

    p_gh = sub.add_parser("github", help="Check GitHub auth or sync backup repository")
    p_gh.add_argument("action", choices=["status", "push", "versions"])
    p_gh.add_argument("--dir", type=Path, help="Backup directory")

    sub.add_parser("history", help="List recorded backup snapshots from SQLite")
    sub.add_parser("gui", help="Launch the MintRestore desktop GUI")
    return parser


def main(argv: list[str] | None = None, home: Path | None = None) -> int:
    args = build_parser().parse_args(argv)
    paths = AppPaths(home=home or Path.home())
    paths.ensure_dirs()
    settings = UserSettings.load(paths)
    logger, _ = setup_logger(paths.log_file)
    adapters = build_default_adapters(paths.home, settings, logger)

    if args.command == "scan":
        sys_info = detect_system().to_dict()
        de_info = detect_desktop().to_dict()
        detected = {a.name: a.detect() for a in adapters}
        print(json.dumps({"system": sys_info, "desktop": de_info, "adapters": detected}, indent=2))
        return 0

    if args.command == "backup":
        target = args.dir or Path(settings.backup_dir)
        engine = BackupEngine(paths, settings, adapters, logger)
        manifest = engine.run(categories=args.categories, backup_dir=target, version_tag=args.tag, dry_run=args.dry_run)
        if not args.dry_run:
            generate_backup_report(manifest, target / "reports")
            if args.push:
                sync = GitBackupSync(target, max_file_mb=settings.max_file_size_mb, use_lfs=settings.enable_git_lfs)
                sync.commit_snapshot(manifest.version_tag)
                sync.push()
        print(json.dumps({"version_tag": manifest.version_tag, "assets": len(manifest.assets), "bytes": manifest.total_bytes, "dry_run": args.dry_run}, indent=2))
        return 0

    if args.command == "restore":
        target = args.dir or Path(settings.backup_dir)
        if args.repo:
            url = args.repo if "://" in args.repo or args.repo.startswith("git@") else f"https://github.com/{args.repo}.git"
            GitBackupSync(target).clone_or_pull(url, version_tag=args.tag)
        engine = RestoreEngine(paths, settings, adapters, logger)
        res = engine.execute(target, categories=args.categories, dry_run=args.dry_run, with_packages=args.with_packages)
        if not args.dry_run:
            generate_restore_report(res, target / "reports")
        print(json.dumps({"version_tag": res.version_tag, "restored": len(res.restored_items), "verified": len(res.verified_paths), "dry_run": res.dry_run, "rollback": res.rollback_snapshot}, indent=2))
        return 0

    if args.command == "compat":
        target = args.dir or Path(settings.backup_dir)
        manifest = BackupManifest.load(target / "metadata" / "backup-manifest.json")
        report = [item.to_dict() for item in evaluate_compatibility(manifest, detect_system(), detect_desktop())]
        print(json.dumps(report, indent=2))
        return 0

    if args.command == "github":
        target = args.dir or Path(settings.backup_dir)
        if args.action == "status":
            st = check_gh_auth()
            print(json.dumps({"gh_installed": st.gh_installed, "authenticated": st.authenticated, "username": st.username, "details": st.details}, indent=2))
        elif args.action == "versions":
            print(json.dumps(GitBackupSync(target).list_versions(), indent=2))
        elif args.action == "push":
            sync = GitBackupSync(target)
            sync.commit_snapshot("manual-sync")
            sync.push()
            print("Pushed backup repository to origin.")
        return 0

    if args.command == "rollback":
        reverted = RollbackManager(paths.rollback_dir).rollback(args.snapshot)
        print(json.dumps({"reverted": reverted}, indent=2))
        return 0

    if args.command == "audit":
        target = args.dir or Path(settings.backup_dir)
        findings = audit_directory_for_secrets(target)
        print(json.dumps({"findings": findings, "clean": len(findings) == 0}, indent=2))
        return 0 if not findings else 2

    if args.command == "history":
        rows = [vars(r) for r in MetadataStore(paths.db_path).list_backups()]
        print(json.dumps(rows, indent=2))
        return 0

    if args.command == "gui":
        from mintrestore.gui.app import launch_gui

        return launch_gui(paths)

    return 0


if __name__ == "__main__":
    sys.exit(main())
