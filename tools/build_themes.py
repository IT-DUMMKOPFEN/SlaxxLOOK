#!/usr/bin/env python3
"""Baut die Themes Slaxx-Dark und Slaxx-Light aus den Quellen von Mint-Y.

Mint-Y (https://github.com/linuxmint/mint-themes, GPL-3.0-or-later) liefert die
vollständige, gut gepflegte GTK3/GTK4/Cinnamon/Metacity-Basis. Dieses Skript
  1. kopiert die Quellen,
  2. ersetzt Farbpalette und Akzentfarbe durch die Slaxx-Farben,
  3. hängt die Slaxx-Anpassungen an (Ampel-Fensterknöpfe, Leisten, Dock),
  4. kompiliert alles mit libsass und legt das Ergebnis in data/themes/ ab.

Benutzung (nur zum Neubauen nötig – die fertigen Themes liegen bereits bei):
    pip install libsass
    git clone --depth 1 https://github.com/linuxmint/mint-themes /tmp/mint-themes
    python3 tools/build_themes.py /tmp/mint-themes
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import sass  # libsass

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "themes"
SRC_SLAXX = ROOT / "theme-src"
OUT_SASS = ROOT / "data" / "theme-sass"   # vorbereitete Quellen für Neubau mit anderer Akzentfarbe

BUILD_ACCENT = "#2F7DE1"          # wird bei der Installation ggf. durch die Wunschfarbe ersetzt
MINT_ACCENTS = ["#35a854", "#35A854"]
MINT_BLUE = "#0c75de"             # Akzent der mitgenutzten Mint-Y-Blue-Grafiken

# ---------------------------------------------------------------- Paletten
PALETTE = {
    "dark": {
        "gtk": {
            "base_color": "#1D2435",
            "text_color": "#E3E8F1",
            "header_bg": "#171E2E",
            "header_highlight": "#2A3347",
            "osd_bg_color": "#1F2738",
            "wm_title_unfocused": "#8790A3",
            "wm_button_hover_bg": "#2E3850",
            "wm_button_active_bg": "#8F9AB2",
            "wm_icon_bg": "#A9B3C7",
            "wm_icon_unfocused_bg": "#4A5468",
            "wm_icon_hover_bg": "#D5DCE8",
        },
        "cinnamon": {
            "bg_color": "#171E2E",
            "text_color": "#D6DCE8",
            "fg_color": "#E6EBF5",
            "panel_fg": "#E6EBF5",
        },
        "adwaita": {"#222226": "#171E2E", "#1d1d20": "#1D2435"},
        "traffic_off": "#4A5367",
    },
    "light": {
        "gtk": {
            "base_color": "#FFFFFF",
            "text_color": "#1F2737",
            "header_bg": "#E6EAF2",
            "separator_color": "#D6DCE6",
            "header_border": "#C3CAD8",
            "header_highlight": "#F3F5F9",
            "osd_bg_color": "#2A3345",
            "entry_border": "#BCC4D3",
            "trough_color_treeview": "#D6DCE6",
            "wm_title_unfocused": "#8C95A6",
            "wm_button_hover_bg": "#F7F9FC",
            "wm_button_active_bg": "#8E97A8",
            "wm_icon_bg": "#3A4254",
            "wm_icon_unfocused_bg": "#B3BBC9",
            "wm_icon_hover_bg": "#3A4254",
        },
        "cinnamon": {
            "bg_color": "#E6EAF2",
            "text_color": "#1F2737",
            "fg_color": "#1F2737",
            "panel_fg": "#1F2737",
        },
        "adwaita": {"#ebebed": "#E6EAF2", "#EBEBED": "#E6EAF2"},
        "traffic_off": "#C3C9D4",
    },
}


def patch_vars(scss: str, variant: str, values: dict) -> str:
    """Ersetzt `$name: wert;` im Block der gewünschten Variante (light/dark)."""
    split = re.search(r"\}\s*@else\s*\{", scss)
    if not split:
        raise SystemExit("Unerwarteter Aufbau von _colors.scss")
    head, tail = scss[:split.start()], scss[split.start():]
    part = head if variant == "light" else tail
    for name, val in values.items():
        part, n = re.subn(rf"(\${name}:\s*)[^;]+;", rf"\g<1>{val};", part, count=1)
        if n == 0:
            print(f"    Hinweis: ${name} nicht im {variant}-Block gefunden")
    return part + tail if variant == "light" else head + part


def replace_in_tree(path: Path, mapping: dict, exts=(".css", ".scss", ".svg", ".xml")):
    for f in path.rglob("*"):
        if f.is_file() and f.suffix in exts:
            text = f.read_text(encoding="utf-8", errors="ignore")
            new = text
            for old, rep in mapping.items():
                new = re.sub(re.escape(old), rep, new, flags=re.IGNORECASE)
            if new != text:
                f.write_text(new, encoding="utf-8")


def compile_scss(sass_dir: Path, entry: str) -> str:
    return sass.compile(filename=str(sass_dir / entry), output_style="expanded",
                        include_paths=[str(sass_dir)])


def build_gtk(mint: Path, work: Path, out: Path, gtkver: str, variant: str):
    src = mint / "src/Mint-Y" / gtkver
    sdir = work / gtkver / "sass"
    shutil.copytree(src / "sass", sdir)
    colors = sdir / "_colors.scss"
    text = colors.read_text()
    # beide Blöcke patchen: gtk.css (hell) und gtk-dark.css (dunkel) nutzen die Slaxx-Farben
    text = patch_vars(text, "light", PALETTE["light"]["gtk"])
    text = patch_vars(text, "dark", PALETTE["dark"]["gtk"])
    text = text.replace("#35A854", BUILD_ACCENT).replace("#35a854", BUILD_ACCENT)
    # „Empfohlene Aktion“-Knöpfe (z. B. Übernehmen) im Akzent statt Mint-Grün
    text = re.sub(r"\$suggested_color:\s*#[0-9A-Fa-f]{6};", f"$suggested_color: {BUILD_ACCENT};", text)
    colors.write_text(text)
    shutil.copy(SRC_SLAXX / f"_slaxx-{gtkver}.scss", sdir / "_slaxx.scss")
    for entry in ("gtk.scss", "gtk-dark.scss"):
        e = sdir / entry
        e.write_text(e.read_text().rstrip() + "\n@import 'slaxx';\n")
    shutil.copytree(sdir, OUT_SASS / out.name / gtkver)
    dark_css = compile_scss(sdir, "gtk-dark.scss")
    (out / gtkver).mkdir(parents=True)
    (out / gtkver / "gtk.css").write_text(dark_css if variant == "dark" else compile_scss(sdir, "gtk.scss"))
    # gtk-dark.css wird von libhandy/libadwaita-Apps bei prefer-dark geladen
    (out / gtkver / "gtk-dark.css").write_text(dark_css)
    blue_assets = mint / "src/Mint-Y/variations/Blue" / gtkver / "assets"
    shutil.copytree(blue_assets if blue_assets.exists() else src / "assets", out / gtkver / "assets")
    replace_in_tree(out / gtkver, {MINT_BLUE: BUILD_ACCENT})


def build_cinnamon(mint: Path, work: Path, out: Path, variant: str):
    src = mint / "src/Mint-Y/cinnamon"
    cdir = work / "cinnamon"
    shutil.copytree(src / "sass", cdir / "sass")
    colors = cdir / "sass" / "_colors.scss"
    text = patch_vars(colors.read_text(), variant, PALETTE[variant]["cinnamon"])
    text = re.sub(r"\$accent_color:\s*#[0-9a-fA-F]{6};", f"$accent_color: {BUILD_ACCENT};", text, count=1)
    colors.write_text(text)
    entry = "cinnamon-dark.scss" if variant == "dark" else "cinnamon.scss"
    css = compile_scss(cdir / "sass", entry)
    target = out / "cinnamon"
    target.mkdir(parents=True)
    for d in ("common-assets", f"{'dark' if variant == 'dark' else 'light'}-assets"):
        shutil.copytree(src / d, target / d)
    replace_in_tree(target, {a: BUILD_ACCENT for a in MINT_ACCENTS})
    shutil.copytree(cdir / "sass", OUT_SASS / out.name / "cinnamon")
    panel_css = (SRC_SLAXX / f"cinnamon-panels-{variant}.css.in").read_text()
    (OUT_SASS / out.name / "cinnamon-panels.css.in").write_text(panel_css)
    # Platzhalter (@ACCENT@, @DOCK_PAD_BOTTOM@ …) bleiben für die Installation stehen
    (target / "cinnamon.css.in").write_text(
        "/* Slaxx – erzeugt aus Mint-Y (GPL-3.0-or-later) + Slaxx-Anpassungen */\n"
        + css + "\n\n" + panel_css)
    thumb = src / ("mint-y-dark-thumbnail.png" if variant == "dark" else "mint-y-thumbnail.png")
    if thumb.exists():
        shutil.copy(thumb, target / "thumbnail.png")


def build_metacity(mint: Path, out: Path, variant: str):
    src = mint / "src/Mint-Y/metacity-1"
    target = out / "metacity-1"
    shutil.copytree(src, target)
    (target / "thumbnail.png").unlink(missing_ok=True)
    xml = (target / "metacity-theme-3.xml").read_text()
    xml = xml.replace("<name>Mint-Y</name>", f"<name>Slaxx-{variant.capitalize()}</name>")

    def ops(name, image):
        img = (f'\t<image filename="{image}" x="(width-object_width)/2" '
               f'y="(height-object_height)/2" width="object_width" height="object_height"/>')
        return f'<draw_ops name="{name}">\n{img}\n</draw_ops>'

    for func, color in (("close", "close"), ("maximize", "max"), ("unmaximize", "max"), ("minimize", "min")):
        for state, img in (("focused", f"tl-{color}.svg"), ("focused_prelight", f"tl-{color}-hover.svg"),
                           ("focused_pressed", f"tl-{color}-pressed.svg"), ("unfocused", "tl-off.svg")):
            name = f"{func}_{state}"
            xml, n = re.subn(rf'<draw_ops name="{name}">.*?</draw_ops>', ops(name, img), xml, flags=re.S)
            if n != 1:
                raise SystemExit(f"draw_ops {name} nicht gefunden")
    # schmalere Knöpfe, etwas Abstand zum linken Rand
    xml = xml.replace('<distance name="button_width" value="32"/>', '<distance name="button_width" value="22"/>')
    xml = xml.replace('<border name="title_border" left="12" right="8" top="3" bottom="3"/>',
                      '<border name="title_border" left="10" right="10" top="3" bottom="3"/>')
    xml = xml.replace('rounded_top_left="8" rounded_top_right="8"', 'rounded_top_left="10" rounded_top_right="10"')
    for a in MINT_ACCENTS:
        xml = xml.replace(a, BUILD_ACCENT)
    (target / "metacity-theme-3.xml").write_text(xml)
    write_traffic_svgs(target, PALETTE[variant]["traffic_off"])


def write_traffic_svgs(target: Path, off_color: str):
    colors = {"close": "#FF5F57", "min": "#FEBC2E", "max": "#28C840"}
    glyph = {
        "close": '<path d="M5 5L9 9M9 5L5 9" stroke="#4D0000" stroke-width="1.3" stroke-linecap="round"/>',
        "min": '<path d="M4.5 7H9.5" stroke="#5A3A00" stroke-width="1.4" stroke-linecap="round"/>',
        "max": '<path d="M5 5H8.2L5 8.2Z M9 9H5.8L9 5.8Z" fill="#00460F"/>',
    }

    def svg(fill, inner="", ring="rgba(0,0,0,0.18)"):
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14">'
                f'<circle cx="7" cy="7" r="6" fill="{fill}" stroke="{ring}" stroke-width="0.6"/>{inner}</svg>\n')

    for k, c in colors.items():
        (target / f"tl-{k}.svg").write_text(svg(c))
        (target / f"tl-{k}-hover.svg").write_text(svg(c, glyph[k]))
        (target / f"tl-{k}-pressed.svg").write_text(svg(_darken(c, 0.82), glyph[k]))
    (target / "tl-off.svg").write_text(svg(off_color))


def _darken(hexcol, f):
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02X%02X%02X" % (int(r * f), int(g * f), int(b * f))


def build_adwaita(mint: Path, out: Path, variant: str):
    mapping = dict(PALETTE[variant]["adwaita"])
    for a in MINT_ACCENTS:
        mapping[a] = BUILD_ACCENT
    for d in sorted((mint / "src/Mint-Y").glob("liba*-1.*")):
        shutil.copytree(d, out / d.name)
        replace_in_tree(out / d.name, mapping)


def write_meta(out: Path, name: str, variant: str):
    (out / "index.theme").write_text(
        "[Desktop Entry]\nType=X-GNOME-Metatheme\n"
        f"Name={name}\nComment=Slaxx OS Look ({'dunkel' if variant == 'dark' else 'hell'}), basiert auf Mint-Y\n"
        "Encoding=UTF-8\n\n[X-GNOME-Metatheme]\n"
        f"GtkTheme={name}\nMetacityTheme={name}\nIconTheme=Mint-Y-Blue\n"
        "ButtonLayout=close,minimize,maximize:\n")
    # Bewusst KEINE gtk-3.0/settings.ini: prefer-dark darin lässt GTK-Apps beim Start hängen.


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    mint = Path(sys.argv[1]).resolve()
    commit = subprocess.run(["git", "-C", str(mint), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True).stdout.strip() or "unbekannt"
    for variant in ("dark", "light"):
        name = f"Slaxx-{variant.capitalize()}"
        out = OUT / name
        print(f"Baue {name} (Mint-Y {commit}) …")
        if out.exists():
            shutil.rmtree(out)
        if (OUT_SASS / name).exists():
            shutil.rmtree(OUT_SASS / name)
        out.mkdir(parents=True)
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            build_gtk(mint, work, out, "gtk-3.0", variant)
            build_gtk(mint, work, out, "gtk-4.0", variant)
            build_cinnamon(mint, work, out, variant)
        build_metacity(mint, out, variant)
        build_adwaita(mint, out, variant)
        write_meta(out, name, variant)
        shutil.copy(mint / "debian" / "copyright", out / "COPYRIGHT-Mint-Y")
        (out / "BUILD-INFO").write_text(f"Mint-Y commit {commit}\nAkzent beim Bauen {BUILD_ACCENT}\n")
    print("Fertig:", OUT)


if __name__ == "__main__":
    main()
