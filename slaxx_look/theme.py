"""Themes Slaxx-Dark / Slaxx-Light installieren und aktivieren.

Die fertigen Themes liegen in data/themes/ (gebaut mit tools/build_themes.py aus Mint-Y).
Bei der Installation werden
  - die Leisten-/Dock-Platzhalter in cinnamon.css ausgefüllt,
  - die Akzentfarbe ersetzt, falls eine andere als #2F7DE1 gewählt ist.
Beide Varianten werden installiert, damit das Umschalten hell/dunkel sofort geht."""
import re

from . import paths, themebuild
from .runner import Runner, gv_str

BUILD_ACCENT = "#2F7DE1"
THEMES = {"dunkel": "Slaxx-Dark", "hell": "Slaxx-Light"}
OWN_THEMES = ["Slaxx-Dark", "Slaxx-Light", "Slaxx-Proto"]
BUTTON_LAYOUT = "close,minimize,maximize:"
ACCENT_EXTS = {".css", ".svg"}


def _render_cinnamon(tpl: str, cfg: dict) -> str:
    return (tpl.replace("@DOCK_PAD_TOP@", "0")
               .replace("@DOCK_PAD_BOTTOM@", str(max(0, int(cfg["dock_gap"]))))
               .replace("@ACCENT@", cfg["accent"]))


def install(r: Runner, cfg: dict):
    accent = cfg["accent"]
    custom = accent.upper() != BUILD_ACCENT
    rebuild = custom and themebuild.available()
    if custom:
        r.say("Akzentfarbe " + accent + (": Themes werden neu übersetzt" if rebuild else
              ": direkt ersetzt (für passende Hover-Töne python3-libsass installieren)"))
    for name in THEMES.values():
        src = paths.data_dir() / "themes" / name
        dst = paths.themes_dir() / name
        r.copytree(src, dst)
        tpl = (src / "cinnamon" / "cinnamon.css.in").read_text(encoding="utf-8")
        if rebuild and not r.dry:
            try:
                tpl = themebuild.compile_theme(name, accent, dst)
            except Exception as e:          # Übersetzen ist Kür – notfalls direkt ersetzen
                r.say(f"Neu-Übersetzen von {name} fehlgeschlagen ({e}) – ersetze direkt.")
        r.write_text(dst / "cinnamon" / "cinnamon.css", _render_cinnamon(tpl, cfg))
        r.remove(dst / "cinnamon" / "cinnamon.css.in")
        if custom and not r.dry:
            pattern = re.compile(re.escape(BUILD_ACCENT), re.IGNORECASE)
            for f in dst.rglob("*"):
                if f.is_file() and f.suffix in ACCENT_EXTS:
                    text = f.read_text(encoding="utf-8", errors="ignore")
                    new = pattern.sub(accent, text)
                    if new != text:
                        f.write_text(new, encoding="utf-8")
    r.remove(paths.themes_dir() / "Slaxx-Proto")      # Prototyp-Theme wird nicht mehr gebraucht


def activate(r: Runner, mode: str, reload_same: bool = True):
    name = THEMES[mode]
    dark = mode == "dunkel"
    if reload_same and not r.dry and r.gget("org.cinnamon.desktop.interface", "gtk-theme") == name:
        # gleicher Name, aber neue Dateien: kurz umschalten, damit offene Apps neu laden
        r.gset("org.cinnamon.desktop.interface", "gtk-theme", gv_str("Adwaita"))
    r.gset("org.cinnamon.theme", "name", gv_str(name))
    r.gset("org.cinnamon.desktop.interface", "gtk-theme", gv_str(name))
    r.gset("org.cinnamon.desktop.wm.preferences", "theme", gv_str(name))
    r.gset("org.cinnamon.desktop.wm.preferences", "button-layout", gv_str(BUTTON_LAYOUT))
    # für GNOME-/libadwaita-Apps (nur wenn die Schemas existieren)
    r.gset_optional("org.gnome.desktop.interface", "gtk-theme", gv_str(name))
    r.gset_optional("org.gnome.desktop.interface", "color-scheme", gv_str("prefer-dark" if dark else "default"))
    r.gset_optional("org.gnome.desktop.wm.preferences", "button-layout", gv_str(BUTTON_LAYOUT))
    r.gset_optional("org.x.apps.portal", "color-scheme", gv_str("prefer-dark" if dark else "prefer-light"))
    # Cinnamon-Theme neu laden (nötig, wenn sich nur die Dateien geändert haben)
    r.run(["dbus-send", "--session", "--dest=org.Cinnamon", "--type=method_call",
           "/org/Cinnamon", "org.Cinnamon.ReloadTheme"], check=False)


def remove_own(r: Runner):
    for name in OWN_THEMES:
        r.remove(paths.themes_dir() / name)
