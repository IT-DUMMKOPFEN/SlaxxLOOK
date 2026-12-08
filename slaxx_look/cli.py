"""Kommandozeile: slaxx-look apply | restore | status | snapshots | wallpapers"""
import argparse
import sys
import time

from . import (VERSION, autoswitch, backup, config, desktop, detect, fonts, icons, modes, panels, paths,
               spices, theme, wallpaper)
from .runner import Runner, gv_str


def _header(info):
    print(f"Slaxx Look {VERSION}")
    print(f"  {info.distro} · Cinnamon {info.cinnamon_str} · Sitzung: {info.session}")


def cmd_status(args, r):
    info = detect.detect()
    _header(info)
    cfg = config.load()
    print(f"  Theme:      {r.gget('org.cinnamon.theme', 'name')}")
    print(f"  Panels:     {r.read(['gsettings', 'get', 'org.cinnamon', 'panels-enabled'])}")
    mode_txt = cfg["mode"]
    if cfg["mode"] == "auto":
        mode_txt = (f"auto (hell ab {cfg['auto_light']}, dunkel ab {cfg['auto_dark']}, "
                    f"jetzt {modes.effective_mode(cfg)})")
    print(f"  Modus:      {mode_txt}")
    if autoswitch.is_enabled():
        print(f"  Zeitplan:   aktiv {autoswitch.next_run()}".rstrip())
    print(f"  Schrift:    Inter {cfg['font_size']} · Schreibtisch-Symbol: {'ja' if cfg['desktop_icon'] else 'nein'}"
          f" · App-Kacheln: {'ja' if cfg['icons'] else 'nein'}")
    print(f"  Einstellung: Akzent {cfg['accent']}, Dock {cfg['dock_height']} px / Abstand "
          f"{cfg['dock_gap']} px / Icons {cfg['dock_icons']} px, Hintergrund {cfg['wallpaper']}")
    if backup.has_original():
        print(f"  Sicherung:  Original vom {backup.read_state().get('created', '?')}, "
              f"{len(backup.list_snapshots())} Schnappschuss/-schüsse")
    else:
        print("  Sicherung:  keine (Slaxx Look ist nicht aktiv)")
    for p in info.problems():
        print(f"  ✗ {p}")
    for n in info.notes():
        print(f"  ! {n}")
    return 0


def cmd_apply(args, r):
    info = detect.detect()
    _header(info)
    problems = info.problems()
    if problems and not args.force:
        for p in problems:
            print(f"  ✗ {p}")
        print("Abbruch. Mit --force trotzdem ausführen.")
        return 2
    for n in info.notes():
        print(f"  ! {n}")

    cfg = config.load()
    for key in ("mode", "accent", "dock_height", "dock_gap", "dock_icons", "wallpaper", "auto_light", "auto_dark",
                "font_size"):
        val = getattr(args, key)
        if val is not None:
            cfg[key] = val
    if args.desktop_icon is not None:
        cfg["desktop_icon"] = args.desktop_icon == "ja"
    if args.icons is not None:
        cfg["icons"] = args.icons == "ja"
    errors = config.validate(cfg)
    if errors:
        for e in errors:
            print(f"  ✗ {e}")
        return 2

    current_theme = r.gget("org.cinnamon.theme", "name")
    backup.before_apply(r, current_theme)

    r.write_bytes(paths.logo_file(), (paths.data_dir() / "assets/slaxx-logo.svg").read_bytes())
    spices.install_own(r)
    wallpaper.install(r)
    theme.install(r, cfg)
    fonts.install(r)
    panels.apply(r, cfg)
    if not r.dry:
        time.sleep(1.0)      # Cinnamon die neuen Applets laden lassen
    for uuid in spices.OWN_APPLETS:
        spices.reload(r, uuid)
    autoswitch.install_app(r)            # Kopie für Zeitplan und Menüeintrag „Slaxx Look“
    mode = modes.effective_mode(cfg)
    theme.activate(r, mode)
    fonts.activate(r, int(cfg["font_size"]))
    if cfg["desktop_icon"]:
        desktop.install(r)
    else:
        desktop.remove(r)
    if cfg["icons"]:
        icons.build(r)
        icons.activate(r)
        icons.enable_watch(r, autoswitch.exe_path())
    else:
        icons.remove(r)
        r.gset("org.cinnamon.desktop.interface", "icon-theme", gv_str(icons.base_theme()))
    wallpaper.set_wallpaper(r, modes.partner_wallpaper(cfg["wallpaper"], mode))
    if cfg["mode"] == "auto":
        autoswitch.enable(r, cfg)
    elif autoswitch.is_enabled():
        autoswitch.disable(r)
        r.say("Automatik hell/dunkel ausgeschaltet.")
    config.save(cfg, dry=r.dry)

    print("Fertig. Zurück zum Original: slaxx-look restore")
    return 0


