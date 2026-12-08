"""Obere Leiste + Dock einrichten."""
import json

from . import paths, spices
from .runner import Runner, gv_str, gv_strv

ID_BASE = 5100

TOP = [
    ("left", "menu@cinnamon.org"),
    ("left", "slaxx-appname@slaxx"),
    ("right", "systray@cinnamon.org"),
    ("right", "xapp-status@cinnamon.org"),
    ("right", "notifications@cinnamon.org"),
    ("right", "removable-drives@cinnamon.org"),
    ("right", "keyboard@cinnamon.org"),
    ("right", "network@cinnamon.org"),
    ("right", "sound@cinnamon.org"),
    ("right", "power@cinnamon.org"),
    ("right", "calendar@cinnamon.org"),
]

DOCK = [
    ("center", "grouped-window-list@cinnamon.org"),
    ("center", "separator@cinnamon.org"),
    ("center", "trash@cinnamon.org"),
    ("right", "slaxx-dock@slaxx"),
]

PINNED = [
    ["nemo.desktop"],
    ["firefox.desktop", "firefox_firefox.desktop", "org.mozilla.firefox.desktop"],
    ["thunderbird.desktop", "org.mozilla.Thunderbird.desktop"],
    ["org.x.velocitty.desktop", "org.gnome.Terminal.desktop", "xfce4-terminal.desktop"],
    ["mintinstall.desktop"],
    ["mintupdate.desktop"],
    ["cinnamon-settings.desktop"],
    ["xed.desktop", "org.x.editor.desktop"],
]

TOP_HEIGHT = 30
CLOCK_FORMAT = "%a. %-d. %b.  %H:%M"
CLOCK_TOOLTIP = "%A, %-d. %B %Y"


def build_layout():
    """enabled-applets-Liste und Zuordnung (panel, uuid) -> Instanz-ID."""
    enabled, ids, inst = [], {}, ID_BASE
    for panel, items in (("panel1", TOP), ("panel2", DOCK)):
        order = {"left": 0, "center": 0, "right": 0}
        for zone, uuid in items:
            if not uuid.endswith("@slaxx") and not spices.exists(uuid):
                continue
            inst += 1
            enabled.append(f"{panel}:{zone}:{order[zone]}:{uuid}:{inst}")
            ids[(panel, uuid)] = inst
            order[zone] += 1
    return enabled, ids, inst


def apply(r: Runner, cfg: dict):
    enabled, ids, last_id = build_layout()
    skipped = [u for _, u in TOP + DOCK if not u.endswith("@slaxx") and not spices.exists(u)]
    for u in skipped:
        r.say(f"Applet {u} nicht vorhanden – übersprungen")

    # Einstellungen vorbelegen, bevor Cinnamon die Applets lädt
    if ("panel1", "menu@cinnamon.org") in ids:
        spices.seed(r, "menu@cinnamon.org", ids[("panel1", "menu@cinnamon.org")], {
            "menu-custom": True, "menu-icon": str(paths.logo_file()),
            "menu-icon-size": 18, "menu-label": ""})
    if ("panel1", "calendar@cinnamon.org") in ids:
        spices.seed(r, "calendar@cinnamon.org", ids[("panel1", "calendar@cinnamon.org")], {
            "use-custom-format": True, "custom-format": CLOCK_FORMAT,
            "custom-tooltip-format": CLOCK_TOOLTIP})
    if ("panel2", "grouped-window-list@cinnamon.org") in ids:
        pinned = spices.desktop_files(PINNED)
        spices.seed(r, "grouped-window-list@cinnamon.org", ids[("panel2", "grouped-window-list@cinnamon.org")], {
            "pinned-apps": pinned, "title-display": 1, "group-apps": True,
            "show-all-workspaces": True})
        r.say("Im Dock angeheftet: " + ", ".join(pinned))

    h = max(48, int(cfg["dock_height"]))
    icons = int(cfg["dock_icons"])
    S = "org.cinnamon"
    r.gset(S, "panels-enabled", gv_strv(["1:0:top", "2:0:bottom"]))
    r.gset(S, "panels-height", gv_strv([f"1:{TOP_HEIGHT}", f"2:{h}"]))
    r.gset(S, "panels-autohide", gv_strv(["1:false", "2:false"]))
    r.gset(S, "panels-show-delay", gv_strv(["1:0", "2:0"]))
    r.gset(S, "panels-hide-delay", gv_strv(["1:0", "2:0"]))
    r.gset(S, "panel-zone-icon-sizes", gv_str(json.dumps([
        {"panelId": 1, "left": 18, "center": 0, "right": 18},
        {"panelId": 2, "left": 0, "center": icons, "right": 0}])))
    r.gset(S, "panel-zone-symbolic-icon-sizes", gv_str(json.dumps([
        {"panelId": 1, "left": 16, "center": 16, "right": 16},
        {"panelId": 2, "left": 28, "center": 28, "right": 28}])))
    r.gset(S, "panel-zone-text-sizes", gv_str(json.dumps([
        {"panelId": 1, "left": 0.0, "center": 0.0, "right": 0.0},
        {"panelId": 2, "left": 0.0, "center": 0.0, "right": 0.0}])))
    r.gset(S, "next-applet-id", str(last_id + 1))
    r.gset(S, "enabled-applets", gv_strv(enabled))
