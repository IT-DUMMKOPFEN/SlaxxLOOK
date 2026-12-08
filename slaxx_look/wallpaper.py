"""Hintergrundbilder installieren und setzen."""
from . import paths
from .runner import Runner, gv_str


def available():
    """Installierte Hintergründe; vor der ersten Installation die mitgelieferten.
    (Die Kopie für den Zeitplan hat keinen data-Ordner – daher zuerst der installierte Ordner.)"""
    for d in (paths.wallpapers_dir(), paths.data_dir() / "wallpapers"):
        if d.exists():
            names = sorted(p.name for p in d.glob("*.jpg"))
            if names:
                return names
    return []


def install(r: Runner):
    r.copytree(paths.data_dir() / "wallpapers", paths.wallpapers_dir())
    lst = paths.bg_user_folders()
    folders = lst.read_text().splitlines() if lst.exists() else []
    if str(paths.wallpapers_dir()) not in folders:
        r.write_text(lst, "\n".join(folders + [str(paths.wallpapers_dir())]) + "\n")


def set_wallpaper(r: Runner, name: str):
    if name not in available():
        r.say(f"Hintergrund {name} nicht gefunden – übersprungen")
        return
    uri = (paths.wallpapers_dir() / name).as_uri()
    r.gset("org.cinnamon.desktop.background", "picture-uri", gv_str(uri))
    r.gset("org.cinnamon.desktop.background", "picture-options", "'zoom'")
