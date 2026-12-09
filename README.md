# MintRestore

**MintRestore** is a Personal Linux Environment Backup & Restore System built for **Linux Mint Cinnamon** (with modular compatibility support for Ubuntu and Debian).

Instead of cloning an entire disk, MintRestore selectively backs up and restores your personalized desktop environment: Cinnamon panels and taskbar, applets, desklets, extensions, GTK/icon/cursor themes (including custom icon packs), fonts, wallpapers, Kitty terminal configs, shell scripts, browser preferences, VS Code settings/extensions, and application inventories.

## Quick Start

```bash
# Install the local launcher (~/.local/bin/mintrestore)
./scripts/install.sh

# Scan detected customizations
mintrestore scan

# Create an incremental backup snapshot
mintrestore backup

# Check for accidental secrets before pushing
mintrestore audit

# Preview a restore without modifying files
mintrestore restore --dry-run

# Restore including backed-up APT/Flatpak/Snap packages
mintrestore restore --with-packages

# Revert using a timestamped rollback snapshot
mintrestore rollback ~/.local/share/mintrestore/rollbacks/<snapshot>

# Launch the native GTK desktop GUI
mintrestore gui
```

## One-Command Fresh Install Bootstrap

On a fresh Linux Mint installation:

```bash
./scripts/bootstrap.sh <your-github-username>/mintrestore-backup
```

## Architecture

- `src/mintrestore/core/` — Configuration, versioned manifest schema, reports, filesystem safety
- `src/mintrestore/detection/` — OS/kernel/distro and Cinnamon/GTK version detection
- `src/mintrestore/adapters/` — Cinnamon, Nemo, Themes, Appearance, Fonts, Kitty, Shell, VS Code, DevTools, Firefox, Brave/Chromium, Applications
- `src/mintrestore/package_managers/` — APT, Flatpak, Snap, and AppImage inventories
- `src/mintrestore/compatibility/` — Distro adapters and compatibility evaluation matrix
- `src/mintrestore/restore/` — Planner, dry-run preview, timestamped rollback, and verification
- `src/mintrestore/github/` — `gh` CLI authentication, private repo validation, incremental git sync
- `src/mintrestore/gui/` — Native GTK4+Libadwaita & GTK3 Linux Mint desktop interface
