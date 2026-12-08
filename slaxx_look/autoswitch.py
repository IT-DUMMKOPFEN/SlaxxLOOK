"""Automatisches Umschalten hell/dunkel nach Uhrzeit.

- kopiert Slaxx Look nach ~/.local/share/slaxx-look/app (+ Befehl ~/.local/bin/slaxx-look),
  damit der Zeitplan unabhängig vom entpackten Download-Ordner läuft,
- legt einen systemd-Benutzer-Timer an (feuert zu beiden Uhrzeiten, holt Verpasstes nach),
- und einen Autostart-Eintrag, der beim Anmelden einmal prüft.
"""
import shutil
import subprocess
from pathlib import Path

from . import paths
from .modes import parse_time
from .runner import Runner

UNIT = "slaxx-look-auto"


def app_dir() -> Path:
    return paths.state_dir() / "app"


def bin_link() -> Path:
    return paths.home() / ".local/bin/slaxx-look"


def systemd_dir() -> Path:
    return paths.home() / ".config/systemd/user"


def autostart_file() -> Path:
    return paths.home() / ".config/autostart/slaxx-look-auto.desktop"


def _launcher_text() -> str:
    return ("#!/usr/bin/env python3\n"
            "import sys\n"
            f"sys.path.insert(0, {str(app_dir())!r})\n"
            "from slaxx_look.cli import main\n"
            "sys.exit(main())\n")


def menu_entry() -> Path:
    return paths.home() / ".local/share/applications/slaxx-look.desktop"


def exe_path() -> Path:
    """Befehl, den Zeitplan und Autostart aufrufen."""
    return Path("/usr/bin/slaxx-look") if paths.is_system_install() else app_dir() / "slaxx-look"


def _remove_user_copy(r: Runner):
    if bin_link().is_symlink():
        r.remove(bin_link())
    r.remove(menu_entry())
    r.remove(app_dir())


def install_app(r: Runner):
    """Slaxx Look (Code + Daten) in den Benutzerordner kopieren und ins Menü eintragen.
    So laufen Zeitplan und Oberfläche unabhängig vom entpackten Download-Ordner.
    Beim .deb-Paket ist das unnötig – dann wird eine alte Benutzer-Kopie entfernt,
    damit sie das Paket nicht überdeckt (~/.local/bin steht im PATH vor /usr/bin)."""
    if paths.is_system_install():
        if app_dir().exists() or bin_link().is_symlink() or menu_entry().exists():
            r.say("Entferne alte Benutzer-Kopie (jetzt als Paket installiert).")
            _remove_user_copy(r)
        return
    src = paths.PACKAGE_DIR
    if src.resolve() != (app_dir() / "slaxx_look").resolve():
        r.remove(app_dir())
        if r.dry:
            r.say(f"[dry-run] kopiere {src} und Daten -> {app_dir()}")
        else:
            ignore = shutil.ignore_patterns("__pycache__")
            shutil.copytree(src, app_dir() / "slaxx_look", ignore=ignore)
            shutil.copytree(paths.data_dir(), app_dir() / "data", ignore=ignore)
    _write_launchers(r)


def _write_launchers(r: Runner):
    r.write_text(app_dir() / "slaxx-look", _launcher_text())
    if not r.dry:
        (app_dir() / "slaxx-look").chmod(0o755)
        bin_link().parent.mkdir(parents=True, exist_ok=True)
        if bin_link().is_symlink() or bin_link().exists():
            bin_link().unlink()
        bin_link().symlink_to(app_dir() / "slaxx-look")
    r.write_text(menu_entry(),
                 "[Desktop Entry]\nType=Application\nName=Slaxx Look\n"
                 "Comment=Darstellung von Slaxx OS einstellen\n"
                 f"Exec={app_dir() / 'slaxx-look'} gui\n"
                 f"Icon={app_dir() / 'data/assets/slaxx-logo.svg'}\n"
                 "Categories=Settings;DesktopSettings;\nStartupNotify=true\n")


def _systemctl(r: Runner, *args):
    r.run(["systemctl", "--user", *args], check=False)


def enable(r: Runner, cfg: dict):
    light, dark = parse_time(cfg["auto_light"]), parse_time(cfg["auto_dark"])
    exe = exe_path()
    r.write_text(systemd_dir() / f"{UNIT}.service",
                 "[Unit]\nDescription=Slaxx Look: hell/dunkel nach Uhrzeit\n\n"
                 f"[Service]\nType=oneshot\nExecStart={exe} switch --auto\n")
    r.write_text(systemd_dir() / f"{UNIT}.timer",
                 "[Unit]\nDescription=Slaxx Look: Zeitplan hell/dunkel\n\n"
                 "[Timer]\n"
                 f"OnCalendar=*-*-* {light.strftime('%H:%M')}:00\n"
                 f"OnCalendar=*-*-* {dark.strftime('%H:%M')}:00\n"
                 "Persistent=true\nAccuracySec=30s\n\n"
                 "[Install]\nWantedBy=timers.target\n")
    r.write_text(autostart_file(),
                 "[Desktop Entry]\nType=Application\nName=Slaxx Look (hell/dunkel)\n"
                 f"Exec={exe} switch --auto\nX-GNOME-Autostart-Delay=3\nNoDisplay=true\n")
    _systemctl(r, "daemon-reload")
    _systemctl(r, "enable", "--now", f"{UNIT}.timer")
    r.say(f"Automatik aktiv: hell ab {light.strftime('%H:%M')}, dunkel ab {dark.strftime('%H:%M')}")


def disable(r: Runner, remove_app: bool = False):
    _systemctl(r, "disable", "--now", f"{UNIT}.timer")
    for f in (systemd_dir() / f"{UNIT}.timer", systemd_dir() / f"{UNIT}.service", autostart_file()):
        r.remove(f)
    _systemctl(r, "daemon-reload")
    if remove_app:
        _remove_user_copy(r)


def is_enabled() -> bool:
    return (systemd_dir() / f"{UNIT}.timer").exists()


def next_run() -> str:
    try:
        out = subprocess.run(["systemctl", "--user", "list-timers", f"{UNIT}.timer", "--no-legend"],
                             capture_output=True, text=True).stdout.strip()
        return " ".join(out.split()[:4]) if out else ""
    except FileNotFoundError:
        return ""

