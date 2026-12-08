"""Cinnamon-Applets: installieren, Einstellungen vorbelegen, neu laden."""
import json
from pathlib import Path

from . import paths
from .runner import Runner

OWN_APPLETS = ["slaxx-appname@slaxx", "slaxx-dock@slaxx"]


def install_own(r: Runner):
    for uuid in OWN_APPLETS:
        r.copytree(paths.data_dir() / "applets" / uuid, paths.applets_dir() / uuid)


def remove_own(r: Runner):
    for uuid in OWN_APPLETS:
        r.remove(paths.applets_dir() / uuid)


def exists(uuid: str) -> bool:
    return (paths.SYSTEM_APPLETS / uuid).is_dir() or (paths.applets_dir() / uuid).is_dir()


def seed(r: Runner, uuid: str, inst: int, values: dict):
    """Werte für eine Applet-Instanz setzen.

    Neue Datei: Minimaldatei mit fremder Prüfsumme – Cinnamon ergänzt beim Laden alle
    Schlüssel aus dem Schema und übernimmt unsere Werte.
    Vorhandene Datei: nur die 'value'-Felder ändern (Cinnamon bemerkt die Änderung)."""
    f = paths.spices_dir() / uuid / f"{inst}.json"
    data = None
    if f.exists():
        try:
            data = json.loads(f.read_text())
        except ValueError:
            data = None
    if data is None:
        data = {"__md5__": "slaxx-seed"}
    for k, v in values.items():
        if isinstance(data.get(k), dict):
            data[k]["value"] = v
        else:
            data[k] = {"value": v}
    r.write_text(f, json.dumps(data, indent=4))


def reload(r: Runner, uuid: str):
    """Lädt ein laufendes Applet neu, damit geänderter Code sofort aktiv wird."""
    r.run(["dbus-send", "--session", "--dest=org.Cinnamon.LookingGlass", "--type=method_call",
           "/org/Cinnamon/LookingGlass", "org.Cinnamon.LookingGlass.ReloadExtension",
           f"string:{uuid}", "string:APPLET"], check=False)


def desktop_files(candidates):
    """Erste vorhandene .desktop-Datei je Gruppe von Alternativen."""
    dirs = [paths.home() / ".local/share/applications", Path("/usr/share/applications"),
            Path("/var/lib/flatpak/exports/share/applications"),
            paths.home() / ".local/share/flatpak/exports/share/applications"]
    found = []
    for group in candidates:
        for name in group:
            if any((d / name).exists() for d in dirs):
                found.append(name)
                break
    return found
