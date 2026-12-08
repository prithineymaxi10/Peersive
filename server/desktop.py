"""Desktop behaviour of the packaged program: keep running in the system tray when the window is closed, and optionally start with Windows."""
from __future__ import annotations

import json
import logging
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from . import config

log = logging.getLogger("peersive.desktop")
DEFAULTS = {"keep_running": True, "autostart": False, "autostart_decided": False}
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "Peersive"


def _prefs_path():
    return config.user_data_home() / "launcher.json"


def load_prefs() -> dict:
    prefs = dict(DEFAULTS)
    try:
        data = json.loads(_prefs_path().read_text(encoding="utf-8"))
        for k in DEFAULTS:
            if isinstance(data.get(k), bool):
                prefs[k] = data[k]
    except (OSError, ValueError):
        pass
    return prefs


def save_prefs(**changes) -> dict:
    prefs = load_prefs()
    prefs.update({k: bool(v) for k, v in changes.items() if k in DEFAULTS})
    try:
        _prefs_path().parent.mkdir(parents=True, exist_ok=True)
        _prefs_path().write_text(json.dumps(prefs), encoding="utf-8")
    except OSError as e:
        log.warning("could not save launcher preferences: %s", e)
    return prefs


def autostart_supported() -> bool:
    return sys.platform == "win32"


def autostart_command() -> str:
    if config.FROZEN:
        return f'"{sys.executable}"'
    return f'"{sys.executable}" "{config.ROOT / "launcher.py"}"'


def autostart_enabled() -> bool:
    if not autostart_supported():
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as k:
            return bool(winreg.QueryValueEx(k, RUN_NAME)[0])
    except OSError:
        return False


def set_autostart(on: bool) -> bool:
    """Add or remove the per-user start-up entry (no administrator rights needed). Returns whether it worked."""
    if not autostart_supported():
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        save_prefs(autostart=on, autostart_decided=True)
        return True
    except OSError as e:
        log.warning("could not change start-up entry: %s", e)
        return False


def enable_autostart_once() -> bool:
    """The first time the installed app runs, switch on start-at-sign-in so screen time is counted from the..."""
    if not (autostart_supported() and config.FROZEN) or load_prefs().get("autostart_decided"):
        return False
    if autostart_enabled():
        save_prefs(autostart=True, autostart_decided=True)
        return False
    return set_autostart(True)


def open_folder(path) -> bool:
    """Show a folder in the file manager (Explorer, Finder, or whatever the desktop uses)."""
    import os
    import subprocess
    try:
        if sys.platform == "win32":
            os.startfile(str(path))                                        # noqa: S606  (Windows only)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return True
    except Exception as e:
        log.warning("could not open %s: %s", path, e)
        return False


def data_folder() -> Path:
    """The folder to delete to remove everything Peersive stored (the packaged program keeps it per user, outside the program)."""
    return config.user_data_home() if config.FROZEN else config.DATA_DIR


def locations() -> dict:
    """Where Peersive keeps things, for Settings and the tray menu."""
    return {"data": str(data_folder()), "program": str(Path(sys.executable).parent if config.FROZEN else config.ROOT), "installed": bool(config.FROZEN)}


class Lifecycle:
    """What happens when the window is closed: hide it and keep running (tray), or quit."""

    def __init__(self, hide: Callable[[], None], show: Callable[[], None], destroy: Callable[[], None], tray=None, prefs: Callable[[], dict] = load_prefs):
        self.hide, self.show, self.destroy, self.tray, self.prefs = hide, show, destroy, tray, prefs
        self.quitting = False
        self._told = False

    def on_closing(self) -> bool:
        """For the window's "closing" event: True lets it close (and the program quit), False cancels the close because we only hid it."""
        if self.quitting or self.tray is None or not self.prefs().get("keep_running", True):
            return True
        try:
            self.hide()
        except Exception as e:
            log.warning("could not hide the window (%s); quitting instead", e)
            return True
        if not self._told:
            self._told = True
            self.tray.notify("Peersive is still running in the background, tracking and blocking as before. Use this icon to open or quit it.")
        return False

    def quit(self) -> None:
        self.quitting = True
        if self.tray:
            self.tray.stop()
        try:
            self.destroy()
        except Exception:
            pass


def tray_available() -> bool:
    if sys.platform == "darwin":
        return False
    try:
        import PIL  # noqa: F401
        import pystray  # noqa: F401
        return True
    except Exception:
        return False


def _icon_image():
    from PIL import Image, ImageDraw
    path = config.ROOT / "packaging" / "peersive.png"
    try:
        return Image.open(path).convert("RGBA").resize((64, 64))
    except Exception:
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        ImageDraw.Draw(img).ellipse((4, 4, 60, 60), fill=(91, 108, 255, 255))
        return img


class Tray:
    """A system-tray icon: Open, two switches, Quit. Runs on its own thread."""

    def __init__(self, on_open: Callable[[], None], on_quit: Callable[[], None]):
        import pystray
        self._on_open, self._on_quit = on_open, on_quit
        Item = pystray.MenuItem
        items = [
            Item("Open Peersive", lambda *_: self._on_open(), default=True),
            Item("Open data folder", lambda *_: open_folder(data_folder())),
            Item("Keep running when the window is closed", self._toggle_keep, checked=lambda _i: load_prefs()["keep_running"]),
        ]
        if autostart_supported():
            items.append(Item("Start with Windows", self._toggle_autostart, checked=lambda _i: autostart_enabled()))
        items.append(Item("Quit Peersive (stops tracking)", lambda *_: self._on_quit()))
        self.icon = pystray.Icon("Peersive", _icon_image(), "Peersive: tracking and blocking", pystray.Menu(*items))

    @staticmethod
    def _toggle_keep(*_):
        save_prefs(keep_running=not load_prefs()["keep_running"])

    @staticmethod
    def _toggle_autostart(*_):
        set_autostart(not autostart_enabled())

    def start(self, wait: float = 5.0) -> None:
        """Show the icon on a thread of its own (works on Windows and Linux; some Linux backends have no run_detached)."""
        ready, failed = threading.Event(), []

        def setup(icon) -> None:
            icon.visible = True
            ready.set()

        def run() -> None:
            try:
                self.icon.run(setup)
            except Exception as e:
                failed.append(e)
        threading.Thread(target=run, name="peersive-tray", daemon=True).start()
        end = time.time() + wait
        while time.time() < end and not ready.is_set() and not failed:
            time.sleep(0.05)
        if not ready.is_set():
            raise RuntimeError(f"the tray icon did not start ({failed[0] if failed else 'timed out'})")

    def notify(self, message: str) -> None:
        try:
            self.icon.notify(message, "Peersive")
        except Exception:
            pass

    def stop(self) -> None:
        try:
            self.icon.stop()
        except Exception:
            pass
