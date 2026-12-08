// Slaxx Dock-Helfer (unsichtbar)
//
// Die Fensterliste (grouped-window-list) macht jeden Eintrag so hoch wie das ganze
// Panel – inklusive des Innenabstands, mit dem das Dock über dem Bildschirmrand
// "schwebt". Dadurch ragen Hervorhebung und Lauf-Anzeige unten aus dem Dock heraus.
// Dieses Applet bringt der Fensterliste im selben Panel bei, die Höhe ohne
// Innenabstand zu verwenden. Schlägt das fehl, bleibt einfach alles wie vorher.
const Applet = imports.ui.applet;
const AppletManager = imports.ui.appletManager;
const Mainloop = imports.mainloop;
const St = imports.gi.St;

const GWL_UUID = "grouped-window-list@cinnamon.org";
const PATCH_FLAG = "__slaxxDockPatched";

class SlaxxDockApplet extends Applet.Applet {
    constructor(metadata, orientation, panelHeight, instanceId) {
        super(orientation, panelHeight, instanceId);
        this.actor.hide();
        this._timeouts = [];
        this._signals = [];
    }

    on_applet_added_to_panel() {
        // Fensterliste lädt evtl. nach uns – mehrfach versuchen
        [300, 1500, 4000].forEach(ms => this._later(ms));
        this._signals.push([global.settings,
            global.settings.connect("changed::enabled-applets", () => this._later(1000))]);
        const ctx = St.ThemeContext.get_for_stage(global.stage);
        this._signals.push([ctx, ctx.connect("changed", () => this._later(500))]);
        this._signals.push([this.panel, this.panel.connect("size-changed", () => this._later(200))]);
    }

    _later(ms) {
        const id = Mainloop.timeout_add(ms, () => {
            this._timeouts = this._timeouts.filter(t => t !== id);
            this._patch();
            return false;
        });
        this._timeouts.push(id);
    }

    // Cinnamon 6.6: Panel ist ein JS-Objekt mit .actor; ab Cinnamon 6.8/Mint 27 selbst ein Widget
    _panelActor(panel) {
        return (panel.actor && typeof panel.actor.get_theme_node === "function") ? panel.actor : panel;
    }

    _contentHeight(panel) {
        // darf nie werfen – sonst bekommt die Fensterliste gar keine Höhe
        let full = 40;
        try {
            const actor = this._panelActor(panel);
            full = panel.heightForZones || actor.get_height() || full;
            const node = actor.get_theme_node();
            const pad = node.get_padding(St.Side.TOP) + node.get_padding(St.Side.BOTTOM);
            return Math.max(16, Math.round(full - pad));
        } catch (e) {
            return full;
        }
    }

    _patch() {
        try {
            for (const gwl of AppletManager.getRunningInstancesForUuid(GWL_UUID)) {
                if (!gwl || gwl.panel !== this.panel)
                    continue;
                {
                    // immer neu setzen: ersetzt auch einen Getter aus einer älteren Version
                    const panel = gwl.panel;
                    Object.defineProperty(gwl, "_panelHeight", {
                        configurable: true,
                        get: () => this._contentHeight(panel),
                        // ältere Cinnamon-Versionen schreiben _panelHeight selbst – ignorieren
                        set: () => {},
                    });
                    gwl[PATCH_FLAG] = true;
                }
                if (typeof gwl.on_panel_height_changed === "function")
                    gwl.on_panel_height_changed();
            }
        } catch (e) {
            global.logWarning("[slaxx-dock] Anpassung der Fensterliste fehlgeschlagen: " + e);
        }
    }

    on_applet_removed_from_panel() {
        this._timeouts.forEach(id => Mainloop.source_remove(id));
        this._timeouts = [];
        this._signals.forEach(([obj, id]) => obj.disconnect(id));
        this._signals = [];
        for (const gwl of AppletManager.getRunningInstancesForUuid(GWL_UUID)) {
            if (gwl && gwl[PATCH_FLAG]) {
                delete gwl._panelHeight;   // zurück zum Original
                delete gwl[PATCH_FLAG];
                if (gwl._panelHeight === undefined && gwl.panel) {
                    // Cinnamon-Versionen mit einfachem Feld statt Getter
                    gwl._panelHeight = gwl.panel.heightForZones || this._panelActor(gwl.panel).get_height();
                }
                if (typeof gwl.on_panel_height_changed === "function")
                    gwl.on_panel_height_changed();
            }
        }
    }
}

function main(metadata, orientation, panelHeight, instanceId) {
    return new SlaxxDockApplet(metadata, orientation, panelHeight, instanceId);
}