def cmd_restore(args, r):
    if not backup.has_original():
        print("Keine Sicherung gefunden – es gibt nichts wiederherzustellen.")
        return 1
    if args.letzter or args.schnappschuss:
        snaps = backup.list_snapshots()
        if not snaps:
            print("Keine Schnappschüsse vorhanden.")
            return 1
        if args.schnappschuss:
            match = [s for s in snaps if s.name == args.schnappschuss]
            if not match:
                print(f"Schnappschuss {args.schnappschuss} nicht gefunden (siehe: slaxx-look snapshots).")
                return 1
            src = match[0]
        else:
            src = snaps[-1]
        print(f"Stelle Schnappschuss {src.name} wieder her …")
        backup.restore(r, src, remove_ours=False)
        print("Fertig.")
        return 0

    print("Stelle Originalzustand wieder her …")
    autoswitch.disable(r, remove_app=True)
    backup.restore(r, paths.backup_original(), remove_ours=True)
    theme.remove_own(r)
    spices.remove_own(r)
    fonts.remove(r)
    desktop.remove(r)
    icons.remove(r)
    backup.forget_all(r)
    print(f"Fertig. Die Hintergrundbilder bleiben in {paths.wallpapers_dir()} liegen.")
    return 0


def cmd_switch(args, r):
    """Schneller Wechsel ohne Sicherung – auch für den Zeitplan (--auto)."""
    if not backup.has_original():
        print("Slaxx Look ist nicht aktiv (erst 'slaxx-look apply').")
        return 1
    cfg = config.load()
    if args.auto:
        if cfg["mode"] != "auto":
            return 0                      # Automatik ist aus – Zeitplan-Aufruf ignorieren
        modes.switch(r, cfg)
        return 0
    if not args.modus:
        print("Bitte 'dunkel' oder 'hell' angeben (oder --auto).")
        return 2
    modes.switch(r, cfg, args.modus)
    if cfg["mode"] == "auto":
        print("Hinweis: Die Automatik ist aktiv und schaltet zur nächsten Uhrzeit wieder um.")
    return 0


def cmd_icons(args, r):
    """App-Kacheln aktualisieren (auch vom Pfad-Wächter bei neuen Apps aufgerufen)."""
    if args.liste:
        own = icons.own_icons()
        print(f"Eigene Icons: {icons.own_icons_dir()}/<Icon-Name>.png oder .svg\n")
        for name, app in sorted(icons.list_apps().items(), key=lambda x: x[1].lower()):
            print(f"  {'*' if name in own else ' '} {name:<40} {app}")
        return 0
    cfg = config.load()
    if not backup.has_original() or not cfg["icons"]:
        return 0
    icons.build(r, force=args.neu)
    return 0


def cmd_gui(args, r):
    try:
        from . import gui
    except (ImportError, ValueError) as e:
        print(f"Die Oberfläche braucht python3-gi und GTK 3 ({e}).")
        return 1
    return gui.main()


def cmd_snapshots(args, r):
    snaps = backup.list_snapshots()
    if not snaps:
        print("Keine Schnappschüsse vorhanden.")
    for s in snaps:
        print(f"  {s.name}  (Version {backup.read_state(s).get('version', '?')})")
    return 0


