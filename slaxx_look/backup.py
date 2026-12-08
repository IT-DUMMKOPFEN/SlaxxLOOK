"""Sicherung und Wiederherstellung.

- backup-original/: Zustand vor dem allerersten apply. Wird nie überschrieben.
- snapshots/<zeit>/: Zustand vor jedem weiteren apply (die letzten 5 bleiben).

Gesichert wird der komplette dconf-Zweig /org/cinnamon/ (Panels, Applets, Themes,
Hintergrund, Fensterknöpfe …), dazu die Applet-Einstellungen und die Liste der
Hintergrund-Ordner.
"""
import json
import shutil
import tarfile
import time
from pathlib import Path

from . import VERSION, paths
from .runner import Runner

DCONF_ROOTS = [
    "/org/cinnamon/",
    "/org/gnome/desktop/interface/",
    "/org/gnome/desktop/wm/preferences/",
    "/org/x/apps/portal/",
    "/org/nemo/desktop/",
]
KEEP_SNAPSHOTS = 5
OUR_ID_RANGE = range(5101, 5200)   # Instanz-IDs unserer Applets


def _dump_name(root):
    return root.strip("/").replace("/", "-") + ".dconf"


def _create(r: Runner, target: Path, extra: dict):
    if r.dry:
        r.say(f"[dry-run] Sicherung nach {target}")
        return
    if target.exists():            # Reste eines abgebrochenen Versuchs
        shutil.rmtree(target)
    target.mkdir(parents=True)
    try:
        _dump_roots(r, target, DCONF_ROOTS)
    except RuntimeError:
        shutil.rmtree(target)
        raise
    if paths.spices_dir().exists():
        with tarfile.open(target / "spices.tar.gz", "w:gz") as tar:
            tar.add(paths.spices_dir(), arcname="spices")
    if paths.bg_user_folders().exists():
        shutil.copy2(paths.bg_user_folders(), target / "user-folders.lst")
    state = {"created": time.strftime("%Y-%m-%d %H:%M:%S"), "version": VERSION, **extra}
    (target / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")


def _dump_roots(r: Runner, target: Path, roots):
    for root in roots:
        dump = r.read(["dconf", "dump", root])
        if not dump and root == DCONF_ROOTS[0]:
            raise RuntimeError("dconf dump lieferte nichts – ist dconf-cli installiert?")
        # leere Zweige auch sichern: dann bedeutet Wiederherstellen "alles auf Standard"
        (target / _dump_name(root)).write_text((dump + "\n") if dump else "", encoding="utf-8")


def _supplement_original(r: Runner):
    """Ältere Original-Sicherungen (Prototyp/0.2) kennen nur /org/cinnamon/. Die übrigen
    Zweige wurden bis jetzt nie verändert – also jetzt nachträglich sichern."""
    missing = [root for root in DCONF_ROOTS
               if not (paths.backup_original() / _dump_name(root)).exists()]
    if missing:
        r.say("Ergänze Original-Sicherung um: " + ", ".join(missing))
        if not r.dry:
            _dump_roots(r, paths.backup_original(), missing)


def read_state(target: Path = None) -> dict:
    f = (target or paths.backup_original()) / "state.json"
    return json.loads(f.read_text()) if f.exists() else {}


def has_original() -> bool:
    return (paths.backup_original() / "state.json").exists()


def before_apply(r: Runner, current_theme: str) -> dict:
    """Original sichern (einmalig) bzw. Schnappschuss anlegen. Gibt den Original-Zustand zurück."""
    if not has_original():
        r.say(f"Sichere Originalzustand nach {paths.backup_original()}")
        _create(r, paths.backup_original(), {"cinnamon_theme": current_theme})
        return {"cinnamon_theme": current_theme}
    _supplement_original(r)
    snap = paths.snapshots_dir() / time.strftime("%Y%m%d-%H%M%S")
    r.say(f"Schnappschuss vor dieser Änderung: {snap.name}")
    _create(r, snap, {"cinnamon_theme": current_theme})
    if not r.dry:
        snaps = list_snapshots()
        for old in snaps[:-KEEP_SNAPSHOTS]:
            shutil.rmtree(old)
    return read_state()


def list_snapshots():
    d = paths.snapshots_dir()
    return sorted(p for p in d.iterdir() if (p / "state.json").exists()) if d.exists() else []


def restore(r: Runner, source: Path, remove_ours: bool):
    """Stellt einen gesicherten Zustand wieder her."""
    if not (source / _dump_name(DCONF_ROOTS[0])).exists():
        raise RuntimeError(f"Sicherung unvollständig: {source} enthält keine Cinnamon-Einstellungen.")
    for root in DCONF_ROOTS:
        dump = source / _dump_name(root)
        if not dump.exists():
            r.say(f"Hinweis: {root} ist in dieser Sicherung nicht enthalten – bleibt unverändert.")
            continue
        r.run(["dconf", "reset", "-f", root])
        content = dump.read_text(encoding="utf-8")
        if content.strip():
            r.run(["dconf", "load", root], stdin=content)

    # Applet-Einstellungen: Originaldateien zurück, unsere Instanzen weg
    tarball = source / "spices.tar.gz"
    if remove_ours and paths.spices_dir().exists():
        for f in paths.spices_dir().glob("*/*.json"):
            if f.stem.isdigit() and int(f.stem) in OUR_ID_RANGE:
                r.remove(f)
    if tarball.exists() and not r.dry:
        with tarfile.open(tarball) as tar:
            members = [m for m in tar.getmembers()
                       if m.isfile() and m.name.startswith("spices/") and ".." not in m.name]
            for m in members:
                dest = paths.spices_dir().parent / m.name
                if not dest.exists():         # nur Fehlendes zurückholen, nichts überschreiben
                    if hasattr(tarfile, "data_filter"):
                        tar.extract(m, paths.spices_dir().parent, filter="data")
                    else:
                        tar.extract(m, paths.spices_dir().parent)

    uf = source / "user-folders.lst"
    if uf.exists():
        if not r.dry:
            paths.bg_user_folders().parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(uf, paths.bg_user_folders())
    elif remove_ours and paths.bg_user_folders().exists() and not r.dry:
        keep = [l for l in paths.bg_user_folders().read_text().splitlines()
                if l.strip() != str(paths.wallpapers_dir())]
        paths.bg_user_folders().write_text("\n".join(keep) + ("\n" if keep else ""))


def forget_all(r: Runner):
    """Nach vollständiger Wiederherstellung: Sicherungen entfernen."""
    r.remove(paths.backup_original())
    r.remove(paths.snapshots_dir())
