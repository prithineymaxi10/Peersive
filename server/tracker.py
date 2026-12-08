"""Background tracker: samples the active window once a second and stores contiguous segments."""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime

from . import breaks, config, db, forest, hydration, idle, osdep
from . import categories as cats
from . import spool
from .context import ActiveContext, build_context, display_name, infer_site, is_browser_exe
from .enforce import enforcer
from .focus import focus
from .state import bridge, bus

log = logging.getLogger("peersive.tracker")
ISO = db.ISO
SPOOL_EVERY = 30
PENDING_MAX = 20000


class Tracker:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.paused = False
        self.ctx: ActiveContext | None = None
        self.state = "starting"
        self.idle_sec = 0.0
        self._seg: dict | None = None
        self._seg_key: tuple | None = None
        self._flushed_dur = 0
        self._last_wellbeing = 0.0
        self._last_tick = time.time()
        self._last_flush = time.time()
        self._run_key: tuple | None = None
        self._run_start = time.time()
        self._active_run = 0.0
        self._today_base = 0
        self._today_prod = self._today_dist = 0
        self._pending: list[dict] = []
        self._pseg: dict | None = None

    def start_background(self) -> None:
        """Start watching the front window at once."""
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="peersive-tracker", daemon=True)
        self._thread.start()

    def start(self) -> None:
        """Called once the data is unlocked."""
        from . import auth
        spool.ensure_key(auth.data_key())
        self._refresh_today()
        enforcer.refresh_limits()
        self.drain_pending()
        self.start_background()

    def stop(self) -> None:
        self._stop.set()
        self.flush(close=True)

    def pause(self) -> None:
        self.paused = True
        self.flush(close=True)
        db.log_event("info", {"message": "Tracking paused"})

    def resume(self) -> None:
        self.paused = False
        db.log_event("info", {"message": "Tracking resumed"})

    def _loop(self) -> None:
        while not self._stop.is_set():
            t0 = time.time()
            try:
                self.tick()
            except Exception:
                log.exception("tick failed")
            self._stop.wait(max(0.05, config.TICK_SECONDS - (time.time() - t0)))

    def tick(self) -> None:
        now_t = time.time()
        dt = min(now_t - self._last_tick, 5.0)
        self._last_tick = now_t
        now = datetime.now()
        if not db.is_unlocked():
            self._tick_signed_out(dt, now)
            return
        if self._pending or self._pseg:
            self.drain_pending()
        settings = db.get_settings()

        done = focus.tick()
        if done:
            msg = f"{done['minutes']} min session complete. Nice work."
            if settings.get("desktop_notifications", True):
                osdep.desktop_notify("Focus session complete", msg, tone="good")
            bus.publish({"type": "toast", "tone": "good", "title": "Focus session complete", "message": msg})

        fg = osdep.foreground()
        self.idle_sec = osdep.idle_seconds()
        tab = bridge.fresh()
        ctx = build_context(*fg, bridge=tab) if fg else None
        self.ctx = ctx

        if ctx is not None:
            enforcer.check(ctx)

        try:
            is_idle = idle.monitor.update(self.idle_sec, settings, bool(focus.status().get("active")))
        except Exception:
            log.exception("idle update failed")
            is_idle = False

        if self.paused or not settings.get("tracking_enabled", True):
            self.state = "paused"
            self._close_segment()
        elif ctx is None:
            self.state = "blind"
            self._close_segment()
        elif is_idle:
            self.state = "idle"
            self._close_segment()
        else:
            self.state = "tracking"
            self._record(ctx, dt, now, settings)

        self._housekeeping(settings, dt)
        if now_t - self._last_wellbeing >= 60:
            self._last_wellbeing = now_t
            try:
                hydration.maybe_remind()
                breaks.maybe_nudge()
                forest.sync()
            except Exception:
                log.exception("wellbeing sync failed")

        if now_t - self._last_flush >= config.FLUSH_SECONDS:
            self.flush()

    def _tick_signed_out(self, dt: float, now: datetime) -> None:
        """The data is still locked (the app was started at sign-in or restarted): keep counting, in memory only."""
        fg = osdep.foreground()
        self.idle_sec = osdep.idle_seconds()
        self.ctx = None
        threshold = int(db.DEFAULT_SETTINGS.get("idle_pause_minutes") or 0) * 60
        with self._lock:
            if fg is None or (threshold and self.idle_sec >= threshold):
                self.state = "blind" if fg is None else "idle"
                self._close_pending_segment()
                return
            exe, title = fg
            display = display_name(exe, title)
            site = infer_site(title)[0] if is_browser_exe(exe) else ""
            key = (exe, display, site, now.strftime("%Y%m%d%H"))
            if self._pseg is None or self._pseg["key"] != key:
                self._close_pending_segment()
                self._pseg = {"key": key, "ts": now.strftime(ISO), "end": now.strftime(ISO), "dur": 0.0,
                              "exe": exe, "display": display, "website": site}
            self._pseg["dur"] += dt
            self._pseg["end"] = now.strftime(ISO)
            self.state = "signed_out"
            if self._pseg["dur"] >= SPOOL_EVERY:
                self._close_pending_segment()

    def _close_pending_segment(self) -> None:
        seg, self._pseg = self._pseg, None
        if seg and seg["dur"] >= 1:
            rec = {k: v for k, v in seg.items() if k != "key"}
            if spool.available() and spool.append(rec):
                return
            self._pending.append(seg)
            del self._pending[:-PENDING_MAX]

    def pending_seconds(self) -> int:
        with self._lock:
            return int(sum(s["dur"] for s in self._pending) + (self._pseg["dur"] if self._pseg else 0))

    def drain_pending(self) -> int:
        """File the time counted before sign-in. Honours 'tracking off'. Returns the seconds saved."""
        if not db.is_unlocked():
            return 0
        from . import auth
        with self._lock:
            self._close_pending_segment()
            items, self._pending = self._pending, []
        sealed, sealed_files = spool.read_all(auth.data_key())
        items += sealed
        if not items:
            return 0
        if not db.get_settings().get("tracking_enabled", True):
            spool.discard(sealed_files)
            return 0
        saved = 0
        try:
            with db.conn() as c:
                for s in items:
                    dur = int(round(s["dur"]))
                    if dur <= 0:
                        continue
                    cat = cats.category_for(s["display"], s["exe"], s["website"])
                    c.execute("INSERT INTO usage(ts,end_ts,app_exe,app_display,activity,website,category,is_website,duration_sec) VALUES(?,?,?,?,?,?,?,?,?)",
                              (s["ts"], s["end"], s["exe"], s["display"], "", s["website"], cat, 1 if s["website"] else 0, dur))
                    saved += dur
        except Exception:
            log.exception("could not file the time counted before sign-in")
            with self._lock:
                self._pending = [i for i in items if i not in sealed] + self._pending
            return 0
        spool.discard(sealed_files)
        if saved >= 60:
            mins = max(1, round(saved / 60))
            msg = f"Peersive counted {mins} min of activity while you were signed out and added it to today."
            db.log_event("info", {"message": msg})
            bus.publish({"type": "toast", "tone": "info", "title": "Nothing was missed", "message": msg})
        self._refresh_today()
        return saved

    def _record(self, ctx: ActiveContext, dt: float, now: datetime, settings: dict) -> None:
        store_titles = settings.get("store_titles", True)
        activity = (ctx.title if store_titles else "") or ""
        if ctx.search_query and not store_titles:
            activity = ""
        key = (ctx.app_exe, ctx.app_display, activity, ctx.website, ctx.category, now.strftime("%Y%m%d%H"))
        with self._lock:
            if key != self._seg_key:
                self._close_segment()
                self._seg_key = key
                self._seg = {"id": None, "ts": now.strftime(ISO), "end": now.strftime(ISO), "dur": 0.0,
                             "exe": ctx.app_exe, "display": ctx.app_display, "activity": activity[:300],
                             "website": ctx.website, "category": ctx.category}
                self._flushed_dur = 0
            self._seg["dur"] += dt
            self._seg["end"] = now.strftime(ISO)

        run_key = (ctx.app_display, ctx.website)
        if run_key != self._run_key:
            self._run_key, self._run_start = run_key, time.time()

    def _close_segment(self) -> None:
        with self._lock:
            if self._seg is not None:
                self._write_segment(self._seg)
            self._seg = self._seg_key = None
            self._flushed_dur = 0

    def _write_segment(self, seg: dict) -> None:
        dur = int(round(seg["dur"]))
        if dur <= 0:
            return
        with db.conn() as c:
            if seg["id"] is None:
                cur = c.execute(
                    "INSERT INTO usage(ts,end_ts,app_exe,app_display,activity,website,category,is_website,duration_sec) VALUES(?,?,?,?,?,?,?,?,?)",
                    (seg["ts"], seg["end"], seg["exe"], seg["display"], seg["activity"], seg["website"], seg["category"],
                     1 if seg["website"] else 0, dur))
                seg["id"] = cur.lastrowid
            else:
                c.execute("UPDATE usage SET end_ts=?, duration_sec=? WHERE id=?", (seg["end"], dur, seg["id"]))
        delta = dur - self._flushed_dur
        if delta > 0 and seg["ts"][:10] == datetime.now().strftime("%Y-%m-%d"):
            self._today_base += delta
            cls = db.category_class(seg["category"])
            if cls == "productive":
                self._today_prod += delta
            elif cls == "distracting":
                self._today_dist += delta
        self._flushed_dur = dur

    def flush(self, close: bool = False) -> None:
        if not db.is_unlocked():
            with self._lock:
                self._close_pending_segment()
            return
        with self._lock:
            if close:
                self._close_segment()
            elif self._seg is not None:
                self._write_segment(self._seg)
        self._last_flush = time.time()
        self._refresh_today()
        enforcer.refresh_limits()

    def _refresh_today(self) -> None:
        start = datetime.now().strftime("%Y-%m-%dT00:00:00")
        rows = db.rows("SELECT category, SUM(duration_sec) s FROM usage WHERE ts>=? GROUP BY category", (start,))
        total = prod = dist = 0
        for r in rows:
            s = int(r["s"] or 0)
            total += s
            cls = db.category_class(r["category"])
            prod += s if cls == "productive" else 0
            dist += s if cls == "distracting" else 0
        self._today_base, self._today_prod, self._today_dist = total, prod, dist

    def _housekeeping(self, settings: dict, dt: float) -> None:
        notify = settings.get("desktop_notifications", True)
        interval = int(settings.get("break_interval_minutes") or 0) * 60
        if self.state == "tracking" and self.idle_sec < 120:
            self._active_run += dt
        elif self.idle_sec >= 120 or self.state != "tracking":
            self._active_run = 0.0
        if interval and self._active_run >= interval and not settings.get("smart_breaks", True):
            self._active_run = 0.0
            mins = interval // 60
            db.log_event("break", {"minutes": mins})
            if notify:
                osdep.desktop_notify("Time for a break", f"You've been at it for {mins} minutes. Stand up, stretch, look far away.")
            bus.publish({"type": "toast", "tone": "info", "title": "Time for a break",
                         "message": f"{mins} minutes of continuous use. Stand up and stretch."})

    def live(self) -> dict:
        ctx = self.ctx
        with self._lock:
            open_extra = int(round(self._seg["dur"])) - self._flushed_dur if self._seg else 0
        today = self._today_base + max(0, open_extra)
        cls = db.category_class(ctx.category) if ctx else "neutral"
        return {
            "state": self.state,
            "paused": self.paused,
            "idle_sec": int(self.idle_sec),
            "idle": idle.monitor.snapshot(),
            "app": ctx.app_display if ctx else "",
            "exe": ctx.app_exe if ctx else "",
            "title": (ctx.title if ctx else "") or "",
            "website": ctx.website if ctx else "",
            "category": ctx.category if ctx else "",
            "class": cls,
            "run_sec": int(time.time() - self._run_start) if self.state == "tracking" else 0,
            "today_sec": today,
            "today_productive_sec": self._today_prod,
            "today_distracting_sec": self._today_dist,
            "next_break_sec": self._next_break(),
            "soft_limits": enforcer.session_info(ctx) if ctx else [],
            "limits": enforcer.limits_for(ctx) if ctx else [],
            "bridge": bridge.connected(),
            "focus": focus.status(),
            "ts": db.now_iso(),
        }

    def _next_break(self) -> int | None:
        interval = int(db.get_setting("break_interval_minutes") or 0) * 60
        if not interval:
            return None
        return max(0, int(interval - self._active_run))


tracker = Tracker()
