"""One enforcement engine for everything that can stop you: blocklist rules (optionally scheduled), focus..."""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime, timedelta
from urllib.parse import quote

from . import appnames
from . import categories as cats
from . import config, db, osdep
from .context import ActiveContext
from .focus import focus
from .state import bridge, bus


def boundary_match(text: str, needle: str) -> bool:
    if not text or not needle:
        return False
    return re.search(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])", text) is not None


def match_rule(kind: str, value: str, ctx: ActiveContext) -> bool:
    v = cats.norm(value)
    if not v:
        return False
    display = cats.norm(ctx.app_display)
    if kind == "app":
        return (v in (display, ctx.exe_base) or appnames.same_app(v, ctx.app_exe) or appnames.same_app(v, ctx.app_display)
                or boundary_match(display, v))
    if kind == "website":
        if not ctx.is_browser and not ctx.website:
            return False
        site = cats.norm(ctx.website)
        if "." in v:
            return bool(site) and (site == v or site.endswith("." + v) or cats.etld1(site) == v)
        return boundary_match(site, v) or (ctx.is_browser and boundary_match(cats.norm(ctx.extra.get("raw_title", ctx.title)), v))
    if kind == "keyword":
        hay = " ".join([display, ctx.exe_base, cats.norm(ctx.website), cats.norm(ctx.extra.get("raw_title", ctx.title))])
        return boundary_match(hay, v)
    if kind == "category":
        return cats.norm(ctx.category) == v
    return False


def _in_window(schedule: dict, now: datetime) -> bool:
    days = schedule.get("days") or list(range(7))
    try:
        sh, sm = map(int, schedule.get("start", "00:00").split(":"))
        eh, em = map(int, schedule.get("end", "23:59").split(":"))
    except Exception:
        return True
    start, end, t = sh * 60 + sm, eh * 60 + em, now.hour * 60 + now.minute
    if start == end:
        return now.weekday() in days
    if start < end:
        return now.weekday() in days and start <= t < end
    return (now.weekday() in days and t >= start) or (((now.weekday() - 1) % 7) in days and t < end)


def schedule_active(schedule: dict | None, now: datetime | None = None) -> bool:
    """Is the block in force right now?"""
    if not schedule:
        return True
    now = now or datetime.now()
    inside = _in_window(schedule, now)
    return (not inside) if schedule.get("mode") == "allow" else inside


def schedule_next(schedule: dict | None, now: datetime | None = None) -> dict:
    """When the block next switches on or off: {"active": bool, "at": ISO time, "label": "today 09:00" / "Mon 09:00"}.
    Only the window edges (and midnight) can change the answer, so it tests those, up to 8 days ahead."""
    now = (now or datetime.now()).replace(second=0, microsecond=0)
    if not schedule:
        return {"active": True, "at": None, "label": "always"}
    active = schedule_active(schedule, now)
    edges = {(0, 0)}
    for k in ("start", "end"):
        try:
            h, m = map(int, str(schedule[k]).split(":"))
            edges.add((h, m))
        except Exception:
            return {"active": True, "at": None, "label": "always"}
    for add in range(0, 9):
        day = now + timedelta(days=add)
        for h, m in sorted(edges):
            cand = day.replace(hour=h, minute=m)
            if cand > now and schedule_active(schedule, cand) != active:
                when = "today" if cand.date() == now.date() else "tomorrow" if (cand.date() - now.date()).days == 1 else cand.strftime("%a")
                return {"active": active, "at": cand.isoformat(timespec="minutes"), "label": f"{when} {cand.strftime('%H:%M')}"}
    return {"active": active, "at": None, "label": ""}


def period_start(period: str, now: datetime | None = None) -> datetime:
    now = now or datetime.now()
    today = datetime(now.year, now.month, now.day)
    if period == "week":
        return today - timedelta(days=today.weekday())
    if period == "month":
        return today.replace(day=1)
    return today


def usage_seconds(kind: str, name: str, period: str) -> int:
    start = period_start(period).strftime(db.ISO)
    n = cats.norm(name)
    if kind == "app":
        total = 0
        for r in db.rows("SELECT app_exe, app_display, SUM(duration_sec) s FROM usage WHERE ts>=? AND app_exe IS NOT NULL "
                         "GROUP BY app_exe, app_display", (start,)):
            if appnames.same_app(n, r["app_exe"]) or appnames.same_app(n, r["app_display"]):
                total += int(r["s"] or 0)
        return total
    elif kind == "website":
        sql = "SELECT COALESCE(SUM(duration_sec),0) s FROM usage WHERE ts>=? AND (lower(website)=? OR lower(website) LIKE ?)"
        params = (start, n, "%." + n)
    else:
        sql = "SELECT COALESCE(SUM(duration_sec),0) s FROM usage WHERE ts>=? AND lower(category)=?"
        params = (start, n)
    row = db.one(sql, params)
    return int(row["s"]) if row else 0


