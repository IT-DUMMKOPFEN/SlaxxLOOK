"""Alle Pfade an einer Stelle. HOME wird bei jedem Zugriff neu gelesen (für Tests)."""
import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent


SYSTEM_LIB = Path("/usr/lib/slaxx-look")


def is_system_install() -> bool:
    """True, wenn Slaxx Look aus dem .deb-Paket läuft (/usr/lib/slaxx-look)."""
    try:
        return PACKAGE_DIR.resolve().parent == SYSTEM_LIB
    except OSError:
        return False


def data_dir() -> Path:
    """Mitgelieferte Daten: im Quellbaum ../data, im .deb /usr/share/slaxx-look."""
    env = os.environ.get("SLAXX_LOOK_DATA")
    if env:
        return Path(env)
    local = PACKAGE_DIR.parent / "data"
    if local.is_dir():
        return local
    return Path("/usr/share/slaxx-look")


def home() -> Path:
    return Path(os.path.expanduser("~"))


def state_dir() -> Path:
    return home() / ".local/share/slaxx-look"


def backup_original() -> Path:
    return state_dir() / "backup-original"


def snapshots_dir() -> Path:
    return state_dir() / "snapshots"


def config_file() -> Path:
    return home() / ".config/slaxx-look/config.json"


def themes_dir() -> Path:
    return home() / ".themes"


def applets_dir() -> Path:
    return home() / ".local/share/cinnamon/applets"


def spices_dir() -> Path:
    return home() / ".config/cinnamon/spices"


def wallpapers_dir() -> Path:
    return home() / ".local/share/backgrounds/slaxx"


def bg_user_folders() -> Path:
    return home() / ".config/cinnamon/backgrounds/user-folders.lst"


def logo_file() -> Path:
    return state_dir() / "slaxx-logo.svg"


SYSTEM_APPLETS = Path(os.environ.get("SLAXX_SYSTEM_APPLETS", "/usr/share/cinnamon/applets"))
SYSTEM_CINNAMON_CSS = Path("/usr/share/cinnamon/theme/cinnamon.css")
