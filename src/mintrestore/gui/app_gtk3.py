"""Native GTK3 desktop shell for MintRestore on Linux Mint Cinnamon."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # type: ignore

from mintrestore.gui.controller import GuiController
from mintrestore.gui.views_backup_restore import build_backup_view, build_restore_view
from mintrestore.gui.views_compat_settings import build_compatibility_view, build_settings_view


def run_gtk3(controller: GuiController) -> int:
    """Launch native GTK3 MintRestore application window."""

    class MintRestoreGtk3App(Gtk.Application):
        def __init__(self) -> None:
            super().__init__(application_id="org.mintrestore.App")

        def do_activate(self) -> None:
            win = Gtk.ApplicationWindow(application=self, title="MintRestore")
            win.set_default_size(980, 680)

            header = Gtk.HeaderBar(title="MintRestore", subtitle="Personal Linux Environment Backup & Restore")
            header.set_show_close_button(True)
            win.set_titlebar(header)

            root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            stack = Gtk.Stack()
            stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
            sidebar = Gtk.StackSidebar(stack=stack)
            sidebar.set_size_request(210, -1)

            log_buf = Gtk.TextBuffer()

            def _append_log(line: str) -> None:
                end = log_buf.get_end_iter()
                log_buf.insert(end, line + "\n")

            # Dashboard view
            dash = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=18)
            snap = controller.get_dashboard()
            rows = [
                ("Operating System", snap.os_label),
                ("Desktop Environment", snap.de_label),
                ("Last Backup", f"{snap.last_backup_tag} ({snap.last_backup_date})"),
                ("Backup Size", snap.backup_size_label),
                ("Detected Adapters", str(snap.detected_apps_count)),
                ("Saved Config Files", str(snap.saved_configs_count)),
                ("Repository", snap.repo_status),
            ]
            grid = Gtk.Grid(column_spacing=18, row_spacing=8)
            for idx, (k, v) in enumerate(rows):
                lbl_k = Gtk.Label(label=f"<b>{k}</b>", use_markup=True, xalign=0)
                lbl_v = Gtk.Label(label=v, xalign=0, selectable=True)
                grid.attach(lbl_k, 0, idx, 1, 1)
                grid.attach(lbl_v, 1, idx, 1, 1)
            dash.pack_start(grid, False, False, 0)

            log_view = Gtk.TextView(buffer=log_buf, editable=False, monospace=True)
            log_scroll = Gtk.ScrolledWindow()
            log_scroll.add(log_view)
            dash.pack_start(Gtk.Label(label="<b>Activity & Reports</b>", use_markup=True, xalign=0), False, False, 0)
            dash.pack_start(log_scroll, True, True, 0)

            stack.add_titled(dash, "dashboard", "Dashboard")
            stack.add_titled(build_backup_view(controller, _append_log), "backup", "Backup Manager")
            stack.add_titled(build_restore_view(controller, _append_log), "restore", "Restore Manager")
            stack.add_titled(build_compatibility_view(controller), "compat", "Compatibility Center")
            stack.add_titled(build_settings_view(controller, _append_log), "settings", "Settings")

            root.pack_start(sidebar, False, False, 0)
            root.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)
            root.pack_start(stack, True, True, 0)
            win.add(root)
            win.show_all()

    return MintRestoreGtk3App().run(None)