def cmd_wallpapers(args, r):
    current = config.load()["wallpaper"]
    for name in wallpaper.available():
        print(("* " if name == current else "  ") + name)
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="slaxx-look",
                                description="Lässt Linux Mint (Cinnamon) wie Slaxx OS aussehen.")
    p.add_argument("--version", action="version", version=f"Slaxx Look {VERSION}")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="BEFEHL")

    sub.add_parser("status", help="System und Zustand anzeigen")

    a = sub.add_parser("apply", help="Slaxx-Look anwenden")
    a.add_argument("--modus", dest="mode", choices=["dunkel", "hell", "auto"],
                   help="dunkel, hell oder auto (nach Uhrzeit). Standard dunkel")
    a.add_argument("--hell-ab", dest="auto_light", metavar="HH:MM", help="Modus auto: hell ab (Standard 07:00)")
    a.add_argument("--dunkel-ab", dest="auto_dark", metavar="HH:MM", help="Modus auto: dunkel ab (Standard 19:00)")
    a.add_argument("--accent", help="Akzentfarbe #RRGGBB (Standard #2F7DE1)")
    a.add_argument("--dock-height", type=int, help="Dock-Höhe in px (Standard 72)")
    a.add_argument("--dock-gap", type=int, help="Abstand Dock -> Rand in px (Standard 8)")
    a.add_argument("--dock-icons", type=int, help="Icon-Größe im Dock in px (Standard 40)")
    a.add_argument("--wallpaper", help="Hintergrund (Liste: slaxx-look wallpapers)")
    a.add_argument("--schrift", dest="font_size", type=int, metavar="PT",
                   help="Schriftgröße der Oberfläche (Standard 10, Schrift Inter)")
    a.add_argument("--schreibtisch-symbol", dest="desktop_icon", choices=["ja", "nein"],
                   help="Laufwerks-Symbol „Slaxx OS“ auf dem Schreibtisch (Standard ja)")
    a.add_argument("--app-kacheln", dest="icons", choices=["ja", "nein"],
                   help="einheitliche App-Kacheln (Icon-Theme Slaxx, Standard ja)")
    a.add_argument("--force", action="store_true", help="trotz Warnungen ausführen")
    a.add_argument("--dry-run", action="store_true", help="nichts ändern, nur anzeigen")

    rs = sub.add_parser("restore", help="Originalzustand (oder Schnappschuss) wiederherstellen")
    g = rs.add_mutually_exclusive_group()
    g.add_argument("--letzter", action="store_true", help="Zustand vor dem letzten apply")
    g.add_argument("--schnappschuss", metavar="NAME", help="bestimmten Schnappschuss")
    rs.add_argument("--dry-run", action="store_true")

    sw = sub.add_parser("switch", help="sofort zwischen hell und dunkel wechseln (ohne Sicherung)")
    sw.add_argument("modus", nargs="?", choices=["dunkel", "hell"])
    sw.add_argument("--auto", action="store_true", help="gemäß Zeitplan (für Timer/Autostart)")
    sw.add_argument("--dry-run", action="store_true")

    ic = sub.add_parser("icons", help="App-Kacheln für neue Apps erzeugen")
    ic.add_argument("--neu", action="store_true", help="alle Kacheln neu erzeugen")
    ic.add_argument("--liste", action="store_true", help="Apps mit Icon-Namen auflisten (* = eigenes Icon)")
    ic.add_argument("--dry-run", action="store_true")
    sub.add_parser("gui", help="grafische Oberfläche öffnen")
    sub.add_parser("snapshots", help="Schnappschüsse auflisten")
    sub.add_parser("wallpapers", help="verfügbare Hintergründe auflisten")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    r = Runner(dry_run=getattr(args, "dry_run", False))
    handler = {"status": cmd_status, "apply": cmd_apply, "restore": cmd_restore, "switch": cmd_switch, "gui": cmd_gui, "icons": cmd_icons,
               "snapshots": cmd_snapshots, "wallpapers": cmd_wallpapers}[args.cmd]
    try:
        return handler(args, r)
    except RuntimeError as e:
        print(f"Fehler: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
