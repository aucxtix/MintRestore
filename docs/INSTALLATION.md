# Installation & GitHub Setup

## Local Installation

```bash
cd MintRestore
./scripts/install.sh
```

This installs `mintrestore` to `~/.local/bin/mintrestore` and registers the desktop application launcher in `~/.local/share/applications/mintrestore.desktop`.

### Optional GTK4 / Libadwaita Dependencies

MintRestore runs out of the box on Linux Mint Cinnamon's built-in **GTK3** bindings. To use the GTK4 + Libadwaita frontend where available:

```bash
sudo apt-get install -y gir1.2-gtk-4.0 gir1.2-adw-1
```

## One-Time Private GitHub Backup Setup

MintRestore never hardcodes tokens. It delegates authentication to the official GitHub CLI (`gh`):

```bash
gh auth login
gh repo create mintrestore-backup --private
mintrestore backup --push
```

On a fresh Linux Mint machine, authenticate with `gh auth login`, then run:

```bash
mintrestore restore --repo <owner>/mintrestore-backup --dry-run
mintrestore restore --repo <owner>/mintrestore-backup
```
