"""Desktop environment, Cinnamon, and GTK version detection."""

from dataclasses import asdict, dataclass
import os
import shutil
import subprocess


@dataclass
class DesktopInfo:
    """Detected desktop environment and toolkit metadata."""

    desktop_env: str
    session_type: str
    cinnamon_version: str
    gtk_version: str
    has_dconf: bool
    has_gsettings: bool

    def to_dict(self) -> dict:
        return asdict(self)


def _run_version(cmd: list[str]) -> str:
    if not shutil.which(cmd[0]):
        return ""
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=3, check=False)
        return res.stdout.strip()
    except Exception:
        return ""


def detect_gtk_version() -> str:
    """Detect installed GTK major.minor version via PyGObject if present."""
    try:
        import gi

        for ver in ("4.0", "3.0"):
            try:
                gi.require_version("Gtk", ver)
                from gi.repository import Gtk  # type: ignore

                return f"{Gtk.get_major_version()}.{Gtk.get_minor_version()}.{Gtk.get_micro_version()}"
            except Exception:
                continue
    except Exception:
        pass
    return "unknown"


def detect_desktop(env: dict[str, str] | None = None) -> DesktopInfo:
    """Detect current desktop environment, display protocol, and Cinnamon/GTK versions."""
    environ = env if env is not None else dict(os.environ)
    raw_de = environ.get("XDG_CURRENT_DESKTOP") or environ.get("DESKTOP_SESSION") or "unknown"
    norm_de = "cinnamon" if "cinnamon" in raw_de.lower() else raw_de.lower()
    session_type = environ.get("XDG_SESSION_TYPE", "x11")

    cinnamon_raw = _run_version(["cinnamon", "--version"])
    cinnamon_ver = cinnamon_raw.split()[-1] if cinnamon_raw else ""

    return DesktopInfo(
        desktop_env=norm_de,
        session_type=session_type,
        cinnamon_version=cinnamon_ver,
        gtk_version=detect_gtk_version(),
        has_dconf=shutil.which("dconf") is not None,
        has_gsettings=shutil.which("gsettings") is not None,
    )
