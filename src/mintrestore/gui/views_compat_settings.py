"""Compatibility Center, Settings, and Logs/Report GTK3 views."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # type: ignore

from mintrestore.gui.controller import GuiController


def build_compatibility_view(controller: GuiController) -> Gtk.Box:
    """Build Compatibility Center showing Compatible/Partial/Unsupported statuses."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)
    btn_refresh = Gtk.Button(label="Refresh Compatibility Check")
    box.pack_start(btn_refresh, False, False, 0)

    list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    scroll = Gtk.ScrolledWindow()
    scroll.add(list_box)
    box.pack_start(scroll, True, True, 0)

    def _refresh(_btn=None) -> None:
        for c in list_box.get_children():
            list_box.remove(c)
        items = controller.check_compatibility()
        if not items:
            list_box.pack_start(Gtk.Label(label="No backup manifest loaded to evaluate.", xalign=0), False, False, 0)
        for item in items:
            miss = f" | Missing: {', '.join(item.missing_dependencies)}" if item.missing_dependencies else ""
            lbl = Gtk.Label(
                label=f"[{item.status.value.upper()}] {item.category}: {item.reason}{miss}",
                xalign=0,
            )
            lbl.set_line_wrap(True)
            list_box.pack_start(lbl, False, False, 0)
        list_box.show_all()

    btn_refresh.connect("clicked", _refresh)
    _refresh()
    return box


def build_settings_view(controller: GuiController, on_log: callable) -> Gtk.Box:
    """Build Settings panel for GitHub repository, backup path, retention, and safety."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)
    grid = Gtk.Grid(column_spacing=12, row_spacing=8)

    ent_repo = Gtk.Entry(text=controller.settings.github_repo)
    ent_dir = Gtk.Entry(text=controller.settings.backup_dir)
    spin_ret = Gtk.SpinButton.new_with_range(1, 50, 1)
    spin_ret.set_value(controller.settings.retention_count)
    spin_size = Gtk.SpinButton.new_with_range(5, 500, 5)
    spin_size.set_value(controller.settings.max_file_size_mb)
    chk_priv = Gtk.CheckButton(label="Require private GitHub repository")
    chk_priv.set_active(controller.settings.github_private)
    chk_snap = Gtk.CheckButton(label="Create pre-restore rollback snapshot")
    chk_snap.set_active(controller.settings.create_pre_restore_snapshot)

    rows = [
        ("GitHub Repo (owner/name):", ent_repo),
        ("Local Backup Directory:", ent_dir),
        ("Backup Retention Count:", spin_ret),
        ("Max File Size (MB):", spin_size),
    ]
    for r, (label, widget) in enumerate(rows):
        grid.attach(Gtk.Label(label=label, xalign=0), 0, r, 1, 1)
        widget.set_hexpand(True)
        grid.attach(widget, 1, r, 1, 1)

    box.pack_start(grid, False, False, 0)
    box.pack_start(chk_priv, False, False, 0)
    box.pack_start(chk_snap, False, False, 0)

    btn_save = Gtk.Button(label="Save Settings")
    btn_save.get_style_context().add_class("suggested-action")
    status = Gtk.Label(label="", xalign=0)
    box.pack_start(btn_save, False, False, 0)
    box.pack_start(status, False, False, 0)

    def _save(_btn) -> None:
        controller.save_settings(
            github_repo=ent_repo.get_text().strip(),
            backup_dir=ent_dir.get_text().strip(),
            retention_count=int(spin_ret.get_value()),
            max_file_size_mb=int(spin_size.get_value()),
            github_private=chk_priv.get_active(),
            create_pre_restore_snapshot=chk_snap.get_active(),
        )
        status.set_text("Settings saved.")
        on_log("Saved MintRestore settings.")

    btn_save.connect("clicked", _save)
    return box
