# Slaxx Look

Slaxx Look lässt Linux Mint (Cinnamon) wie **Slaxx OS** aussehen: obere Leiste mit
App-Namen, schwebendes Dock, Themes Slaxx-Dark/Slaxx-Light mit Ampel-Fensterknöpfen,
Schrift Inter, einheitliche App-Kacheln, Hintergründe und automatisches Umschalten
hell/dunkel nach Uhrzeit – mit grafischer Oberfläche und vollständiger Rückkehr zum
Originalzustand.

Aktuelle Version: **0.9.0** · getestet auf Linux Mint 22.3 (Cinnamon 6.6, X11)
Neu in 0.3.0: eigene Themes **Slaxx-Dark** und **Slaxx-Light** für GTK 3, GTK 4,
libadwaita (über Mints Anpassung), Fensterrahmen und Cinnamon (Menüs, Leisten, Dock) –
mit Ampel-Fensterknöpfen links.

Neu in 0.4.1: Modus **auto** schaltet zu festen Uhrzeiten zwischen hell und dunkel um
(Standard: hell ab 07:00, dunkel ab 19:00). Der Hintergrund wechselt mit, wenn es ein
passendes Gegenstück gibt (Galaxie dunkel ↔ hell, Platine dunkel ↔ hell; Gipfel bleibt).

Neu in 0.5.0:
- Schrift **Inter** für Oberfläche, Fenstertitel und Schreibtisch (wird mitgeliefert,
  falls nicht schon installiert; SIL Open Font License, `data/fonts/OFL-Inter.txt`).
- Schreibtisch-Symbol **„Slaxx OS“** (Laufwerk, öffnet „Rechner“) oben rechts.
- Obere Leiste: kurze App-Namen („Firefox“ statt „Firefox Web Browser“) und ein
  App-Menü per Klick auf den Namen (Neues Fenster, Beenden).

Neu in 0.6.0: grafische Oberfläche. Nach dem ersten `apply` steht **Slaxx Look** im
Menü unter *Einstellungen*; alternativ `./slaxx-look gui`. Die Oberfläche ruft intern
dieselben Befehle auf wie die Kommandozeile („Protokoll“ zeigt die Ausgabe).

Neu in 0.8.0: Icon-Theme **Slaxx** – jedes App-Symbol sitzt auf einer einheitlichen
Navy-Kachel (Squircle mit Verlauf), blaue Ordner (über Mint-Y-Blue) und eigene Symbole
für C64-Dateien (.prg, .sid, .d64/.d71/.d81/.g64, .crt, .t64/.tap). Neue Apps bekommen
ihre Kachel automatisch: ein systemd-Pfad-Wächter (`slaxx-look-icons.path`) bemerkt
Änderungen in den Anwendungsordnern und ruft `slaxx-look icons` auf.

Neu in 0.9.0:
- **Akzentfarbe sauber nachgerechnet:** Mit `python3-libsass` (wird vom Paket empfohlen)
  werden die Themes bei einer anderen Akzentfarbe neu übersetzt – auch Hover-, Gedrückt-
  und Rahmentöne passen dann zur Farbe.
- **Eigene Icons:** PNG/SVG mit dem Icon-Namen der App nach
  `~/.local/share/slaxx-look/eigene-icons/` legen (Namen: `slaxx-look icons --liste`),
  dann `slaxx-look icons --neu`. Eigene Icons werden unverändert (ohne Kachel) übernommen.
- **Mint 27 / Wayland:** Bildschirmgröße über GDK (statt nur xrandr), Hinweise in `status`,
  Prüfliste unten.

## Installation als Paket (empfohlen)

```bash
sudo apt install ./slaxx-look_0.9.0_all.deb
slaxx-look apply          # oder: Menü → Einstellungen → Slaxx Look
```

Das Paket legt das Programm nach `/usr/lib/slaxx-look`, die Daten nach
`/usr/share/slaxx-look` und den Befehl nach `/usr/bin/slaxx-look`. Eine ältere
Benutzer-Kopie aus den ZIP-Versionen (`~/.local/share/slaxx-look/app`) wird beim
nächsten `apply` automatisch entfernt; Einstellungen und Sicherungen bleiben.

