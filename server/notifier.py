"""Notifications: an on-screen popup (like the original blocker), a native system notification, or both."""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
from pathlib import Path

from . import db

log = logging.getLogger("peersive.notify")
HOST_SCRIPT = Path(__file__).with_name("popup_host.py")
STYLES = ("popup", "system", "both")

history: list[dict] = []


def _resolve_image(path: str) -> str:
    """Trigger images are stored as /uploads/<name>; the popup process needs the file on disk."""
    if not path:
        return ""
    if path.startswith("/uploads/"):
        from . import auth
        return auth.plain_upload_path(os.path.basename(path))
    return path if os.path.exists(path) else ""


class PopupHost:
    """Owns the popup helper process; restarts it if it dies, and reports whether popups can work at all."""

    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None
        self.state = "idle"
        self.reason = ""
        self._pending: list[dict] = []
        self._lock = threading.Lock()

    def _spawn(self) -> None:
        flags = 0x08000000 if sys.platform == "win32" else 0
        self.proc = subprocess.Popen(([sys.executable, "--popup-host"] if getattr(sys, "frozen", False) else [sys.executable, str(HOST_SCRIPT)]), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, creationflags=flags)
        self.state, self.reason = "starting", ""
        threading.Thread(target=self._watch, args=(self.proc,), daemon=True).start()

    def _watch(self, proc: subprocess.Popen) -> None:
        for line in proc.stdout or []:
            line = line.strip()
            if line == "ready":
                self.state = "ready"
                with self._lock:
                    self._pending.clear()
            elif line.startswith("error:"):
                self.state, self.reason = "unavailable", line[6:].strip()
                log.info("popups unavailable: %s", self.reason)
        if self.state == "starting":
            self.state, self.reason = "unavailable", self.reason or "the popup helper stopped"
        if self.state == "unavailable":
            with self._lock:
                items, self._pending = self._pending, []
            for it in items:
                system_notify(it["title"], it.get("message", ""))

    def send(self, item: dict) -> bool:
        """True if the popup helper accepted it (or may still show it); False means 'use the system notification'."""
        with self._lock:
            if self.state == "unavailable":
                return False
            try:
                if self.proc is None or self.proc.poll() is not None:
                    if self.state == "ready":
                        self.state = "idle"
                    self._spawn()
                if self.state == "starting":
                    self._pending.append(item)
                self.proc.stdin.write(json.dumps(item) + "\n")
                self.proc.stdin.flush()
                return True
            except Exception as exc:
                self.state, self.reason = "unavailable", str(exc)
                return False

    def stop(self) -> None:
        try:
            if self.proc and self.proc.stdin:
                self.proc.stdin.close()
        except Exception:
            pass


host = PopupHost()


def system_notify(title: str, message: str) -> None:
    """Native notification. Best effort, never raises."""
    try:
        from . import osdep
        osdep.native_notify(title, message)
    except Exception as exc:  # pragma: no cover
        log.debug("system notify failed: %s", exc)


def style() -> str:
    s = str(db.get_setting("notify_style", "popup") or "popup")
    return s if s in STYLES else "popup"


def notify(title: str, message: str = "", *, tone: str = "info", sub: str = "", image: str = "", seconds: int = 0,
           duration: int | None = None) -> dict:
    """Show a notification in the user's chosen style. Returns what was done, e.g. {"popup": True, "system": False}."""
    item = {"title": title, "message": message, "tone": tone, "sub": sub, "image": _resolve_image(image),
            "seconds": int(seconds or 0)}
    if duration:
        item["duration"] = int(duration)
    how = {"popup": False, "system": False}
    history.append({**item, "ts": db.now_iso()})
    del history[:-20]
    from . import osdep
    if osdep.SIMULATE and not os.environ.get("PEERSIVE_POPUP_TEST"):
        log.info("[notify] %s - %s", title, message)
        return how
    st = style()
    try:
        if st in ("popup", "both"):
            how["popup"] = host.send(item)
        if st in ("system", "both") or (st == "popup" and not how["popup"]):
            system_notify(title, message)
            how["system"] = True
    except Exception as exc:  # pragma: no cover
        log.debug("notify failed: %s", exc)
    return how


def status() -> dict:
    """Can popups work on this machine? Starts the helper if nobody has yet, and waits briefly for its answer."""
    import time
    if host.state == "idle":
        try:
            with host._lock:
                host._spawn()
        except Exception as exc:
            host.state, host.reason = "unavailable", str(exc)
    for _ in range(20):
        if host.state != "starting":
            break
        time.sleep(0.1)
    return {"popup": host.state in ("ready", "starting"), "reason": host.reason, "style": style()}
