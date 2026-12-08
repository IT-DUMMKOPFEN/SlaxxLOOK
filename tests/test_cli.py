"""Tests ohne echten Cinnamon-Desktop: gsettings/dconf/cinnamon/dbus-send werden
durch kleine Shell-Skripte ersetzt, HOME zeigt auf ein Temp-Verzeichnis.

    python3 -m unittest discover -s tests -v
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FAKE = {
    "gsettings": r'''#!/bin/sh
echo "gsettings $*" >> "$FAKE_LOG"
if [ "$1" = get ] && [ "$3" = name ]; then cat "$FAKE_STATE/theme" 2>/dev/null || echo "'Mint-Y-Dark-Aqua'"; fi
if [ "$1" = set ] && [ "$2" = org.cinnamon.theme ]; then echo "$4" > "$FAKE_STATE/theme"; fi
exit 0''',
    "dconf": r'''#!/bin/sh
echo "dconf $*" >> "$FAKE_LOG"
key() { echo "$1" | tr '/' '_'; }
case "$1" in
  dump) f="$FAKE_STATE/dconf$(key $2)"; if [ "$2" = /org/cinnamon/ ]; then cat "$f" 2>/dev/null || printf "[/]\nenabled-applets=['original']\n"; else cat "$f" 2>/dev/null; fi;;
  load) cat > "$FAKE_STATE/dconf$(key $2)";;
  reset) rm -f "$FAKE_STATE/dconf$(key $3)";;
esac
exit 0''',
    "cinnamon": "#!/bin/sh\necho 'Cinnamon 6.6.9'",
    "systemctl": '#!/bin/sh\necho "systemctl $*" >> "$FAKE_LOG"',
    "fc-list": "#!/bin/sh\nexit 0",
    "fc-cache": '#!/bin/sh\necho "fc-cache $*" >> "$FAKE_LOG"',
    "gio": '#!/bin/sh\necho "gio $*" >> "$FAKE_LOG"',
    "xdg-user-dir": '#!/bin/sh\necho "$HOME/Schreibtisch"',
    "xrandr": "#!/bin/sh\necho 'eDP-1 connected primary 2560x1600+0+0'",
    "pgrep": "#!/bin/sh\nexit 1",
    "dbus-send": '#!/bin/sh\necho "dbus-send $*" >> "$FAKE_LOG"',
}


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"
        self.bin = self.tmp / "bin"
        self.state = self.tmp / "state"
        self.sysapplets = self.tmp / "sysapplets"
        for d in (self.home, self.bin, self.state):
            d.mkdir()
        for uuid in ("menu@cinnamon.org", "calendar@cinnamon.org", "grouped-window-list@cinnamon.org",
                     "separator@cinnamon.org", "trash@cinnamon.org", "systray@cinnamon.org"):
            (self.sysapplets / uuid).mkdir(parents=True)
        for name, body in FAKE.items():
            f = self.bin / name
            f.write_text(body + "\n")
            f.chmod(0o755)
        self.log = self.tmp / "log"
        self.env_backup = dict(os.environ)
        os.environ.update({
            "HOME": str(self.home), "PATH": f"{self.bin}:{os.environ['PATH']}",
            "XDG_CURRENT_DESKTOP": "X-Cinnamon", "XDG_SESSION_TYPE": "x11",
            "FAKE_LOG": str(self.log), "FAKE_STATE": str(self.state),
            "SLAXX_SYSTEM_APPLETS": str(self.sysapplets),
        })
        import importlib
        import slaxx_look.paths
        importlib.reload(slaxx_look.paths)
        for mod in ("spices", "panels", "theme", "wallpaper", "backup", "config", "modes", "autoswitch", "cli"):
            importlib.reload(importlib.import_module(f"slaxx_look.{mod}"))
        from slaxx_look import cli
        self.cli = cli

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_backup)
        shutil.rmtree(self.tmp)

    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = self.cli.main(list(args))
        return code, out.getvalue()

    def logtext(self):
        return self.log.read_text() if self.log.exists() else ""

    # ------------------------------------------------------------------ Tests
    def test_status_without_backup(self):
        code, out = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("Cinnamon 6.6.9", out)
        self.assertIn("keine", out)

    def test_dry_run_changes_nothing(self):
        code, out = self.run_cli("apply", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertNotIn("gsettings set", self.logtext())
        self.assertFalse((self.home / ".themes").exists())
        self.assertFalse((self.home / ".local/share/slaxx-look").exists())

    def test_apply_and_restore_roundtrip(self):
        code, out = self.run_cli("apply")
        self.assertEqual(code, 0, out)
        log = self.logtext()
        self.assertIn("panels-enabled ['1:0:top', '2:0:bottom']", log)
        self.assertIn("slaxx-dock@slaxx", log)
        self.assertIn("ReloadExtension", log)
        css = (self.home / ".themes/Slaxx-Dark/cinnamon/cinnamon.css").read_text()
        self.assertNotIn("@ACCENT@", css)
        self.assertNotIn("@DOCK_PAD_BOTTOM@", css)
        self.assertIn("#2F7DE1", css)
        self.assertFalse((self.home / ".themes/Slaxx-Dark/cinnamon/cinnamon.css.in").exists())
        self.assertTrue((self.home / ".themes/Slaxx-Light/gtk-3.0/gtk.css").exists())
        self.assertIn("org.cinnamon.desktop.interface gtk-theme 'Slaxx-Dark'", log)
        self.assertIn("button-layout 'close,minimize,maximize:'", log)
        self.assertIn("ReloadTheme", log)
        self.assertTrue((self.home / ".local/share/cinnamon/applets/slaxx-dock@slaxx/applet.js").exists())
        seeds = list((self.home / ".config/cinnamon/spices/calendar@cinnamon.org").glob("51*.json"))
        self.assertEqual(len(seeds), 1)
        seed = json.loads(seeds[0].read_text())
        self.assertTrue(seed["use-custom-format"]["value"])
        menu = (self.home / ".local/share/applications/slaxx-look.desktop").read_text()
        self.assertIn(" gui", menu)
        self.assertTrue((self.home / ".local/share/slaxx-look/app/data/themes/Slaxx-Dark").is_dir())
        cfg = json.loads((self.home / ".config/slaxx-look/config.json").read_text())
        self.assertEqual(cfg["dock_gap"], 8)

        # zweites apply -> Schnappschuss, Original bleibt
        code, out = self.run_cli("apply", "--dock-gap", "0")
        self.assertEqual(code, 0, out)
        self.assertIn("Schnappschuss", out)
        self.assertIn("padding: 0px 0 0px 0", (self.home / ".themes/Slaxx-Dark/cinnamon/cinnamon.css").read_text())
        code, out = self.run_cli("snapshots")
        self.assertEqual(len([l for l in out.splitlines() if l.strip()]), 1)

        # Original wiederherstellen
        code, out = self.run_cli("restore")
        self.assertEqual(code, 0, out)
        self.assertIn("enabled-applets=['original']", (self.state / "dconf_org_cinnamon_").read_text())
        self.assertFalse((self.home / ".themes/Slaxx-Dark").exists())
        self.assertFalse((self.home / ".themes/Slaxx-Light").exists())
        self.assertFalse((self.home / ".local/share/cinnamon/applets/slaxx-dock@slaxx").exists())
        self.assertEqual(list((self.home / ".config/cinnamon/spices/calendar@cinnamon.org").glob("51*.json")), [])
        self.assertFalse((self.home / ".local/share/slaxx-look/backup-original").exists())
        self.assertFalse((self.home / ".local/share/applications/slaxx-look.desktop").exists())
        self.assertFalse((self.home / ".local/share/slaxx-look/app").exists())

    def test_existing_proto_backup_is_kept(self):
        """Sicherung aus dem Prototyp (0.1.x) muss weiter gelten."""
        b = self.home / ".local/share/slaxx-look/backup-original"
        b.mkdir(parents=True)
        (b / "org-cinnamon.dconf").write_text("[/]\nenabled-applets=['vom-prototyp']\n")
        (b / "state.json").write_text(json.dumps({"created": "x", "cinnamon_theme": "Mint-Y-Dark-Aqua"}))
        code, out = self.run_cli("apply")
        self.assertEqual(code, 0, out)
        self.assertIn("Schnappschuss", out)
        self.run_cli("restore")
        self.assertIn("vom-prototyp", (self.state / "dconf_org_cinnamon_").read_text())

    def test_accent_and_light_mode(self):
        code, out = self.run_cli("apply", "--modus", "hell", "--accent", "#E0457B")
        self.assertEqual(code, 0, out)
        gtk = (self.home / ".themes/Slaxx-Light/gtk-3.0/gtk.css").read_text()
        self.assertIn("#E0457B", gtk)
        self.assertNotIn("#2f7de1", gtk.lower())
        self.assertIn("gtk-theme 'Slaxx-Light'", self.logtext())
        self.assertIn("color-scheme 'default'", self.logtext())
        from slaxx_look import themebuild
        if themebuild.available():
            # abgeleitete Töne der alten Akzentfarbe (z. B. Hover #458be4) dürfen nicht übrig bleiben
            dark = (self.home / ".themes/Slaxx-Dark/gtk-3.0/gtk.css").read_text().lower()
            self.assertNotIn("#458be4", dark)
            self.assertIn("#e0457b", dark)

    def test_old_backup_gets_supplemented(self):
        b = self.home / ".local/share/slaxx-look/backup-original"
        b.mkdir(parents=True)
        (b / "org-cinnamon.dconf").write_text("[/]\nx=1\n")
        (b / "state.json").write_text("{}")
        self.run_cli("apply")
        self.assertTrue((b / "org-gnome-desktop-interface.dconf").exists())

    def test_effective_mode_and_partner(self):
        import datetime as dt
        from slaxx_look import modes
        cfg = {"mode": "auto", "auto_light": "07:00", "auto_dark": "19:00"}
        self.assertEqual(modes.effective_mode(cfg, dt.datetime(2026, 12, 8, 12, 0)), "hell")
        self.assertEqual(modes.effective_mode(cfg, dt.datetime(2026, 12, 8, 6, 59)), "dunkel")
        self.assertEqual(modes.effective_mode(cfg, dt.datetime(2026, 12, 8, 19, 0)), "dunkel")
        avail = ["galaxie-dunkel-1920x1080.jpg", "galaxie-hell-1920x1080.jpg",
                 "galaxie-dunkel-2560x1440.jpg", "galaxie-hell-3840x2160.jpg", "gipfel-dunkel-2560x1440.jpg"]
        p = modes.partner_wallpaper
        self.assertEqual(p("galaxie-dunkel-1920x1080.jpg", "hell", avail), "galaxie-hell-1920x1080.jpg")
        self.assertEqual(p("galaxie-dunkel-2560x1440.jpg", "hell", avail), "galaxie-hell-3840x2160.jpg")
        self.assertEqual(p("gipfel-dunkel-2560x1440.jpg", "hell", avail), "gipfel-dunkel-2560x1440.jpg")
        self.assertEqual(p("galaxie-hell-1920x1080.jpg", "dunkel", avail), "galaxie-dunkel-1920x1080.jpg")

    def test_auto_mode_timer_and_switch(self):
        code, out = self.run_cli("apply", "--modus", "auto", "--hell-ab", "06:30", "--dunkel-ab", "20:15")
        self.assertEqual(code, 0, out)
        timer = (self.home / ".config/systemd/user/slaxx-look-auto.timer").read_text()
        self.assertIn("OnCalendar=*-*-* 06:30:00", timer)
        self.assertIn("OnCalendar=*-*-* 20:15:00", timer)
        self.assertTrue((self.home / ".local/share/slaxx-look/app/slaxx_look/cli.py").exists())
        self.assertTrue((self.home / ".local/bin/slaxx-look").is_symlink())
        self.assertTrue((self.home / ".config/autostart/slaxx-look-auto.desktop").exists())
        self.assertIn("enable --now slaxx-look-auto.timer", self.logtext())
        # manueller Wechsel ohne Sicherung
        snaps_before = len(list((self.home / ".local/share/slaxx-look/snapshots").glob("*"))) \
            if (self.home / ".local/share/slaxx-look/snapshots").exists() else 0
        (self.state / "theme").write_text("'Slaxx-Dark'\n")
        code, out = self.run_cli("switch", "hell")
        self.assertEqual(code, 0, out)
        self.assertIn("gtk-theme 'Slaxx-Light'", self.logtext())
        snaps_after = len(list((self.home / ".local/share/slaxx-look/snapshots").glob("*"))) \
            if (self.home / ".local/share/slaxx-look/snapshots").exists() else 0
        self.assertEqual(snaps_before, snaps_after)
        # Zeitplan-Kopie hat keinen data-Ordner: Hintergrund muss trotzdem wechseln
        os.environ["SLAXX_LOOK_DATA"] = str(self.tmp / "gibt-es-nicht")
        (self.state / "theme").write_text("'Slaxx-Light'\n")
        code, out = self.run_cli("switch", "dunkel")
        self.assertIn("galaxie-dunkel-1920x1080.jpg'", self.logtext().splitlines()[-1] + self.logtext())
        self.assertNotIn("nicht gefunden", out)
        del os.environ["SLAXX_LOOK_DATA"]
        # zurück auf festen Modus schaltet die Automatik ab
        code, out = self.run_cli("apply", "--modus", "dunkel")
        self.assertFalse((self.home / ".config/systemd/user/slaxx-look-auto.timer").exists())
        code, out = self.run_cli("switch", "--auto")
        self.assertEqual(code, 0)
        # Restore entfernt alles
        self.run_cli("apply", "--modus", "auto")
        self.run_cli("restore")
        self.assertFalse((self.home / ".local/share/slaxx-look/app").exists())
        self.assertFalse((self.home / ".local/bin/slaxx-look").exists())
        self.assertFalse((self.home / ".config/autostart/slaxx-look-auto.desktop").exists())

    def test_fonts_and_desktop_icon(self):
        code, out = self.run_cli("apply", "--schrift", "11")
        self.assertEqual(code, 0, out)
        self.assertTrue((self.home / ".local/share/fonts/slaxx/InterVariable.ttf").exists())
        log = self.logtext()
        self.assertIn("font-name 'Inter 11'", log)
        self.assertIn("titlebar-font 'Inter Bold 11'", log)
        launcher = self.home / "Schreibtisch/slaxx-os.desktop"
        self.assertIn("Name=Slaxx OS", launcher.read_text())
        self.assertIn("nemo-icon-position 2420,40", log)
        self.run_cli("apply", "--schreibtisch-symbol", "nein")
        self.assertFalse(launcher.exists())
        self.run_cli("apply", "--schreibtisch-symbol", "ja")
        self.run_cli("restore")
        self.assertFalse(launcher.exists())
        self.assertFalse((self.home / ".local/share/fonts/slaxx").exists())

    def test_icons(self):
        try:
            import gi  # noqa: F401
            gi.require_version("Gtk", "3.0")
        except (ImportError, ValueError):
            self.skipTest("python3-gi/GTK nicht verfügbar")
        code, out = self.run_cli("apply")
        self.assertEqual(code, 0, out)
        theme = self.home / ".local/share/icons/Slaxx"
        self.assertTrue((theme / "index.theme").exists())
        self.assertTrue(list((theme / "48x48/apps").glob("*.png")))
        self.assertTrue((theme / "scalable/mimetypes/application-x-c64-prg.svg").exists())
        self.assertTrue((self.home / ".local/share/mime/packages/slaxx-c64.xml").exists())
        self.assertIn("icon-theme 'Slaxx'", self.logtext())
        self.assertIn("enable --now slaxx-look-icons.path", self.logtext())
        code, out = self.run_cli("icons")
        self.assertIn("aktuell", out)
        # eigenes Icon wird unverändert übernommen und löst Neubau aus
        own = self.home / ".local/share/slaxx-look/eigene-icons"
        own.mkdir(parents=True)
        (own / "slaxxcut.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64">'
                                          '<rect width="64" height="64" fill="#ff0000"/></svg>')
        code, out = self.run_cli("icons")
        self.assertIn("1 eigene Icons", out)
        self.assertTrue((theme / "48x48/apps/slaxxcut.png").exists())
        self.run_cli("apply", "--app-kacheln", "nein")
        self.assertFalse(theme.exists())
        self.run_cli("restore")
        self.assertFalse((self.home / ".config/systemd/user/slaxx-look-icons.path").exists())

    def test_validation(self):
        code, out = self.run_cli("apply", "--accent", "blau")
        self.assertEqual(code, 2)
        self.assertIn("#RRGGBB", out)
        code, out = self.run_cli("apply", "--dock-icons", "70")
        self.assertEqual(code, 2)
        code, out = self.run_cli("apply", "--modus", "auto", "--hell-ab", "7 Uhr")
        self.assertEqual(code, 2)

    def test_refuses_without_cinnamon(self):
        os.environ["XDG_CURRENT_DESKTOP"] = "GNOME"
        code, out = self.run_cli("apply")
        self.assertEqual(code, 2)
        self.assertIn("Cinnamon", out)


if __name__ == "__main__":
    unittest.main()
