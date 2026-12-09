"""Google Antigravity IDE settings, keybindings, snippets, and extensions adapter."""

from pathlib import Path

from mintrestore.adapters.vscode import BaseIdeAdapter


class AntigravityAdapter(BaseIdeAdapter):
    """Backs up and restores Antigravity IDE configs, local extensions, and gallery extensions."""

    name = "antigravity"
    category = "developer-tools"
    description = "Antigravity IDE settings, keybindings, snippets, and extensions"
    cli_command = "antigravity"
    user_rel = Path(".config/Antigravity IDE/User")
    ext_root_rel = Path(".antigravity-ide/extensions")
    argv_rel = None
    backup_prefix = Path("developer-tools/antigravity")
