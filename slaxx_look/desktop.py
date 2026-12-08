"""Schreibtisch: Laufwerks-Symbol „Slaxx OS“ oben rechts.

Nemo erlaubt kein Umbenennen des eingebauten „Rechner“-Symbols. Darum legt Slaxx Look
einen eigenen Starter „Slaxx OS“ (Laufwerks-Symbol, öffnet „Rechner“) auf den
Schreibtisch und schiebt ihn über die Nemo-Metadaten nach oben rechts."""
import os
import re
import subprocess
from pathlib import Path

from . import paths
from .runner import Runner

FILE_NAME = "slaxx-os.desktop"
LAUNCHER = """[Desktop Entry]
Type=Application
Name=Slaxx OS
Comment=Laufwerke und Speicherplatz
Icon=drive-harddisk
Exec=nemo computer:///
Terminal=false
X-Slaxx-Look=true
"""


def desktop_dir() -> Path:
    out = Runner.read(["xdg-user-dir", "DESKTOP"])
    return Path(out) if out and out != str(paths.home()) else paths.home() / "Desktop"


def launcher_path() -> Path:
    return desktop_dir() / FILE_NAME


def _screen_width() -> int:
    """Breite des Hauptbildschirms – über GDK (X11 und Wayland), sonst xrandr, sonst 1920."""
    try:
        import gi
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk
        display = Gdk.Display.get_default()
        if display is not None:
            mon = display.get_primary_monitor() or display.get_monitor(0)
            if mon is not None:
                return mon.get_geometry().width
    except (ImportError, ValueError, AttributeError):
        pass
    out = Runner.read(["xrandr", "--current"])
    m = re.search(r" primary (\d+)x\d+\+", out) or re.search(r"current (\d+) x", out)
    return int(m.group(1)) if m else 1920


def _restart_nemo_desktop(r: Runner):
    if r.dry or not Runner.read(["pgrep", "-x", "nemo-desktop"]):
        return
    r.run(["nemo-desktop", "--quit"], check=False)
    if not r.dry:
        subprocess.Popen(["nemo-desktop"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)


def install(r: Runner):
    f = launcher_path()
    new = not f.exists()
    r.write_text(f, LAUNCHER)
    if r.dry:
        return
    os.chmod(f, 0o755)
    r.run(["gio", "set", str(f), "metadata::trusted", "true"], check=False)
    if new:
        x = max(0, _screen_width() - 140)
        r.run(["gio", "set", str(f), "metadata::nemo-icon-position", f"{x},40"], check=False)
        _restart_nemo_desktop(r)
    r.say(f"Schreibtisch-Symbol „Slaxx OS“ angelegt ({f})")


def remove(r: Runner):
    f = launcher_path()
    if f.exists() and "X-Slaxx-Look=true" in f.read_text(errors="ignore"):
        r.remove(f)
