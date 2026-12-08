"""Schrift Inter (SIL Open Font License) installieren und als Oberflächenschrift setzen."""
from . import paths
from .runner import Runner, gv_str

FAMILY = "Inter"
FILES = ["InterVariable.ttf", "InterVariable-Italic.ttf", "OFL-Inter.txt"]


def fonts_dir():
    return paths.home() / ".local/share/fonts/slaxx"


def system_has_inter() -> bool:
    out = Runner.read(["fc-list", ":", "family", "file"])
    for line in out.splitlines():
        if FAMILY in line.split(":")[-1].split(",") and str(fonts_dir()) not in line:
            return True
    return False


def install(r: Runner):
    if system_has_inter():
        r.say("Schrift Inter ist bereits installiert.")
        return
    for f in FILES:
        r.write_bytes(fonts_dir() / f, (paths.data_dir() / "fonts" / f).read_bytes())
    r.run(["fc-cache", "-f", str(fonts_dir())], check=False)
    r.say("Schrift Inter installiert.")


def activate(r: Runner, size: int):
    ui = f"{FAMILY} {size}"
    r.gset("org.cinnamon.desktop.interface", "font-name", gv_str(ui))
    r.gset("org.cinnamon.desktop.wm.preferences", "titlebar-font", gv_str(f"{FAMILY} Bold {size}"))
    r.gset_optional("org.gnome.desktop.interface", "font-name", gv_str(ui))
    r.gset_optional("org.gnome.desktop.interface", "document-font-name", gv_str(ui))
    r.gset_optional("org.gnome.desktop.wm.preferences", "titlebar-font", gv_str(f"{FAMILY} Bold {size}"))
    r.gset_optional("org.nemo.desktop", "font", gv_str(ui))


def remove(r: Runner):
    r.remove(fonts_dir())
    r.run(["fc-cache", "-f"], check=False)