**Entfernen:** erst `slaxx-look restore` (stellt den Originalzustand her),
dann `sudo apt remove slaxx-look`. Das Paket selbst ändert nichts an
Benutzereinstellungen.

Paket neu bauen: `python3 tools/build_deb.py` → `dist/`.

## Benutzung (ohne Paket, direkt aus dem Ordner)

```bash
unzip slaxx-look-0.9.0.zip && cd slaxx-look-0.9.0
./slaxx-look status
./slaxx-look apply
```

| Befehl | Wirkung |
|---|---|
| `./slaxx-look gui` | Oberfläche öffnen |
| `./slaxx-look status` | Mint-/Cinnamon-Version, Sitzung, aktive Einstellungen, Sicherungen |
| `./slaxx-look apply` | Slaxx-Look anwenden (merkt sich die Optionen für das nächste Mal) |
| `./slaxx-look apply --dock-gap 0 --dock-icons 48` | Optionen ändern |
| `./slaxx-look apply --modus hell` | helle Variante |
| `./slaxx-look apply --modus auto` | automatisch nach Uhrzeit (hell 07:00, dunkel 19:00) |
| `./slaxx-look apply --modus auto --hell-ab 06:30 --dunkel-ab 20:00` | eigene Uhrzeiten |
| `slaxx-look switch hell` / `switch dunkel` | sofort wechseln, ohne Sicherung (schnell) |
| `./slaxx-look apply --schrift 11` | Schriftgröße der Oberfläche (Standard 10) |
| `./slaxx-look apply --schreibtisch-symbol nein` | ohne „Slaxx OS“-Symbol |
| `./slaxx-look apply --app-kacheln nein` | ohne App-Kacheln (Basis-Icon-Theme) |
| `slaxx-look icons --neu` | alle App-Kacheln neu erzeugen |
| `slaxx-look icons --liste` | Apps mit Icon-Namen (für eigene Icons) |
| `./slaxx-look apply --accent "#3A8EF6"` | andere Akzentfarbe |
| `./slaxx-look apply --wallpaper platine-dunkel-1920x1080.jpg` | anderer Hintergrund |
| `./slaxx-look wallpapers` | Hintergründe auflisten (`*` = aktiv) |
| `./slaxx-look snapshots` | Schnappschüsse auflisten |
| `./slaxx-look restore --letzter` | Zustand vor dem letzten `apply` |
| `./slaxx-look restore --schnappschuss NAME` | bestimmten Schnappschuss |
| `./slaxx-look restore` | **kompletter Originalzustand**, Slaxx-Dateien werden entfernt |

Jeder Befehl, der etwas ändert, kennt `--dry-run`.

## Automatik hell/dunkel

Bei jedem `apply` kopiert sich Slaxx Look nach `~/.local/share/slaxx-look/app` und legt
den Befehl `~/.local/bin/slaxx-look` sowie den Menüeintrag an – der Zeitplan läuft also auch, wenn der
Download-Ordner gelöscht wird. Umgeschaltet wird über einen systemd-Benutzer-Timer
(`slaxx-look-auto.timer`, holt verpasste Zeiten nach dem Einschalten nach) und einmal
beim Anmelden. `systemctl --user list-timers slaxx-look-auto.timer` zeigt den nächsten
Termin. `apply --modus dunkel` (oder `hell`) schaltet die Automatik wieder ab,
`restore` entfernt alles.

## Prüfliste Mint 27 / Wayland

Linux Mint 27 (Ubuntu 26.04, Cinnamon mit voll unterstütztem Wayland) ist für
Weihnachten 2026 angekündigt. Nach dem Upgrade bzw. in der Wayland-Sitzung bitte prüfen:

1. `slaxx-look status` – Version, Cinnamon-Version, Sitzung (`wayland`), Hinweise.
2. Obere Leiste: Logo-Menü, App-Name + App-Menü, Uhr „Di. 8. Dez.  07:46“.
3. Dock: schwebt mittig, Hervorhebung bleibt im Dock (Dock-Helfer), Papierkorb rechts.
4. Fenster: Ampelknöpfe links in Nemo, Terminal, Einstellungen, Firefox.
5. Hell/Dunkel: `slaxx-look switch hell` / `switch dunkel`, Zeitplan
   (`systemctl --user list-timers slaxx-look-auto.timer`).
