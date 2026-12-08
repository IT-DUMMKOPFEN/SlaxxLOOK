// Slaxx App-Name – zeigt den Namen der aktiven App fett in der oberen Leiste.
// Klick öffnet ein kleines App-Menü (Neues Fenster, Beenden) – wie bei macOS.
const Applet = imports.ui.applet;
const PopupMenu = imports.ui.popupMenu;
const Util = imports.misc.util;
const Cinnamon = imports.gi.Cinnamon;
const Meta = imports.gi.Meta;

const DESKTOP_LABEL = "Schreibtisch";

// Zusätze, die in der Leiste nur Platz kosten ("Firefox Web Browser" -> "Firefox")
const SUFFIXES = [" Web Browser", " Web-Browser", " Webbrowser", " Browser",
                  " Mail Client", " E-Mail-Client", " Email Client", " Mail", " E-Mail"];

function shortName(name) {
    if (!name)
        return name;
    for (const sep of [" – ", " — ", " - ", ": "]) {
        const i = name.indexOf(sep);
        if (i > 0) {
            name = name.substring(0, i);
            break;
        }
    }
    for (const s of SUFFIXES) {
        if (name.length > s.length && name.endsWith(s))
            return name.substring(0, name.length - s.length);
    }
    return name;
}

class SlaxxAppNameApplet extends Applet.TextApplet {
    constructor(metadata, orientation, panelHeight, instanceId) {
        super(orientation, panelHeight, instanceId);
        this.actor.add_style_class_name("slaxx-appname");
        this._tracker = Cinnamon.WindowTracker.get_default();
        this._app = null;

        this.menuManager = new PopupMenu.PopupMenuManager(this);
        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.menuManager.addMenu(this.menu);

        this._focusId = global.display.connect("notify::focus-window", () => this._update());
        this._update();
    }

    _update() {
        if (this.menu && this.menu.isOpen)
            return;                      // während das Menü offen ist, nichts umschreiben
        const win = global.display.focus_window;
        this._app = null;
        let name = DESKTOP_LABEL;
        if (win && win.get_window_type() !== Meta.WindowType.DESKTOP) {
            const app = this._tracker.get_window_app(win);
            if (app && !app.is_window_backed()) {
                this._app = app;
                name = shortName(app.get_name());
            } else {
                name = win.get_wm_class() || win.get_title() || DESKTOP_LABEL;
            }
        }
        this.set_applet_label(name);
        this.set_applet_tooltip(this._app ? this._app.get_name() : "");
    }

    _buildMenu() {
        this.menu.removeAll();
        const app = this._app;
        if (!app) {
            this.menu.addAction("Persönlichen Ordner öffnen", () => Util.spawnCommandLine("nemo"));
            this.menu.addAction("Systemeinstellungen", () => Util.spawnCommandLine("cinnamon-settings"));
            return;
        }
        if (app.can_open_new_window())
            this.menu.addAction("Neues Fenster", () => app.open_new_window(-1));
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this.menu.addAction(`${shortName(app.get_name())} beenden`, () => app.request_quit());
    }

    on_applet_clicked() {
        if (!this.menu.isOpen)
            this._buildMenu();
        this.menu.toggle();
    }

    on_applet_removed_from_panel() {
        if (this._focusId) {
            global.display.disconnect(this._focusId);
            this._focusId = 0;
        }
        this.menu.destroy();
    }
}

function main(metadata, orientation, panelHeight, instanceId) {
    return new SlaxxAppNameApplet(metadata, orientation, panelHeight, instanceId);
}
