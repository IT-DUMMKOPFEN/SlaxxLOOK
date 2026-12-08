"""Hell/Dunkel: wirksamen Modus bestimmen, passenden Hintergrund finden, umschalten."""
import datetime as dt
import re

from . import theme, wallpaper
from .runner import Runner

WALL_RE = re.compile(r"^(?P<motiv>.+)-(?P<ton>dunkel|hell)-(?P<w>\d+)x(?P<h>\d+)\.jpg$")


def parse_time(text: str) -> dt.time:
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(text).strip())
    if not m:
        raise ValueError(f"Ungültige Uhrzeit: {text!r} (erwartet HH:MM)")
    return dt.time(int(m.group(1)), int(m.group(2)))


def effective_mode(cfg: dict, now: dt.datetime = None) -> str:
    """'dunkel' oder 'hell' – bei 'auto' abhängig von der Uhrzeit."""
    if cfg["mode"] != "auto":
        return cfg["mode"]
    now = (now or dt.datetime.now()).time()
    light, dark = parse_time(cfg["auto_light"]), parse_time(cfg["auto_dark"])
    if light < dark:
        return "hell" if light <= now < dark else "dunkel"
    return "dunkel" if dark <= now < light else "hell"      # z. B. hell 20:00 bis 06:00


def partner_wallpaper(name: str, mode: str, available=None) -> str:
    """Passendes Gegenstück (galaxie-dunkel-… -> galaxie-hell-…). Ohne Gegenstück: unverändert."""
    available = wallpaper.available() if available is None else available
    m = WALL_RE.match(name)
    if not m:
        return name
    want = "dunkel" if mode == "dunkel" else "hell"
    if m.group("ton") == want:
        return name
    same_res = f"{m.group('motiv')}-{want}-{m.group('w')}x{m.group('h')}.jpg"
    if same_res in available:
        return same_res
    # andere Auflösung desselben Motivs – die nächstgrößere bevorzugen, sonst die größte
    cands = []
    for a in available:
        am = WALL_RE.match(a)
        if am and am.group("motiv") == m.group("motiv") and am.group("ton") == want:
            cands.append((int(am.group("w")), a))
    if not cands:
        return name
    cands.sort()
    width = int(m.group("w"))
    bigger = [c for c in cands if c[0] >= width]
    return (bigger[0] if bigger else cands[-1])[1]


def switch(r: Runner, cfg: dict, mode: str = None):
    """Schaltet Theme und (passenden) Hintergrund um – ohne Sicherung, für den Zeitplan."""
    mode = mode or effective_mode(cfg)
    current = r.gget("org.cinnamon.theme", "name")
    target = theme.THEMES[mode]
    wall = partner_wallpaper(cfg["wallpaper"], mode)
    if current == target and not r.dry:
        r.say(f"Bereits {mode} – nichts zu tun.")
        return mode
    r.say(f"Schalte auf {mode} ({target}, Hintergrund {wall})")
    theme.activate(r, mode, reload_same=False)
    wallpaper.set_wallpaper(r, wall)
    return mode
