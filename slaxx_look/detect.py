"""Erkennung von Mint-Version, Cinnamon-Version und Sitzungstyp."""
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .runner import Runner

MIN_CINNAMON = (6, 0)


@dataclass
class SystemInfo:
    distro: str = "unbekannt"
    mint_version: tuple = ()          # z. B. (22, 3) oder (27,)
    mint_codename: str = ""
    cinnamon_version: tuple = ()      # z. B. (6, 6, 9)
    session: str = "unbekannt"        # x11 | wayland | unbekannt
    desktop: str = ""
    tools: dict = field(default_factory=dict)

    @property
    def is_cinnamon(self) -> bool:
        return "cinnamon" in self.desktop.lower()

    @property
    def is_wayland(self) -> bool:
        return self.session == "wayland"

    @property
    def cinnamon_str(self) -> str:
        return ".".join(map(str, self.cinnamon_version)) or "nicht gefunden"

    @property
    def mint_str(self) -> str:
        return ".".join(map(str, self.mint_version))

    def problems(self):
        """Liste von Hinderungsgründen (leer = alles gut)."""
        out = []
        if not self.is_cinnamon:
            out.append("Keine Cinnamon-Sitzung erkannt (XDG_CURRENT_DESKTOP).")
        if self.cinnamon_version and self.cinnamon_version < MIN_CINNAMON:
            out.append(f"Cinnamon {self.cinnamon_str} ist zu alt (mindestens 6.0).")
        for tool, ok in self.tools.items():
            if not ok:
                out.append(f"Programm '{tool}' fehlt.")
        return out

    def notes(self):
        """Hinweise, die nicht blockieren."""
        out = []
        if self.is_wayland:
            out.append("Wayland-Sitzung: unterstützt, aber weniger getestet als X11 – "
                       "Auffälligkeiten bitte mit 'slaxx-look status' melden.")
        if self.mint_version and self.mint_version[0] == 27:
            out.append("Mint 27: neu – bitte Prüfliste in der README durchgehen.")
        if self.mint_version and self.mint_version[0] not in (22, 27):
            out.append(f"Mint {self.mint_str} ist nicht offiziell unterstützt (getestet: 22.3).")
        return out


def _parse_version(text):
    m = re.search(r"(\d+(?:\.\d+)*)", text or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def _read_kv(path: Path):
    data = {}
    if path.exists():
        for line in path.read_text(errors="ignore").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip().strip('"')
    return data


def detect() -> SystemInfo:
    info = SystemInfo()
    mint = _read_kv(Path("/etc/linuxmint/info"))
    osr = _read_kv(Path("/etc/os-release"))
    if mint:
        info.distro = mint.get("DESCRIPTION", "Linux Mint")
        info.mint_version = _parse_version(mint.get("RELEASE", ""))
        info.mint_codename = mint.get("CODENAME", "")
    else:
        info.distro = osr.get("PRETTY_NAME", "unbekannt")
        if osr.get("ID") == "linuxmint":
            info.mint_version = _parse_version(osr.get("VERSION_ID", ""))
    info.cinnamon_version = _parse_version(Runner.read(["cinnamon", "--version"]))
    info.session = os.environ.get("XDG_SESSION_TYPE", "unbekannt") or "unbekannt"
    info.desktop = os.environ.get("XDG_CURRENT_DESKTOP", "")
    info.tools = {t: shutil.which(t) is not None for t in ("gsettings", "dconf", "dbus-send")}
    return info
