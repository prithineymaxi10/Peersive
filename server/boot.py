"""Everything that needs the database starts here, once, the moment someone signs in (not before: until then the data cannot be read)."""
from __future__ import annotations

import logging
import threading

from . import auth, categories, db

log = logging.getLogger("peersive.boot")
_lock = threading.Lock()
_started = False
options = {"demo": False}


def start_services() -> None:
    global _started
    with _lock:
        if _started:
            return
        _started = True
    from . import demo
    from .focus import focus
    from .tracker import tracker
    db.init_db()
    categories.reload_custom()
    if not db.one("SELECT 1 x FROM goals LIMIT 1"):
        for period, title, metric, direction, minutes in [
            ("week", "Deep work", "focus", "min", 600),
            ("week", "Distraction budget", "distracting", "max", 420),
        ]:
            db.run("INSERT INTO goals(period,title,metric,direction,target_minutes,created_at) VALUES(?,?,?,?,?,?)",
                   (period, title, metric, direction, minutes, db.now_iso()))
    if options["demo"] and not demo.has_demo() and not db.one("SELECT 1 x FROM usage LIMIT 1"):
        demo.seed_demo()
    focus.restore()
    tracker.start()
    from . import plugin_host
    plugin_host.start()
    log.info("Signed in: tracking started")


def start_background() -> None:
    """Begin watching the front window now, before anyone signs in, so closing or restarting the app never leaves a gap."""
    from .tracker import tracker
    tracker.start_background()


def stop_services() -> None:
    from .tracker import tracker
    tracker.stop()
    from . import plugin_host
    plugin_host.stop()


auth.on_unlock(start_services)
