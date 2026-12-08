"""Start Peersive when you sign in to your computer: a Run entry on Windows, a LaunchAgent on macOS, an autostart .desktop file on Linux."""
from __future__ import annotations

import logging
import os
import plistlib
import shlex
import sys
from pathlib import Path

from . import config

log = logging.getLogger("peersive.autostart")
LABEL = "app.peersive.Peersive"


def command() -> list[str]:
    """How to start Peersive again: the packaged program, or launcher.py with this Python when running from source."""
    if config.FROZEN:
        return [sys.executable, "--start-minimized"]
    return [sys.executable, str(config.ROOT / "launcher.py"), "--start-minimized"]


def _plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def _desktop_path() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / "peersive.desktop"


def desktop_entry(cmd: list[str]) -> str:
    return ("[Desktop Entry]\nType=Application\nName=Peersive\nComment=Screen time and distraction blocker\n"
            f"Exec={' '.join(shlex.quote(c) for c in cmd)}\nIcon=peersive\nTerminal=false\nX-GNOME-Autostart-enabled=true\n")


def launch_agent(cmd: list[str]) -> bytes:
    return plistlib.dumps({"Label": LABEL, "ProgramArguments": cmd, "RunAtLoad": True, "KeepAlive": False, "ProcessType": "Interactive"})


def is_enabled() -> bool:
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                winreg.QueryValueEx(k, "Peersive")
                return True
        if sys.platform == "darwin":
            return _plist_path().exists()
        return _desktop_path().exists()
    except OSError:
        return False


def set_enabled(on: bool) -> bool:
    """Turn start-at-sign-in on or off. Returns True when the change was made."""
    try:
        cmd = command()
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as k:
                if on:
                    winreg.SetValueEx(k, "Peersive", 0, winreg.REG_SZ, " ".join(f'"{c}"' for c in cmd))
                else:
                    try:
                        winreg.DeleteValue(k, "Peersive")
                    except FileNotFoundError:
                        pass
        elif sys.platform == "darwin":
            p = _plist_path()
            if on:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(launch_agent(cmd))
            else:
                p.unlink(missing_ok=True)
        else:
            p = _desktop_path()
            if on:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(desktop_entry(cmd), encoding="utf-8")
            else:
                p.unlink(missing_ok=True)
        return True
    except Exception as exc:
        log.warning("could not change start-at-sign-in: %s", exc)
        return False