class Enforcer:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._rules: list[dict] = []
        self._rules_at = 0.0
        self._limits: list[dict] = []
        self.limit_usage: dict[int, int] = {}
        self.hard_blocked: dict[int, dict] = {}
        self._sessions: dict[int, dict] = {}
        self._last: dict[tuple, float] = {}
        self._warned: set[tuple] = set()

    def invalidate(self) -> None:
        with self._lock:
            self._rules_at = 0.0

    def rules(self) -> list[dict]:
        with self._lock:
            if time.time() - self._rules_at > 5:
                rows = db.rows("SELECT * FROM blocklist WHERE enabled=1")
                for r in rows:
                    try:
                        r["schedule_obj"] = json.loads(r["schedule"]) if r["schedule"] else None
                    except Exception:
                        r["schedule_obj"] = None
                self._rules, self._rules_at = rows, time.time()
            return self._rules

    def refresh_limits(self) -> None:
        """Recompute usage for every limit (called on each database flush)."""
        defs = db.rows("SELECT * FROM limits WHERE enabled=1")
        usage, hard = {}, {}
        for L in defs:
            used = usage_seconds(L["kind"], L["name"], L["period"])
            usage[L["id"]] = used
            cap = L["limit_minutes"] * 60
            if L["block_mode"] == "hard" and used >= cap:
                hard[L["id"]] = L
            pkey = period_start(L["period"]).strftime("%Y-%m-%d")
            if L["block_mode"] == "hard" and used >= cap and ("hit", L["id"], pkey) not in self._warned:
                self._warned.add(("hit", L["id"], pkey))
                self._announce_limit(L, "exceeded", used)
            elif used >= cap * 0.8 and ("warn", L["id"], pkey) not in self._warned and cap >= 300:
                self._warned.add(("warn", L["id"], pkey))
                self._announce_limit(L, "warning", used)
        with self._lock:
            self._limits, self.limit_usage, self.hard_blocked = defs, usage, hard

    def _announce_limit(self, L: dict, phase: str, used: int) -> None:
        left = max(0, L["limit_minutes"] - used // 60)
        adj = {"day": "daily", "week": "weekly", "month": "monthly"}.get(L["period"], L["period"])
        shown = appnames.pretty(L["name"]) if L["kind"] == "app" else L["name"]
        msg = (f"{shown}: you've reached your {adj} limit of {L['limit_minutes']} min."
               if phase == "exceeded" else f"{shown}: {left} min left of your {adj} limit.")
        db.log_event("limit", {"name": L["name"], "kind": L["kind"], "phase": phase, "limit_minutes": L["limit_minutes"], "used_min": used // 60})
        if db.get_setting("desktop_notifications", True):
            osdep.desktop_notify("Limit reached" if phase == "exceeded" else "Limit approaching", msg, tone="limit", seconds=0)
        bus.publish({"type": "toast", "tone": "warn", "title": "Limit " + ("reached" if phase == "exceeded" else "approaching"), "message": msg})

    def limit_status(self) -> list[dict]:
        out = []
        for L in db.rows("SELECT * FROM limits ORDER BY id"):
            used = self.limit_usage.get(L["id"])
            if used is None and L["enabled"]:
                used = usage_seconds(L["kind"], L["name"], L["period"])
            used = used or 0
            cap = L["limit_minutes"] * 60
            shown = appnames.pretty(L["name"]) if L["kind"] == "app" else L["name"]
            out.append({**L, "display": shown, "enabled": bool(L["enabled"]), "used_sec": used, "pct": round(min(999, used / cap * 100), 1) if cap else 0,
                        "blocked": L["id"] in self.hard_blocked})
        return out

    def check(self, ctx: ActiveContext) -> None:
        """Called once per second with the active window. Triggers at most one action."""
        if not db.get_setting("blocking_enabled", True):
            return
        if ctx.exe_base in osdep.PROTECTED or "peersive" in cats.norm(ctx.title) or ctx.website in ("localhost", "127.0.0.1"):
            return

        if focus.active:
            hit = self._focus_match(ctx)
            if hit:
                self._trigger(ctx, name=hit, source="focus")
                return

        for r in self.rules():
            if schedule_active(r["schedule_obj"]) and match_rule(r["kind"], r["value"], ctx):
                pack = r["source"].split(":", 1)[1] if r["source"].startswith("pack:") else None
                sch = r["schedule_obj"]
                detail = f"Allowed only {sch['start']}–{sch['end']}" if sch and sch.get("mode") == "allow" else ""
                self._trigger(ctx, name=r["value"], source="schedule" if sch else "blocklist", pack=pack, detail=detail)
                return

        for L in list(self.hard_blocked.values()):
            if match_rule(L["kind"], L["name"], ctx):
                self._trigger(ctx, name=L["name"], source="limit", detail=f"{L['limit_minutes']} min / {L['period']}")
                return

        now = time.time()
        for L in self._limits:
            if L["block_mode"] != "soft":
                continue
            sess = self._sessions.get(L["id"])
            if match_rule(L["kind"], L["name"], ctx):
                if not sess:
                    sess = self._sessions[L["id"]] = {"start": now, "seen": now}
                sess["seen"] = now
                if now - sess["start"] >= L["limit_minutes"] * 60:
                    sess["start"] = now
                    self._trigger(ctx, name=L["name"], source="session", detail=f"{L['limit_minutes']} min per session")
                    return
            elif sess and now - sess["seen"] > 20:
                del self._sessions[L["id"]]

    def session_info(self, ctx: ActiveContext) -> list[dict]:
        """Soft-limit countdowns relevant to the current window (for the live card)."""
        out, now = [], time.time()
        for L in self._limits:
            sess = self._sessions.get(L["id"])
            if L["block_mode"] == "soft" and sess and match_rule(L["kind"], L["name"], ctx):
                out.append({"name": L["name"], "remaining_sec": max(0, int(L["limit_minutes"] * 60 - (now - sess["start"])))})
        return out

    def limits_for(self, ctx: ActiveContext) -> list[dict]:
        """Period limits that apply to the window in front of you, with how much is left (shown on the live card)."""
        out = []
        for L in self._limits:
            if L["block_mode"] == "hard" and match_rule(L["kind"], L["name"], ctx):
                used, cap = self.limit_usage.get(L["id"], 0), L["limit_minutes"] * 60
                out.append({"name": appnames.pretty(L["name"]) if L["kind"] == "app" else L["name"], "period": L["period"],
                            "used_sec": used, "cap_sec": cap, "left_sec": max(0, cap - used), "blocked": L["id"] in self.hard_blocked})
        return out

    def _focus_match(self, ctx: ActiveContext) -> str | None:
        for it in focus.items:
            if match_rule(it["kind"], it["value"], ctx):
                return it["value"]
        if focus.use_blocklist:
            for r in self.rules():
                if match_rule(r["kind"], r["value"], ctx):
                    return r["value"]
        if focus.block_distracting and ctx.category != cats.UNCATEGORIZED and db.category_class(ctx.category) == "distracting":
            return ctx.website or ctx.app_display
        return None

    def blocked_url(self, name: str, source: str) -> str:
        return f"http://{config.HOST}:{config.PORT}/blocked?site={quote(name)}&src={quote(source)}"

    def _trigger(self, ctx: ActiveContext, *, name: str, source: str, pack: str | None = None, detail: str = "") -> None:
        key = (source, name)
        now = time.time()
        if now - self._last.get(key, 0) < config.BLOCK_DEBOUNCE_SECONDS:
            return
        self._last[key] = now

        settings = db.get_settings()
        mode = settings.get("enforcement", "close")
        grace = max(0, min(15, int(settings.get("block_grace_seconds", 5) or 0)))
        message = settings.get("trigger_message") or "Back to what matters."
        notice = {"site": name, "source": source, "message": message, "hobby": settings.get("hobby", ""),
                  "image": settings.get("trigger_image", ""), "seconds": grace, "mode": mode}
        action = "notified"
        if mode in ("close", "terminate"):
            action = self._act(ctx, name, source, mode, grace, notice)
        elif ctx.is_browser and bridge.fresh():
            bridge.request_notice({**notice, "redirect": None})
            action = "notified"

        payload = {"name": name, "source": source, "pack": pack, "detail": detail, "action": action, "grace": grace,
                   "app": ctx.app_display, "website": ctx.website, "category": ctx.category, "query": ctx.search_query}
        db.log_event("block", payload)
        quiet = bool(focus.active and focus.quiet)
        focus.record_block()
        if settings.get("desktop_notifications", True) and not quiet:
            counting = action in ("closing", "redirected") and grace
            hobby = settings.get("hobby", "")
            osdep.desktop_notify(f"Blocked: {appnames.pretty(name) if source == 'app' else name}", message, tone="block",
                                 sub=f"Try instead: {hobby}" if hobby else "", image=settings.get("trigger_image", ""),
                                 seconds=grace if counting else 0, duration=None if counting else 7000)
        bus.publish({"type": "block", **payload, "message": message, "image": settings.get("trigger_image", ""),
                     "hobby": settings.get("hobby", ""), "quiet": quiet, "ts": db.now_iso()})

    def _act(self, ctx: ActiveContext, name: str, source: str, mode: str, grace: int = 0, notice: dict | None = None) -> str:
        raw_title = ctx.extra.get("raw_title", "")
        if ctx.is_browser and bridge.fresh():
            bridge.request_notice({**(notice or {}), "redirect": self.blocked_url(name, source), "seconds": grace})
            return "redirected"
        if grace > 0:
            t = threading.Timer(grace, self._finish, args=(ctx, name, mode, raw_title))
            t.daemon = True
            t.start()
            return "closing"
        return self._finish(ctx, name, mode, raw_title)

    def _finish(self, ctx: ActiveContext, name: str, mode: str, raw_title: str) -> str:
        if ctx.is_browser:
            fg = osdep.foreground()
            if fg is None or fg[1] != raw_title:
                return "skipped"
            return "closed_tab" if osdep.close_active_tab() else "failed"
        if mode == "terminate":
            n = osdep.terminate_app(ctx.exe_base)
            return "terminated" if n else "protected"
        return "closed_window" if osdep.close_active_window(ctx.app_display) else "failed"


enforcer = Enforcer()
