#!/usr/bin/env python3
"""Baut slaxx-look_<version>_all.deb (ohne debhelper, nur dpkg-deb).

    python3 tools/build_deb.py            # -> dist/slaxx-look_<version>_all.deb
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from slaxx_look import VERSION  # noqa: E402

DIST = ROOT / "dist"

CONTROL = f"""Package: slaxx-look
Version: {VERSION}
Section: x11
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-3.0, libglib2.0-bin, libgtk-3-bin, shared-mime-info, dconf-cli, fontconfig
Recommends: cinnamon (>= 6.0), nemo, mint-y-icons, python3-libsass, x11-xserver-utils, xdg-user-dirs
Maintainer: Slaxx <slaxx@localhost>
Homepage: https://github.com/IT-DUMMKOPFEN
Description: Slaxx OS Look für Linux Mint (Cinnamon)
 Richtet Linux Mint so ein, dass es wie Slaxx OS aussieht: obere Leiste mit
 App-Namen, schwebendes Dock, Themes Slaxx-Dark/Slaxx-Light mit
 Ampel-Fensterknöpfen, Schrift Inter, Hintergründe und automatisches
 Umschalten hell/dunkel nach Uhrzeit.
 .
 Nach der Installation: Menü > Einstellungen > Slaxx Look, oder
 im Terminal "slaxx-look apply". Rückgängig: "slaxx-look restore".
"""

LAUNCHER = """#!/usr/bin/python3
import sys
sys.path.insert(0, "/usr/lib/slaxx-look")
from slaxx_look.cli import main
sys.exit(main())
"""

DESKTOP = """[Desktop Entry]
Type=Application
Name=Slaxx Look
Comment=Darstellung von Slaxx OS einstellen
Exec=slaxx-look gui
Icon=slaxx-look
Categories=Settings;DesktopSettings;
StartupNotify=true
"""

PRERM = """#!/bin/sh
set -e
if [ "$1" = remove ]; then
  echo "Hinweis: Slaxx Look ändert nur Einstellungen der Benutzer."
  echo "Wer den Originalzustand zurück möchte, führt VOR dem Entfernen als"
  echo "jeweiliger Benutzer 'slaxx-look restore' aus."
fi
exit 0
"""

COPYRIGHT = """Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: slaxx-look

Files: *
Copyright: 2026 Slaxx
License: GPL-3.0-or-later

Files: usr/share/slaxx-look/themes/*
Copyright: 2012-2026 Clement Lefebvre / Linux Mint (Mint-Y), 2026 Slaxx (Anpassungen)
License: GPL-3.0-or-later
 Abgeleitet von Mint-Y, siehe COPYRIGHT-Mint-Y im jeweiligen Theme-Ordner.

Files: usr/share/slaxx-look/fonts/*
Copyright: 2016 The Inter Project Authors
License: OFL-1.1
 Siehe usr/share/slaxx-look/fonts/OFL-Inter.txt

License: GPL-3.0-or-later
 On Debian systems, the full text of the GNU General Public License version 3
 can be found in /usr/share/common-licenses/GPL-3.
"""


def main():
    DIST.mkdir(exist_ok=True)
    out = DIST / f"slaxx-look_{VERSION}_all.deb"
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    with tempfile.TemporaryDirectory() as tmp:
        pkg = Path(tmp) / "pkg"
        lib = pkg / "usr/lib/slaxx-look"
        share = pkg / "usr/share/slaxx-look"
        shutil.copytree(ROOT / "slaxx_look", lib / "slaxx_look", ignore=ignore)
        shutil.copytree(ROOT / "data", share, ignore=ignore)

        bindir = pkg / "usr/bin"
        bindir.mkdir(parents=True)
        (bindir / "slaxx-look").write_text(LAUNCHER)
        apps = pkg / "usr/share/applications"
        apps.mkdir(parents=True)
        (apps / "slaxx-look.desktop").write_text(DESKTOP)
        # App-Symbol im einheitlichen Slaxx-Stil (PNG in allen Größen)
        for size in (32, 48, 64, 128, 256, 512):
            icon = pkg / f"usr/share/icons/hicolor/{size}x{size}/apps"
            icon.mkdir(parents=True)
            shutil.copy(ROOT / f"data/assets/icons/slaxx-look-{size}.png", icon / "slaxx-look.png")
        doc = pkg / "usr/share/doc/slaxx-look"
        doc.mkdir(parents=True)
        (doc / "copyright").write_text(COPYRIGHT)
        shutil.copy(ROOT / "README.md", doc / "README.md")

        deb = pkg / "DEBIAN"
        deb.mkdir()
        size_kb = sum(f.stat().st_size for f in pkg.rglob("*") if f.is_file()) // 1024
        (deb / "control").write_text(CONTROL.replace("Section:", f"Installed-Size: {size_kb}\nSection:", 1))
        (deb / "prerm").write_text(PRERM)

        # Rechte: Verzeichnisse 755, Dateien 644, Skripte 755
        for p in pkg.rglob("*"):
            os.chmod(p, 0o755 if p.is_dir() else 0o644)
        for p in (bindir / "slaxx-look", deb / "prerm"):
            os.chmod(p, 0o755)

        subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(pkg), str(out)], check=True)
    print(out)


if __name__ == "__main__":
    main()
