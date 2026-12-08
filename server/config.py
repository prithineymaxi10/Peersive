"""Paths and constants for Peersive."""
import os
import sys
from pathlib import Path

VERSION = "2.9.5"

FROZEN = bool(getattr(sys, "frozen", False))
ROOT = Path(getattr(sys, "_MEIPASS", None) or Path(__file__).resolve().parent.parent) if FROZEN else Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
CATEGORY_CSV = ROOT / "data" / "categories.csv"


def user_data_home() -> Path:
    """Where the packaged program keeps your data."""
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "Peersive"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Peersive"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "Peersive"


DATA_DIR = Path(os.environ.get("PEERSIVE_DATA") or (user_data_home() / "data" if FROZEN else ROOT / "userdata"))
EXTENSION_DIR = (user_data_home() / "browser-bridge") if FROZEN else (ROOT / "browser-bridge")
DB_PATH = DATA_DIR / "peersive.db"
UPLOAD_DIR = DATA_DIR / "uploads"

LAN_FLAG = user_data_home() / "lan.flag"


def lan_enabled() -> bool:
    return LAN_FLAG.exists()


def set_lan(on: bool) -> None:
    LAN_FLAG.parent.mkdir(parents=True, exist_ok=True)
    if on:
        LAN_FLAG.write_text("on", encoding="utf-8")
    else:
        LAN_FLAG.unlink(missing_ok=True)


HOST = os.environ.get("PEERSIVE_HOST") or ("0.0.0.0" if lan_enabled() else "127.0.0.1")
PORT = int(os.environ.get("PEERSIVE_PORT", "5000"))

TICK_SECONDS = 1.0
FLUSH_SECONDS = 10
BLOCK_DEBOUNCE_SECONDS = 5

ALLOWED_IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp"}


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
