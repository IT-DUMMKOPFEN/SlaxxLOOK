"""Icon-Theme „Slaxx“: einheitliche App-Symbole, blaue Ordner, C64-Dateitypen.

App-Symbole: Für jede installierte App (.desktop-Datei) wird ihr Original-Icon aus dem
Basis-Theme gesucht, verkleinert und auf eine einheitliche Navy-Kachel (Squircle mit
Verlauf) gesetzt. Neue Apps bekommen ihre Kachel automatisch: ein systemd-Pfad-Wächter
startet `slaxx-look icons` neu, sobald sich die Anwendungsordner ändern.

Ordner und alle übrigen Symbole kommen aus dem Basis-Theme (Mint-Y-Blue = blaue Ordner).
"""
import configparser
import hashlib
import json
import math
from pathlib import Path

from . import paths
from .runner import Runner, gv_str

THEME = "Slaxx"
BASE_THEMES = ["Mint-Y-Blue", "Mint-Y", "Papirus", "Adwaita"]   # erstes vorhandenes wird Basis
SIZES = [256, 128, 64, 48, 32, 24, 16]
TILE_TOP, TILE_BOTTOM = (0x2C, 0x3E, 0x66), (0x12, 0x1A, 0x2E)
GLYPH_SCALE = 0.62           # Anteil des Original-Icons an der Kachel
TILE_MARGIN = 0.055          # Rand um die Kachel (wie bei macOS-Icons)

UNIT = "slaxx-look-icons"

C64_TYPES = [  # (MIME-Typ, Endungen, Beschriftung, Farbe, Beschreibung)
    ("application/x-c64-prg", ["*.prg"], "PRG", "#2F7DE1", "C64-Programm"),
    ("application/x-c64-d64", ["*.d64", "*.d71", "*.d81", "*.g64"], "D64", "#8E5BE0", "C64-Disk-Image"),
    ("application/x-c64-crt", ["*.crt"], "CRT", "#E0702F", "C64-Modul"),
    ("application/x-c64-t64", ["*.t64", "*.tap"], "TAP", "#2FB07A", "C64-Band"),
    ("audio/prs.sid", ["*.sid"], "SID", "#D6417A", "SID-Musik"),
]


# ------------------------------------------------------------------ Pfade
def theme_dir() -> Path:
    return paths.home() / ".local/share/icons" / THEME


def mime_dir() -> Path:
    return paths.home() / ".local/share/mime"


def own_icons_dir() -> Path:
    """Eigene Icons: <Icon-Name>.png oder .svg hier ablegen – werden unverändert übernommen."""
    return paths.state_dir() / "eigene-icons"


def own_icons():
    d = own_icons_dir()
    out = {}
    if d.is_dir():
        for f in sorted(d.iterdir()):
            if f.suffix.lower() in (".png", ".svg") and f.is_file():
                out[f.stem] = f
    return out


def state_file() -> Path:
    return paths.state_dir() / "icons-state.json"


def app_dirs():
    return [Path("/usr/share/applications"), Path("/usr/local/share/applications"),
            Path("/var/lib/flatpak/exports/share/applications"),
            paths.home() / ".local/share/flatpak/exports/share/applications",
            paths.home() / ".local/share/applications"]


# ------------------------------------------------------------------ Basis-Theme
def _icon_search_dirs():
    return [paths.home() / ".local/share/icons", paths.home() / ".icons",
            Path("/usr/local/share/icons"), Path("/usr/share/icons")]


def base_theme() -> str:
    for name in BASE_THEMES:
        if any((d / name / "index.theme").exists() for d in _icon_search_dirs()):
            return name
    return "hicolor"


# ------------------------------------------------------------------ Apps sammeln
def collect_app_icons():
    """Icon-Namen aller sichtbaren Apps."""
    return sorted(list_apps())


