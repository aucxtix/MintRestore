"""Native GTK3 desktop shell and entrypoint selecting GTK4/Adw or GTK3."""

from mintrestore.core.config import AppPaths
from mintrestore.gui.controller import GuiController


def _gtk4_available() -> bool:
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        from gi.repository import Adw, Gtk  # noqa: F401
        return True
    except Exception:
        return False


def launch_gui(paths: AppPaths | None = None) -> int:
    """Launch GTK4+Libadwaita if available, otherwise native GTK3 for Linux Mint Cinnamon."""
    controller = GuiController(paths=paths)
    if _gtk4_available():
        from mintrestore.gui.app_gtk4 import run_gtk4

        return run_gtk4(controller)
    from mintrestore.gui.app_gtk3 import run_gtk3

    return run_gtk3(controller)
