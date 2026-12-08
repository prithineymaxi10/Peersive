"""Plugins: small Python files in <your data folder>/plugins that add data sources, category rules, packs and reactions."""
from __future__ import annotations

import importlib.util
import logging
import threading
import time
import traceback
from collections import defaultdict, deque
from pathlib import Path

from . import categories as cats
from . import config, connect, db, packs

log = logging.getLogger("peersive.plugins")

HOOKS = ("usage", "block", "limit", "focus_start", "focus_end", "idle", "break", "info")
INBOX_EVERY = 20

_lock = threading.RLock()
_plugins: dict[str, "Plugin"] = {}
_hooks: dict[str, list] = defaultdict(list)
_threads: list[threading.Thread] = []
_stop = threading.Event()
_started = False
_log: deque = deque(maxlen=200)


def plugin_dir() -> Path:
    d = config.DATA_DIR / "plugins"
    d.mkdir(parents=True, exist_ok=True)
    return d


class Plugin:
    def __init__(self, name: str, path: Path):
        self.name, self.path = name, path
        self.rules: dict[str, str] = {}
        self.pack_keys: list[str] = []
        self.sources: list[dict] = []
        self.hooks: list[tuple[str, object]] = []
        self.error = ""
        self.title = name
        self.last_poll = ""

    def info(self) -> dict:
        return {"name": self.name, "title": self.title, "file": self.path.name, "rules": len(self.rules), "packs": len(self.pack_keys),
                "sources": [s["name"] for s in self.sources], "hooks": sorted({h for h, _ in self.hooks}), "error": self.error, "last_poll": self.last_poll}


class PluginAPI:
    """What a plugin is handed. Everything here is safe to call from a thread and never raises into Peersive."""

    def __init__(self, plugin: Plugin):
        self._p = plugin

    def log(self, message: str) -> None:
        _log.append({"ts": db.now_iso(), "plugin": self._p.name, "message": str(message)[:300]})

    def set_title(self, title: str) -> None:
        self._p.title = str(title)[:60]

    def on(self, kind: str, fn) -> None:
        if kind not in HOOKS:
            raise ValueError(f"unknown event '{kind}'. Use one of: {', '.join(HOOKS)}")
        self._p.hooks.append((kind, fn))

    def add_category_rules(self, rules: dict) -> None:
        """{"jira.mycompany.com": "Business", "Figma": "Design & Creativity"}: names an app, site or window label and the category it belongs to."""
        for name, cat in (rules or {}).items():
            n, c = cats.norm(str(name)), str(cat).strip()
            if n and c:
                self._p.rules[n] = c

    def add_pack(self, key: str, title: str, keywords: list, description: str = "", icon: str = "tag") -> None:
        """A blocking pack the user can switch on in Blocklist."""
        key = "x_" + "".join(ch for ch in str(key).lower() if ch.isalnum() or ch == "_")[:30]
        kws = [str(k).strip().lower() for k in keywords if len(str(k).strip()) >= 3][:300]
        if not kws:
            raise ValueError("a pack needs at least one keyword of 3 letters or more")
        packs.PACKS[key] = {"title": str(title)[:40], "icon": icon, "description": str(description)[:120], "keywords": kws, "plugin": self._p.name}
        self._p.pack_keys.append(key)

    def add_source(self, fn, every: int = 300, name: str | None = None) -> None:
        """fn() is called every `every` seconds (at least 30) and returns a list of events: {"app", "duration_sec", ...}."""
        self._p.sources.append({"fn": fn, "every": max(30, int(every)), "name": name or fn.__name__, "next": 0.0})


def emit(kind: str, payload: dict) -> None:
    """Tell plugins something happened. Each callback is isolated: an error is recorded on the plugin, never raised."""
    with _lock:
        fns = list(_hooks.get(kind, ()))
    for plugin, fn in fns:
        try:
            fn(dict(payload))
        except Exception:
            plugin.error = traceback.format_exc(limit=2).strip().splitlines()[-1][:200]
            log.warning("plugin %s failed in %s hook", plugin.name, kind, exc_info=True)


def _unload_all() -> None:
    with _lock:
        for p in _plugins.values():
            for k in p.pack_keys:
                packs.PACKS.pop(k, None)
        _plugins.clear()
        _hooks.clear()
        cats.set_plugin_rules({})


def load_all() -> list[dict]:
    """(Re)load every plugin file. A plugin that fails to load is listed with its error and the rest still load."""
    _unload_all()
    if not db.get_setting("plugins_enabled"):
        return []
    rules: dict[str, str] = {}
    for f in sorted(plugin_dir().glob("*.py")):
        if f.name.startswith("_"):
            continue
        plugin = Plugin(f.stem, f)
        try:
            spec = importlib.util.spec_from_file_location(f"peersive_plugin_{f.stem}", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if not hasattr(mod, "register"):
                raise AttributeError("no register(api) function")
            mod.register(PluginAPI(plugin))
            rules.update(plugin.rules)
        except Exception:
            plugin.error = traceback.format_exc(limit=1).strip().splitlines()[-1][:200]
            log.warning("plugin %s did not load: %s", f.name, plugin.error)
        with _lock:
            _plugins[f.stem] = plugin
            if not plugin.error:
                for kind, fn in plugin.hooks:
                    _hooks[kind].append((plugin, fn))
    cats.set_plugin_rules(rules)
    return status()["loaded"]


def status() -> dict:
    with _lock:
        loaded = [p.info() for p in _plugins.values()]
    return {"enabled": bool(db.get_setting("plugins_enabled")), "folder": str(plugin_dir()), "loaded": loaded, "log": list(_log)[-30:]}


def _loop() -> None:
    last_inbox = 0.0
    while not _stop.wait(5):
        if not db.is_unlocked():
            continue
        now = time.time()
        if now - last_inbox >= INBOX_EVERY:
            last_inbox = now
            try:
                connect.import_inbox()
            except Exception:
                log.exception("inbox import failed")
        with _lock:
            plugins = list(_plugins.values())
        for p in plugins:
            if p.error:
                continue
            for src in p.sources:
                if now < src["next"]:
                    continue
                src["next"] = now + src["every"]
                try:
                    events = src["fn"]() or []
                    if events:
                        connect.record_events(list(events), f"plugin:{p.name}"[:60])
                    p.last_poll = db.now_iso()
                except Exception:
                    p.error = traceback.format_exc(limit=1).strip().splitlines()[-1][:200]
                    log.warning("plugin %s source %s failed", p.name, src["name"], exc_info=True)


def start() -> None:
    """Called once after sign-in."""
    global _started
    with _lock:
        if _started:
            return
        _started = True
    _stop.clear()
    load_all()
    t = threading.Thread(target=_loop, name="peersive-plugins", daemon=True)
    t.start()
    _threads.append(t)


def stop() -> None:
    global _started
    _stop.set()
    with _lock:
        _started = False
