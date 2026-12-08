"""Benutzereinstellungen von Slaxx Look (~/.config/slaxx-look/config.json).

apply merkt sich die zuletzt verwendeten Optionen, damit ein späteres apply
(oder die GUI) denselben Stand wieder herstellt."""
import json
import re

from . import paths

MODES = ("dunkel", "hell", "auto")

DEFAULTS = {
    "mode": "dunkel",
    "accent": "#2F7DE1",
    "dock_height": 72,
    "dock_gap": 8,
    "dock_icons": 40,
    "wallpaper": "galaxie-dunkel-1920x1080.jpg",
    "auto_light": "07:00",
    "auto_dark": "19:00",
    "font_size": 10,
    "desktop_icon": True,
    "icons": True,
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    f = paths.config_file()
    if f.exists():
        try:
            cfg.update({k: v for k, v in json.loads(f.read_text()).items() if k in DEFAULTS})
        except ValueError:
            pass
    return cfg


def save(cfg: dict, dry=False):
    if dry:
        return
    f = paths.config_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({k: cfg[k] for k in DEFAULTS}, indent=2), encoding="utf-8")


def validate(cfg: dict):
    errors = []
    if cfg["mode"] not in MODES:
        errors.append("Modus muss 'dunkel', 'hell' oder 'auto' sein.")
    for key, label in (("auto_light", "hell ab"), ("auto_dark", "dunkel ab")):
        if not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", str(cfg[key])):
            errors.append(f"Uhrzeit '{label}' muss die Form HH:MM haben.")
    if not 7 <= int(cfg["font_size"]) <= 16:
        errors.append("Schriftgröße muss zwischen 7 und 16 liegen.")
    if cfg["auto_light"] == cfg["auto_dark"]:
        errors.append("'hell ab' und 'dunkel ab' dürfen nicht gleich sein.")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(cfg["accent"])):
        errors.append("Akzentfarbe muss die Form #RRGGBB haben.")
    if not 48 <= int(cfg["dock_height"]) <= 160:
        errors.append("Dock-Höhe muss zwischen 48 und 160 liegen.")
    if not 0 <= int(cfg["dock_gap"]) <= 40:
        errors.append("Dock-Abstand muss zwischen 0 und 40 liegen.")
    if not 16 <= int(cfg["dock_icons"]) <= 128:
        errors.append("Dock-Icons müssen zwischen 16 und 128 px groß sein.")
    if int(cfg["dock_icons"]) > int(cfg["dock_height"]) - int(cfg["dock_gap"]) - 8:
        errors.append("Dock-Icons sind zu groß für Dock-Höhe minus Abstand.")
    return errors
