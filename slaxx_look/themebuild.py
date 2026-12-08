"""Themes mit einer anderen Akzentfarbe neu übersetzen.

Das Bauskript legt die vorbereiteten SCSS-Quellen (Slaxx-Farben, Ampelknöpfe …) in
data/theme-sass/ ab. Hier wird darin nur die Akzentfarbe getauscht und neu übersetzt –
so passen auch abgeleitete Töne (Hover, gedrückt, Auswahlrahmen) zur neuen Farbe.
Benötigt libsass (Paket python3-libsass); ohne libsass ersetzt theme.py die Farbe direkt."""
import importlib.util
import re
import shutil
import tempfile
from pathlib import Path

from . import paths

BUILD_ACCENT = "#2F7DE1"


def available() -> bool:
    return importlib.util.find_spec("sass") is not None


def _compile(sdir: Path, entry: str) -> str:
    import sass
    return sass.compile(filename=str(sdir / entry), output_style="expanded", include_paths=[str(sdir)])


def compile_theme(name: str, accent: str, dst: Path) -> str:
    """Übersetzt GTK 3/4 nach dst und gibt die Cinnamon-Vorlage (mit Platzhaltern) zurück."""
    src = paths.data_dir() / "theme-sass" / name
    if not src.is_dir():
        raise FileNotFoundError(src)
    dark = name.endswith("Dark")
    pattern = re.compile(re.escape(BUILD_ACCENT), re.IGNORECASE)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / name
        shutil.copytree(src, work)
        for f in work.rglob("_colors.scss"):
            f.write_text(pattern.sub(accent, f.read_text()))
        for gtkver in ("gtk-3.0", "gtk-4.0"):
            sdir = work / gtkver
            dark_css = _compile(sdir, "gtk-dark.scss")
            (dst / gtkver).mkdir(parents=True, exist_ok=True)
            (dst / gtkver / "gtk.css").write_text(dark_css if dark else _compile(sdir, "gtk.scss"))
            (dst / gtkver / "gtk-dark.css").write_text(dark_css)
        css = _compile(work / "cinnamon", "cinnamon-dark.scss" if dark else "cinnamon.scss")
        panels = (work / "cinnamon-panels.css.in").read_text()
    return ("/* Slaxx – erzeugt aus Mint-Y (GPL-3.0-or-later) + Slaxx-Anpassungen */\n"
            + css + "\n\n" + panels)
