"""Interactive GTK3 Backup Manager and Restore Manager views."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # type: ignore

from mintrestore.gui.controller import GuiController


def _make_check_list(items: list[tuple[str, str, bool]]) -> tuple[Gtk.Box, dict[str, Gtk.CheckButton]]:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    checks: dict[str, Gtk.CheckButton] = {}
    for key, desc, active in items:
        cb = Gtk.CheckButton(label=f"{key.title()} — {desc}")
        cb.set_active(active)
        checks[key] = cb
        box.pack_start(cb, False, False, 0)
    return box, checks


def build_backup_view(controller: GuiController, on_log: callable) -> Gtk.Box:
    """Build Backup Manager tab with scan, select-all, backup, and GitHub push."""
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)

    search = Gtk.SearchEntry(placeholder_text="Filter categories...")
    outer.pack_start(search, False, False, 0)

    items = controller.list_categories()
    list_box, checks = _make_check_list(items)
    scroll = Gtk.ScrolledWindow()
    scroll.add(list_box)
    outer.pack_start(scroll, True, True, 0)

    def _on_search(_entry) -> None:
        q = search.get_text().strip().lower()
        for k, cb in checks.items():
            cb.set_visible(not q or q in cb.get_label().lower() or q in k.lower())

    search.connect("search-changed", _on_search)

    controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    btn_all = Gtk.Button(label="Select All")
    btn_none = Gtk.Button(label="Deselect All")
    chk_push = Gtk.CheckButton(label="Push to GitHub")
    btn_scan = Gtk.Button(label="Rescan")
    btn_run = Gtk.Button(label="Create Backup")
    btn_run.get_style_context().add_class("suggested-action")
    for w in (btn_all, btn_none, chk_push, btn_scan, btn_run):
        controls.pack_start(w, False, False, 0)
    outer.pack_start(controls, False, False, 0)

    progress = Gtk.ProgressBar()
    outer.pack_start(progress, False, False, 0)

    btn_all.connect("clicked", lambda *_: [c.set_active(True) for c in checks.values()])
    btn_none.connect("clicked", lambda *_: [c.set_active(False) for c in checks.values()])
    btn_scan.connect(
        "clicked",
        lambda *_: [
            cb.set_active(det)
            for (k, _d, det) in controller.list_categories()
            for cb in ([checks[k]] if k in checks else [])
        ],
    )

    def _start_backup(_btn) -> None:
        selected = [k for k, cb in checks.items() if cb.get_active()]
        progress.set_fraction(0.25)
        progress.set_text("Backing up selected categories...")
        progress.set_show_text(True)

        def _done(res, err) -> None:
            def _ui() -> None:
                progress.set_fraction(1.0 if not err else 0.0)
                msg = f"Backup failed: {err}" if err else f"Saved {res.version_tag}: {len(res.assets)} files ({res.total_bytes} bytes)"
                progress.set_text(msg)
                on_log(msg)
            GLib.idle_add(_ui)

        controller.run_async(
            lambda: controller.run_backup(selected, dry_run=False, push=chk_push.get_active()),
            _done,
        )

    btn_run.connect("clicked", _start_backup)
    return outer


def build_restore_view(controller: GuiController, on_log: callable) -> Gtk.Box:
    """Build Restore Manager tab with repo connect, version browser, dry-run, and restore."""
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)

    repo_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    repo_entry = Gtk.Entry()
    repo_entry.set_placeholder_text("GitHub repo (owner/name) or leave blank for local")
    repo_entry.set_text(controller.settings.github_repo)
    btn_load = Gtk.Button(label="Load Backup")
    repo_bar.pack_start(repo_entry, True, True, 0)
    repo_bar.pack_start(btn_load, False, False, 0)
    outer.pack_start(repo_bar, False, False, 0)

    cat_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    scroll = Gtk.ScrolledWindow()
    scroll.add(cat_box)
    outer.pack_start(scroll, True, True, 0)

    checks: dict[str, Gtk.CheckButton] = {}
    status = Gtk.Label(label="Load a backup repository to preview restorable categories.")
    outer.pack_start(status, False, False, 0)

    def _populate(_btn=None) -> None:
        for child in cat_box.get_children():
            cat_box.remove(child)
        checks.clear()
        try:
            manifest, versions = controller.load_backup_items(repo_entry.get_text().strip())
        except Exception as exc:
            status.set_text(f"Error loading backup: {exc}")
            return
        if not manifest:
            status.set_text("No backup manifest found yet.")
            return
        for cat in manifest.categories:
            cb = Gtk.CheckButton(label=f"{cat} ({sum(1 for a in manifest.assets if a.category == cat)} items)")
            cb.set_active(True)
            checks[cat] = cb
            cat_box.pack_start(cb, False, False, 0)
        cat_box.show_all()
        status.set_text(f"Loaded {manifest.version_tag} | Tags: {', '.join(versions) or 'local'}")

    btn_load.connect("clicked", _populate)

    actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    chk_dry = Gtk.CheckButton(label="Dry-Run Preview Only")
    chk_dry.set_active(True)
    chk_pkgs = Gtk.CheckButton(label="Install Packages")
    btn_all = Gtk.Button(label="Select All")
    btn_none = Gtk.Button(label="Deselect All")
    btn_restore = Gtk.Button(label="Start Restore")
    btn_restore.get_style_context().add_class("suggested-action")
    for w in (chk_dry, chk_pkgs, btn_all, btn_none, btn_restore):
        actions.pack_start(w, False, False, 0)
    outer.pack_start(actions, False, False, 0)

    btn_all.connect("clicked", lambda *_: [c.set_active(True) for c in checks.values()])
    btn_none.connect("clicked", lambda *_: [c.set_active(False) for c in checks.values()])

    def _run_restore(_btn) -> None:
        selected = [k for k, cb in checks.items() if cb.get_active()]
        dry = chk_dry.get_active()
        status.set_text("Running restore...")

        def _done(res, err) -> None:
            def _ui() -> None:
                if err:
                    status.set_text(f"Restore failed: {err}")
                    on_log(f"Restore error: {err}")
                else:
                    report, items = res
                    status.set_text(f"Restore finished ({len(items)} items, dry_run={dry}).")
                    on_log(report)
            GLib.idle_add(_ui)

        controller.run_async(
            lambda: controller.run_restore(selected, dry_run=dry, with_packages=chk_pkgs.get_active()),
            _done,
        )

    btn_restore.connect("clicked", _run_restore)
    _populate()
    return outer