def list_apps():
    """{icon_name: App-Name} aller sichtbaren Apps. Absolute Icon-Pfade werden übersprungen
    (die lassen sich über ein Theme nicht ersetzen)."""
    icons = {}
    for d in app_dirs():
        if not d.is_dir():
            continue
        for f in d.glob("*.desktop"):
            cp = configparser.RawConfigParser(strict=False, interpolation=None)
            try:
                cp.read(f, encoding="utf-8")
                e = cp["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError, OSError):
                continue
            if e.get("Type", "Application") != "Application" or e.get("NoDisplay", "").lower() == "true":
                continue
            icon = e.get("Icon", "").strip()
            if not icon or "/" in icon:
                continue
            if icon.endswith((".png", ".svg", ".xpm")):
                icon = icon.rsplit(".", 1)[0]
            icons.setdefault(icon, e.get("Name", icon))
    return icons


def _fingerprint(names, base, own):
    h = hashlib.sha256()
    h.update(base.encode())
    for n in names:
        h.update(n.encode() + b"\0")
    for n, f in own.items():
        h.update(f"{n}:{f.stat().st_mtime_ns}:{f.stat().st_size}".encode())
    return h.hexdigest()


# ------------------------------------------------------------------ Zeichnen
def _squircle(ctx, x, y, size, n=5.0, steps=180):
    """Superellipse |x|^n + |y|^n = 1 – die „weichen“ Ecken wie bei macOS."""
    r = size / 2
    cx, cy = x + r, y + r
    for i in range(steps + 1):
        t = 2 * math.pi * i / steps
        ct, st = math.cos(t), math.sin(t)
        px = cx + r * math.copysign(abs(ct) ** (2 / n), ct)
        py = cy + r * math.copysign(abs(st) ** (2 / n), st)
        (ctx.move_to if i == 0 else ctx.line_to)(px, py)
    ctx.close_path()


def render_tile(glyph_pixbuf, size):
    """Gibt eine cairo-ImageSurface (size×size) mit Kachel + Symbol zurück."""
    import cairo
    import gi
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surf)
    m = size * TILE_MARGIN
    tile = size - 2 * m

    # Schatten unter der Kachel (weich, ohne Blur: mehrere transparente Lagen)
    if size >= 32:
        for k in range(4, 0, -1):
            ctx.save()
            _squircle(ctx, m - k * size / 512, m + k * size / 256, tile + 2 * k * size / 512)
            ctx.set_source_rgba(0, 0, 0, 0.05)
            ctx.fill()
            ctx.restore()

    _squircle(ctx, m, m, tile)
    grad = cairo.LinearGradient(0, m, 0, m + tile)
    grad.add_color_stop_rgb(0, *(c / 255 for c in TILE_TOP))
    grad.add_color_stop_rgb(1, *(c / 255 for c in TILE_BOTTOM))
    ctx.set_source(grad)
    ctx.fill_preserve()
    ctx.set_line_width(max(1.0, size / 128))
    edge = cairo.LinearGradient(0, m, 0, m + tile)
    edge.add_color_stop_rgba(0, 1, 1, 1, 0.22)
    edge.add_color_stop_rgba(1, 1, 1, 1, 0.04)
    ctx.set_source(edge)
    ctx.stroke()

    if glyph_pixbuf is not None:
        g = glyph_pixbuf
        target = tile * GLYPH_SCALE
        scale = target / max(g.get_width(), g.get_height())
        w, h = g.get_width() * scale, g.get_height() * scale
        ox, oy = (size - w) / 2, (size - h) / 2
        ctx.save()
        ctx.translate(ox, oy)
        ctx.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(ctx, g, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.paint()
        ctx.restore()
    return surf


def _load_glyph(icon_theme, name, px=256):
    from gi.repository import GLib
    try:
        info = icon_theme.lookup_icon(name, px, 0)
        if info is None:
            return None
        return info.load_icon()
    except GLib.Error:
        return None


# ------------------------------------------------------------------ Dateitypen
def _mime_svg(label, color):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <defs><linearGradient id="p" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#E3E8F1"/></linearGradient></defs>
  <path d="M14 4h26l12 12v42a2 2 0 0 1-2 2H14a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z" fill="url(#p)" stroke="#9AA6BB" stroke-width="1"/>
  <path d="M40 4v10a2 2 0 0 0 2 2h10" fill="#C9D2E1" stroke="#9AA6BB" stroke-width="1"/>
  <rect x="14" y="36" width="36" height="14" rx="3" fill="{color}"/>
  <text x="32" y="46.5" font-family="Inter, DejaVu Sans, sans-serif" font-size="10" font-weight="700"
        text-anchor="middle" fill="#FFFFFF">{label}</text>
</svg>
"""


def _mime_xml():
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">']
    for mime, globs, _label, _c, desc in C64_TYPES:
        if mime == "audio/prs.sid":
            continue                         # kennt shared-mime-info bereits
        parts.append(f'  <mime-type type="{mime}">')
        parts.append(f"    <comment>{desc}</comment>")
        parts += [f'    <glob pattern="{g}"/>' for g in globs]
        parts.append("  </mime-type>")
    parts.append("</mime-info>\n")
    return "\n".join(parts)


# ------------------------------------------------------------------ Theme schreiben
def _index_theme(base, app_sizes):
    dirs = [f"{s}x{s}/apps" for s in app_sizes] + ["scalable/mimetypes"]
    lines = ["[Icon Theme]", f"Name={THEME}", "Comment=Slaxx OS – einheitliche App-Kacheln",
             f"Inherits={base},hicolor", "Directories=" + ",".join(dirs), ""]
    for s in app_sizes:
        lines += [f"[{s}x{s}/apps]", f"Size={s}", "Context=Applications", "Type=Fixed", ""]
    lines += ["[scalable/mimetypes]", "Size=64", "MinSize=16", "MaxSize=512",
              "Context=MimeTypes", "Type=Scalable", ""]
    return "\n".join(lines)


def build(r: Runner, force=False) -> bool:
    """Erzeugt/aktualisiert das Icon-Theme. Gibt True zurück, wenn neu gebaut wurde."""
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        r.say("Hinweis: python3-gi/GTK fehlt – App-Kacheln werden übersprungen.")
        return False

    base = base_theme()
    names = collect_app_icons()
    own = own_icons()
    fp = _fingerprint(names, base, own)
    old = {}
    if state_file().exists():
        try:
            old = json.loads(state_file().read_text())
        except ValueError:
            old = {}
    if not force and old.get("fingerprint") == fp and theme_dir().exists():
        r.say("App-Kacheln sind aktuell.")
        return False
    if r.dry:
        r.say(f"[dry-run] würde {len(names)} App-Kacheln erzeugen (Basis {base})")
        return False

    it = Gtk.IconTheme()
    it.set_custom_theme(base)
    tmp = theme_dir().with_name(THEME + ".neu")
    r.remove(tmp)
    from gi.repository import GdkPixbuf, GLib
    made, missing, used_own = 0, [], 0
    for name, f in own.items():                 # eigene Icons: unverändert, ohne Kachel
        for s in SIZES:
            d = tmp / f"{s}x{s}" / "apps"
            d.mkdir(parents=True, exist_ok=True)
            try:
                GdkPixbuf.Pixbuf.new_from_file_at_scale(str(f), s, s, True).savev(str(d / f"{name}.png"), "png", [], [])
            except GLib.Error as e:
                r.say(f"Eigenes Icon {f.name} nicht lesbar: {e.message}")
                break
        else:
            used_own += 1
    for name in names:
        if name in own:
            continue
        glyph = _load_glyph(it, name)
        if glyph is None:
            missing.append(name)
            continue
        for s in SIZES:
            d = tmp / f"{s}x{s}" / "apps"
            d.mkdir(parents=True, exist_ok=True)
            render_tile(glyph, s).write_to_png(str(d / f"{name}.png"))
        made += 1
    md = tmp / "scalable" / "mimetypes"
    md.mkdir(parents=True, exist_ok=True)
    for mime, _g, label, color, _d in C64_TYPES:
        (md / f"{mime.replace('/', '-')}.svg").write_text(_mime_svg(label, color))
    (tmp / "index.theme").write_text(_index_theme(base, SIZES))
    r.remove(theme_dir())
    tmp.rename(theme_dir())
    r.run(["gtk-update-icon-cache", "-f", "-t", "-q", str(theme_dir())], check=False)

    r.write_text(mime_dir() / "packages" / "slaxx-c64.xml", _mime_xml())
    r.run(["update-mime-database", str(mime_dir())], check=False)

    state_file().parent.mkdir(parents=True, exist_ok=True)
    state_file().write_text(json.dumps({"fingerprint": fp, "base": base, "made": made,
                                        "missing": missing}, indent=2))
    r.say(f"App-Kacheln: {made} erzeugt (Basis-Theme {base})"
          + (f", {used_own} eigene Icons" if used_own else "")
          + (f", {len(missing)} ohne Icon übersprungen" if missing else ""))
    return True


def activate(r: Runner):
    r.gset("org.cinnamon.desktop.interface", "icon-theme", gv_str(THEME))
    r.gset_optional("org.gnome.desktop.interface", "icon-theme", gv_str(THEME))


# ------------------------------------------------------------------ Wächter für neue Apps
def _systemd_dir():
    return paths.home() / ".config/systemd/user"


def enable_watch(r: Runner, exe: Path):
    dirs = [d for d in app_dirs() if d.is_dir()] or [Path("/usr/share/applications")]
    r.write_text(_systemd_dir() / f"{UNIT}.service",
                 "[Unit]\nDescription=Slaxx Look: App-Kacheln aktualisieren\n\n"
                 f"[Service]\nType=oneshot\nExecStartPre=/bin/sleep 5\nExecStart={exe} icons\n")
    r.write_text(_systemd_dir() / f"{UNIT}.path",
                 "[Unit]\nDescription=Slaxx Look: neue Apps erkennen\n\n[Path]\n"
                 + "".join(f"PathChanged={d}\n" for d in dirs)
                 + "\n[Install]\nWantedBy=default.target\n")
    r.run(["systemctl", "--user", "daemon-reload"], check=False)
    r.run(["systemctl", "--user", "enable", "--now", f"{UNIT}.path"], check=False)


def disable_watch(r: Runner):
    r.run(["systemctl", "--user", "disable", "--now", f"{UNIT}.path"], check=False)
    for ext in ("path", "service"):
        r.remove(_systemd_dir() / f"{UNIT}.{ext}")
    r.run(["systemctl", "--user", "daemon-reload"], check=False)


def remove(r: Runner):
    disable_watch(r)
    r.remove(theme_dir())
    r.remove(state_file())
    xml = mime_dir() / "packages" / "slaxx-c64.xml"
    if xml.exists():
        r.remove(xml)
        r.run(["update-mime-database", str(mime_dir())], check=False)