6. Schreibtisch-Symbol „Slaxx OS“ oben rechts, App-Kacheln im Menü/Dock.
7. Bei Problemen: `journalctl --user -b | grep -i -E "slaxx|cinnamon" | tail -50`.

Bekannte Stellen, die sich mit neuen Cinnamon-Versionen ändern können: der Dock-Helfer
(`slaxx-dock@slaxx`, greift in die Fensterliste ein) und die Panel-Klassen im Theme.

## Sicherungen

- **Original** (`~/.local/share/slaxx-look/backup-original`): Zustand vor dem allerersten
  `apply`. Wird nie überschrieben. Die Sicherung aus dem Prototyp 0.1.x gilt weiter.
- **Schnappschüsse** (`~/.local/share/slaxx-look/snapshots`): vor jedem weiteren `apply`,
  die letzten 5 bleiben erhalten.

Gesichert werden der komplette dconf-Zweig `/org/cinnamon/` (Panels, Applets, Themes,
Hintergrund), die Applet-Einstellungen und die Hintergrund-Ordner.

## Themes und Lizenz

Slaxx-Dark und Slaxx-Light sind abgeleitet von **Mint-Y** (Linux Mint,
GPL-3.0-or-later) und stehen damit ebenfalls unter GPL-3.0-or-later
(`COPYRIGHT-Mint-Y` liegt in jedem Theme-Ordner). Geändert wurden Farbpalette,
Akzentfarbe, Fensterknöpfe, Rundungen, obere Leiste und Dock.

Neu bauen (nur nötig, wenn `theme-src/` oder die Farben in `tools/build_themes.py`
geändert werden):

```bash
pip install libsass
git clone --depth 1 https://github.com/linuxmint/mint-themes /tmp/mint-themes
python3 tools/build_themes.py /tmp/mint-themes
```

Eine andere Akzentfarbe (`--accent`) wird beim Übernehmen eingesetzt: mit libsass
durch Neu-Übersetzen der vorbereiteten Quellen in `data/theme-sass/` (alle abgeleiteten
Töne passen), ohne libsass durch direktes Ersetzen der Grundfarbe.

## Aufbau

```
slaxx-look            Startskript
slaxx_look/
  cli.py              Kommandozeile
  detect.py           Mint-/Cinnamon-Version, X11/Wayland, benötigte Programme
  backup.py           Original-Sicherung, Schnappschüsse, Wiederherstellung
  config.py           ~/.config/slaxx-look/config.json (Standardwerte + Prüfung)
  panels.py           obere Leiste + Dock
  modes.py            hell/dunkel: wirksamer Modus, passender Hintergrund, Umschalten
  autoswitch.py       Zeitplan (systemd-Timer, Autostart, installierte Kopie)
  gui.py              Oberfläche (GTK 3)
  fonts.py            Schrift Inter
  desktop.py          Schreibtisch-Symbol „Slaxx OS“
  icons.py            Icon-Theme Slaxx: App-Kacheln, eigene Icons, C64-Dateitypen, Wächter
  themebuild.py       Themes mit anderer Akzentfarbe neu übersetzen (libsass)
  spices.py           Applets installieren, vorbelegen, neu laden
  theme.py            Themes installieren/aktivieren, Akzentfarbe einsetzen
  wallpaper.py        Hintergründe
  runner.py           Befehle/Dateien mit Dry-Run
data/                 Applets, fertige Themes, Theme-Quellen (theme-sass), Logo, Schrift, Hintergründe
theme-src/            Slaxx-Anpassungen (SCSS/CSS), aus denen die Themes gebaut werden
tools/build_themes.py Theme-Bauskript (Mint-Y + Slaxx-Anpassungen)
tools/build_deb.py    Debian-Paket bauen
tests/                Tests ohne echten Desktop:  python3 -m unittest discover -s tests -v
```

## Lizenz

Slaxx Look: GPL-3.0-or-later (siehe `LICENSE`). Themes abgeleitet von Mint-Y
(GPL-3.0-or-later), Schrift Inter (SIL Open Font License 1.1).
