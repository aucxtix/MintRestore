# Backup Manifest Specification & Compatibility Matrix

## Manifest Schema (`schema_version = "1.0"`)

Stored at `metadata/backup-manifest.json` inside the backup repository:

- `schema_version`: Manifest format version (`1.0`). Older versions (`0.9`) are migrated automatically by `mintrestore.migrations.manifest_migrator`.
- `app_version`: MintRestore release version.
- `version_tag`: Snapshot tag (e.g., `v20261209-145600`).
- `system_info`: Source OS (`distro_id`, `distro_version`, `base_distro`, `kernel`, `architecture`, `package_manager`).
- `desktop_info`: Desktop environment (`desktop_env`, `session_type`, `cinnamon_version`, `gtk_version`).
- `categories`: List of captured backup categories.
- `assets`: Array of `BackupAsset` objects (`category`, `adapter`, `relative_path`, `target_path`, `sha256`, `size_bytes`, `mode`, `is_symlink`, `symlink_target`).
- `packages`: Per-adapter metadata (active themes, VS Code extension IDs, APT/Flatpak/AppImage inventories).
- `incremental_reused`: Count of unchanged files reused via SHA-256 comparison.

## Compatibility Statuses

| Status | Meaning |
| --- | --- |
| `compatible` | Target OS, DE, and helper binaries match requirements |
| `partially_compatible` | Cross-distro mapping (e.g., Mint -> Ubuntu/Debian) or non-APT fallback |
| `requires_manual_action` | Missing helper binary such as `dconf-cli` |
| `unsupported` | DE-specific configs (e.g., Cinnamon panels on GNOME) |
