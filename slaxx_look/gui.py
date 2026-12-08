"""Grafische Oberfläche von Slaxx Look (GTK 3).

Die Oberfläche ändert selbst nichts am System: Sie baut aus den Eingaben einen
Aufruf von `slaxx-look apply …` (bzw. switch/restore) und startet ihn als eigenen
Prozess. So verhalten sich Oberfläche und Kommandozeile garantiert gleich."""
import os
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango  # noqa: E402

from . import VERSION, backup, config, detect, icons, modes, paths, wallpaper  # noqa: E402

MODE_ITEMS = [("dunkel", "Dunkel"), ("hell", "Hell"), ("auto", "Automatisch nach Uhrzeit")]
THUMB_W, THUMB_H = 176, 99


def _cli_cmd(*args):
    """Befehl, um die Kommandozeile dieses Pakets als eigenen Prozess zu starten."""
    return [sys.executable, "-m", "slaxx_look", *args]


def _cli_env():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(paths.PACKAGE_DIR.parent) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _rgba_to_hex(rgba: Gdk.RGBA) -> str:
    return "#%02X%02X%02X" % (round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255))


def _hex_to_rgba(hexcol: str) -> Gdk.RGBA:
    c = Gdk.RGBA()
    c.parse(hexcol)
    return c


class TimeRow(Gtk.Box):
    """HH:MM mit zwei Drehfeldern."""

    def __init__(self, value: str):
        super().__init__(spacing=4)
        h, m = (int(x) for x in value.split(":"))
        self.h = Gtk.SpinButton.new_with_range(0, 23, 1)
        self.m = Gtk.SpinButton.new_with_range(0, 59, 5)
        for sp, val in ((self.h, h), (self.m, m)):
            sp.set_value(val)
            sp.set_wrap(True)
            sp.set_width_chars(2)
            sp.connect("output", self._two_digits)
        self.pack_start(self.h, False, False, 0)
        self.pack_start(Gtk.Label(label=":"), False, False, 0)
        self.pack_start(self.m, False, False, 0)

    @staticmethod
    def _two_digits(spin):
        spin.set_text(f"{int(spin.get_value()):02d}")
        return True

    def get(self) -> str:
        return f"{int(self.h.get_value()):02d}:{int(self.m.get_value()):02d}"


def _row(label: str, widget: Gtk.Widget, hint: str = None) -> Gtk.Box:
    box = Gtk.Box(spacing=12, margin_top=6, margin_bottom=6)
    texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    lab = Gtk.Label(label=label, xalign=0)
    texts.pack_start(lab, False, False, 0)
    if hint:
        h = Gtk.Label(label=hint, xalign=0, wrap=True, max_width_chars=52)
        h.get_style_context().add_class("dim-label")
        texts.pack_start(h, False, False, 0)
    box.pack_start(texts, True, True, 0)
    widget.set_valign(Gtk.Align.CENTER)
    box.pack_end(widget, False, False, 0)
    return box


def _section(title: str) -> Gtk.Label:
    lab = Gtk.Label(xalign=0, margin_top=14, margin_bottom=2)
    lab.set_markup(f"<b>{GLib.markup_escape_text(title)}</b>")
    return lab


def _page() -> (Gtk.ScrolledWindow, Gtk.Box):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin=18, spacing=2)
    sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
    sc.add(box)
    return sc, box


class SlaxxLookWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Slaxx Look")
        self.set_default_size(860, 600)
        logo = paths.data_dir() / "assets" / "slaxx-logo.svg"
        if logo.exists():
            self.set_icon_from_file(str(logo))
        self.cfg = config.load()
        self.busy = False

        hb = Gtk.HeaderBar(show_close_button=True, title="Slaxx Look", subtitle=f"Version {VERSION}")
        self.set_titlebar(hb)

        stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        side = Gtk.StackSidebar(stack=stack)
        side.set_size_request(190, -1)
        stack.add_titled(self._page_look(), "look", "Darstellung")
        stack.add_titled(self._page_wallpaper(), "wall", "Hintergrund")
        stack.add_titled(self._page_dock(), "dock", "Dock und Leiste")
        stack.add_titled(self._page_system(), "sys", "System")

        body = Gtk.Box()
        body.pack_start(side, False, False, 0)
        body.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)
        body.pack_start(stack, True, True, 0)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.pack_start(body, True, True, 0)
        outer.pack_start(Gtk.Separator(), False, False, 0)
        outer.pack_start(self._action_bar(), False, False, 0)
        self.add(outer)
        self._mode_changed()
        self._refresh_status()

    # ------------------------------------------------------------ Seiten
    def _page_look(self):
        sc, box = _page()
        box.pack_start(_section("Hell und dunkel"), False, False, 0)
        self.mode = Gtk.ComboBoxText()
        for key, text in MODE_ITEMS:
            self.mode.append(key, text)
        self.mode.set_active_id(self.cfg["mode"])
        self.mode.connect("changed", self._mode_changed)
        box.pack_start(_row("Modus", self.mode), False, False, 0)
        self.t_light = TimeRow(self.cfg["auto_light"])
        self.t_dark = TimeRow(self.cfg["auto_dark"])
        self.auto_rows = [_row("Hell ab", self.t_light), _row("Dunkel ab", self.t_dark,
                          "Der Hintergrund wechselt mit, wenn es ein passendes Gegenstück gibt.")]
        for r in self.auto_rows:
            box.pack_start(r, False, False, 0)

        box.pack_start(_section("Farbe und Schrift"), False, False, 0)
        accent_box = Gtk.Box(spacing=6)
        self.accent = Gtk.ColorButton(rgba=_hex_to_rgba(self.cfg["accent"]), use_alpha=False)
        reset = Gtk.Button(label="Standard")
        reset.connect("clicked", lambda *_: self.accent.set_rgba(_hex_to_rgba(config.DEFAULTS["accent"])))
        accent_box.pack_start(self.accent, False, False, 0)
        accent_box.pack_start(reset, False, False, 0)
        box.pack_start(_row("Akzentfarbe", accent_box, "Auswahl, Schalter, Lauf-Anzeige im Dock"), False, False, 0)
        self.font = Gtk.SpinButton.new_with_range(7, 16, 1)
        self.font.set_value(int(self.cfg["font_size"]))
        box.pack_start(_row("Schriftgröße (Inter)", self.font), False, False, 0)
        return sc

    def _page_wallpaper(self):
        sc, box = _page()
        box.pack_start(_section("Hintergrundbild"), False, False, 0)
        hint = Gtk.Label(xalign=0, wrap=True,
                         label="Im Modus „Automatisch“ wird bei hell/dunkel das passende Gegenstück "
                               "verwendet (z. B. Galaxie dunkel ↔ Galaxie hell).")
        hint.get_style_context().add_class("dim-label")
        box.pack_start(hint, False, False, 4)
        self.flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.SINGLE, max_children_per_line=4,
                                min_children_per_line=2, row_spacing=8, column_spacing=8,
                                homogeneous=True, margin_top=8)
        self.wall_children = {}
        for name in wallpaper.available():
            child = Gtk.FlowBoxChild()
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=4)
            img = Gtk.Image()
            src = paths.wallpapers_dir() / name
            if not src.exists():
                src = paths.data_dir() / "wallpapers" / name
            try:
                img.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(src), THUMB_W, THUMB_H, True))
            except GLib.Error:
                img.set_from_icon_name("image-missing", Gtk.IconSize.DIALOG)
            label = Gtk.Label(label=name.rsplit(".", 1)[0].replace("-", " "), ellipsize=Pango.EllipsizeMode.END)
            v.pack_start(img, False, False, 0)
            v.pack_start(label, False, False, 0)
            child.add(v)
            child.wall_name = name
            self.flow.add(child)
            self.wall_children[name] = child
        if self.cfg["wallpaper"] in self.wall_children:
            self.flow.select_child(self.wall_children[self.cfg["wallpaper"]])
        box.pack_start(self.flow, False, False, 0)
        return sc

    def _page_dock(self):
        sc, box = _page()
        box.pack_start(_section("Dock"), False, False, 0)
        self.dock_h = Gtk.SpinButton.new_with_range(48, 160, 2)
        self.dock_h.set_value(int(self.cfg["dock_height"]))
        self.dock_gap = Gtk.SpinButton.new_with_range(0, 40, 1)
        self.dock_gap.set_value(int(self.cfg["dock_gap"]))
        self.dock_icons = Gtk.SpinButton.new_with_range(16, 128, 2)
        self.dock_icons.set_value(int(self.cfg["dock_icons"]))
        box.pack_start(_row("Höhe (px)", self.dock_h), False, False, 0)
        box.pack_start(_row("Abstand zum Bildschirmrand (px)", self.dock_gap, "0 = Dock sitzt direkt am Rand"),
                       False, False, 0)
        box.pack_start(_row("Symbolgröße (px)", self.dock_icons), False, False, 0)
        box.pack_start(_section("Schreibtisch"), False, False, 0)
        self.desk = Gtk.Switch(active=bool(self.cfg["desktop_icon"]))
        box.pack_start(_row("Symbol „Slaxx OS“ oben rechts", self.desk), False, False, 0)
        box.pack_start(_section("Symbole"), False, False, 0)
        self.icons_sw = Gtk.Switch(active=bool(self.cfg["icons"]))
        box.pack_start(_row("Einheitliche App-Kacheln", self.icons_sw,
                            "Jedes App-Symbol auf einer Navy-Kachel; neue Apps bekommen ihre Kachel "
                            "automatisch. Dazu blaue Ordner und Symbole für .prg, .sid, .d64, .crt."),
                       False, False, 0)
        regen = Gtk.Button(label="Neu erzeugen")
        regen.connect("clicked", lambda *_: self._run(["icons", "--neu"], "App-Kacheln neu erzeugen"))
        box.pack_start(_row("Alle Kacheln neu erzeugen", regen), False, False, 0)
        own = Gtk.Button(label="Ordner öffnen")
        own.connect("clicked", self._open_own_icons)
        box.pack_start(_row("Eigene Icons", own,
                            "PNG oder SVG mit dem Icon-Namen der App ablegen (Liste: "
                            "slaxx-look icons --liste), dann „Neu erzeugen“. Eigene Icons "
                            "werden unverändert ohne Kachel übernommen."), False, False, 0)
        return sc

    def _page_system(self):
        sc, box = _page()
        info = detect.detect()
        box.pack_start(_section("System"), False, False, 0)
        for k, v in (("System", info.distro), ("Cinnamon", info.cinnamon_str), ("Sitzung", info.session)):
            box.pack_start(_row(k, Gtk.Label(label=v, selectable=True)), False, False, 0)
        for p in info.problems() + info.notes():
            lab = Gtk.Label(label="⚠ " + p, xalign=0, wrap=True)
            box.pack_start(lab, False, False, 2)

        box.pack_start(_section("Sicherungen"), False, False, 0)
        self.backup_label = Gtk.Label(xalign=1)
        box.pack_start(_row("Originalzustand", self.backup_label), False, False, 0)
        undo = Gtk.Button(label="Letzte Änderung zurücknehmen")
        undo.connect("clicked", lambda *_: self._run(["restore", "--letzter"], "Letzte Änderung zurücknehmen"))
        box.pack_start(_row("Schnappschuss", undo, "Stellt den Zustand vor dem letzten „Übernehmen“ wieder her."),
                       False, False, 0)
        orig = Gtk.Button(label="Original wiederherstellen")
        orig.get_style_context().add_class("destructive-action")
        orig.connect("clicked", self._confirm_restore)
        box.pack_start(_row("Alles zurück", orig,
                            "Stellt Mint so wieder her, wie es vor Slaxx Look war, und entfernt Themes, "
                            "Applets, Zeitplan und Schrift."), False, False, 0)
        self.sys_buttons = [undo, orig]
        return sc

    def _action_bar(self):
        bar = Gtk.Box(spacing=8, margin=10)
        self.status = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.spinner = Gtk.Spinner()
        self.apply_btn = Gtk.Button(label="Übernehmen")
        self.apply_btn.get_style_context().add_class("suggested-action")
        self.apply_btn.connect("clicked", self._apply)
        log_btn = Gtk.ToggleButton(label="Protokoll")
        self.log_view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        log_sc = Gtk.ScrolledWindow(min_content_height=220, min_content_width=560)
        log_sc.add(self.log_view)
        self.log_pop = Gtk.Popover(relative_to=log_btn, position=Gtk.PositionType.TOP)
        self.log_pop.add(log_sc)
        log_btn.connect("toggled", lambda b: self.log_pop.show_all() if b.get_active() else self.log_pop.hide())
        self.log_pop.connect("closed", lambda *_: log_btn.set_active(False))
        bar.pack_start(self.spinner, False, False, 0)
        bar.pack_start(self.status, True, True, 0)
        bar.pack_end(self.apply_btn, False, False, 0)
        bar.pack_end(log_btn, False, False, 0)
        return bar

    # ------------------------------------------------------------ Logik
    def _mode_changed(self, *_):
        auto = self.mode.get_active_id() == "auto"
        for r in self.auto_rows:
            r.set_sensitive(auto)

    def _refresh_status(self):
        if backup.has_original():
            st = backup.read_state()
            self.backup_label.set_text(f"gesichert am {st.get('created', '?')}")
            cfg = config.load()
            now = modes.effective_mode(cfg)
            self.status.set_text(f"Slaxx Look ist aktiv · Modus {cfg['mode']} (jetzt {now})")
        else:
            self.backup_label.set_text("noch keine Sicherung")
            self.status.set_text("Slaxx Look ist noch nicht aktiv – „Übernehmen“ richtet alles ein.")
        for b in self.sys_buttons:
            b.set_sensitive(backup.has_original() and not self.busy)

    def _collect_args(self):
        sel = self.flow.get_selected_children()
        wall = sel[0].wall_name if sel else self.cfg["wallpaper"]
        return ["apply",
                "--modus", self.mode.get_active_id(),
                "--hell-ab", self.t_light.get(), "--dunkel-ab", self.t_dark.get(),
                "--accent", _rgba_to_hex(self.accent.get_rgba()),
                "--schrift", str(int(self.font.get_value())),
                "--wallpaper", wall,
                "--dock-height", str(int(self.dock_h.get_value())),
                "--dock-gap", str(int(self.dock_gap.get_value())),
                "--dock-icons", str(int(self.dock_icons.get_value())),
                "--schreibtisch-symbol", "ja" if self.desk.get_active() else "nein",
                "--app-kacheln", "ja" if self.icons_sw.get_active() else "nein"]

    def _open_own_icons(self, *_):
        d = icons.own_icons_dir()
        d.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["xdg-open", str(d)])

    def _apply(self, *_):
        self._run(self._collect_args(), "Übernehmen")

    def _confirm_restore(self, *_):
        dlg = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                                buttons=Gtk.ButtonsType.NONE, text="Originalzustand wiederherstellen?")
        dlg.format_secondary_text("Leisten, Theme, Schrift und Hintergrund werden auf den Stand vor Slaxx Look "
                                  "zurückgesetzt. Slaxx Look selbst wird dabei aus dem Menü entfernt.")
        dlg.add_button("Abbrechen", Gtk.ResponseType.CANCEL)
        ok = dlg.add_button("Wiederherstellen", Gtk.ResponseType.OK)
        ok.get_style_context().add_class("destructive-action")
        resp = dlg.run()
        dlg.destroy()
        if resp == Gtk.ResponseType.OK:
            self._run(["restore"], "Wiederherstellen")

    def _log(self, text):
        buf = self.log_view.get_buffer()
        buf.insert(buf.get_end_iter(), text)
        self.log_view.scroll_to_iter(buf.get_end_iter(), 0, False, 0, 0)
        return False

    def _set_busy(self, busy, msg=None):
        self.busy = busy
        self.apply_btn.set_sensitive(not busy)
        (self.spinner.start if busy else self.spinner.stop)()
        if msg:
            self.status.set_text(msg)
        for b in self.sys_buttons:
            b.set_sensitive(not busy and backup.has_original())

    def _run(self, args, title):
        if self.busy:
            return
        self._set_busy(True, f"{title} …")
        self._log(f"\n$ slaxx-look {' '.join(args)}\n")

        def worker():
            try:
                p = subprocess.Popen(_cli_cmd(*args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, env=_cli_env(), cwd=str(paths.home()))
                for line in p.stdout:
                    GLib.idle_add(self._log, line)
                code = p.wait()
            except OSError as e:
                GLib.idle_add(self._log, f"Fehler: {e}\n")
                code = -1
            GLib.idle_add(self._done, title, code, args[0])

        threading.Thread(target=worker, daemon=True).start()

    def _done(self, title, code, cmd):
        self._set_busy(False)
        if code == 0:
            self.cfg = config.load()
            self._refresh_status()
            if cmd == "restore" and not backup.has_original():
                self.status.set_text("Originalzustand wiederhergestellt.")
        else:
            self.status.set_text(f"{title} fehlgeschlagen (Code {code}) – Details im Protokoll.")
            self.log_pop.show_all()
        return False


class SlaxxLookApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="de.slaxx.Look")

    def do_activate(self):
        win = self.props.active_window or SlaxxLookWindow(self)
        win.show_all()
        win._mode_changed()
        win.present()


def main():
    return SlaxxLookApp().run([sys.argv[0]])
