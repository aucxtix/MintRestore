"""Native GTK4 + Libadwaita desktop frontend for MintRestore."""

from mintrestore.gui.controller import GuiController


def run_gtk4(controller: GuiController) -> int:
    """Launch GTK4 + Libadwaita window when typelibs are installed."""
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, GLib, Gtk  # type: ignore

    class MintRestoreAdwApp(Adw.Application):
        def __init__(self) -> None:
            super().__init__(application_id="org.mintrestore.App")

        def do_activate(self) -> None:
            win = Adw.ApplicationWindow(application=self, title="MintRestore", default_width=980, default_height=680)
            toolbar = Adw.ToolbarView()
            header = Adw.HeaderBar()
            stack = Adw.ViewStack()
            switcher = Adw.ViewSwitcher(stack=stack, policy=Adw.ViewSwitcherPolicy.WIDE)
            header.set_title_widget(switcher)
            toolbar.add_top_bar(header)

            snap = controller.get_dashboard()
            dash_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=18, margin_bottom=18, margin_start=24, margin_end=24)
            grp = Adw.PreferencesGroup(title="System & Backup Overview")
            for title, val in [
                ("Operating System", snap.os_label),
                ("Desktop Environment", snap.de_label),
                ("Last Backup", f"{snap.last_backup_tag} ({snap.last_backup_date})"),
                ("Backup Size", snap.backup_size_label),
                ("Detected Adapters", str(snap.detected_apps_count)),
                ("Repository", snap.repo_status),
            ]:
                row = Adw.ActionRow(title=title, subtitle=val)
                grp.add(row)
            dash_box.append(grp)

            bkp_btn = Gtk.Button(label="Run Backup Now", css_classes=["suggested-action"])
            status_lbl = Gtk.Label(label="")
            bkp_btn.connect(
                "clicked",
                lambda *_: controller.run_async(
                    lambda: controller.run_backup(None, dry_run=False),
                    lambda res, err: GLib.idle_add(
                        status_lbl.set_text,
                        f"Error: {err}" if err else f"Backup {res.version_tag} saved ({len(res.assets)} files).",
                    ),
                ),
            )
            dash_box.append(bkp_btn)
            dash_box.append(status_lbl)

            stack.add_titled(dash_box, "dashboard", "Dashboard")
            toolbar.set_content(stack)
            win.set_content(toolbar)
            win.present()

    return MintRestoreAdwApp().run(None)
