"""Ausführen von Befehlen und Dateiänderungen – mit Dry-Run und Protokoll."""
import shutil
import subprocess
from pathlib import Path


class Runner:
    def __init__(self, dry_run=False, verbose=True):
        self.dry = dry_run
        self.verbose = verbose

    # ---- Ausgabe
    def say(self, msg):
        if self.verbose:
            print(f"  {msg}")

    def _dry(self, msg):
        self.say(f"[dry-run] {msg}")

    # ---- Befehle
    def run(self, cmd, stdin=None, check=True):
        if self.dry:
            self._dry(" ".join(cmd) + (" < (Daten)" if stdin else ""))
            return ""
        try:
            res = subprocess.run(cmd, input=stdin, capture_output=True, text=True)
        except FileNotFoundError:
            if check:
                raise RuntimeError(f"Programm nicht gefunden: {cmd[0]}")
            return ""
        if check and res.returncode != 0:
            raise RuntimeError(f"Befehl fehlgeschlagen: {' '.join(cmd)}\n{res.stderr.strip()}")
        return res.stdout

    @staticmethod
    def read(cmd):
        """Nur lesen – läuft auch im Dry-Run."""
        try:
            return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
        except FileNotFoundError:
            return ""

    # ---- gsettings
    def gset(self, schema, key, value):
        self.run(["gsettings", "set", schema, key, value])

    @staticmethod
    def gkey_exists(schema, key) -> bool:
        try:
            return subprocess.run(["gsettings", "range", schema, key],
                                  capture_output=True).returncode == 0
        except FileNotFoundError:
            return False

    def gset_optional(self, schema, key, value):
        """Setzt nur, wenn Schema und Schlüssel auf diesem System existieren."""
        if self.gkey_exists(schema, key):
            self.gset(schema, key, value)

    def gget(self, schema, key):
        v = self.read(["gsettings", "get", schema, key])
        if len(v) >= 2 and v[0] == v[-1] == "'":
            v = v[1:-1]
        return v

    # ---- Dateien
    def write_text(self, path: Path, content: str):
        if self.dry:
            self._dry(f"schreibe {path}")
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def write_bytes(self, path: Path, content: bytes):
        if self.dry:
            self._dry(f"schreibe {path}")
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def copytree(self, src: Path, dst: Path):
        if self.dry:
            self._dry(f"kopiere {src} -> {dst}")
            return
        if dst.exists():
            shutil.rmtree(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst)

    def remove(self, path: Path):
        if not path.exists():
            return
        if self.dry:
            self._dry(f"entferne {path}")
            return
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()


# GVariant-Literale
def gv_str(s: str) -> str:
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


def gv_strv(items) -> str:
    return "[" + ", ".join(gv_str(i) for i in items) + "]"
