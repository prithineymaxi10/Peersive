"""Idle detection: notices when you've stepped away, tells you, records the gap, and welcomes you back."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from . import db, osdep

log = logging.getLogger("peersive.idle")
ISO = db.ISO
RETURN_BELOW = 3.0


def fmt(sec: float) -> str:
    sec = int(round(sec))
    if sec < 60:
        return f"{sec} sec"
    m = sec // 60
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    return f"{h} h {m} min" if m else f"{h} h"


def welcome_line(sec: float) -> str:
    m = sec / 60
    if m < 10:
        return "A quick breather. Tracking is back on."
    if m < 30:
        return "Hope that was a good break. Tracking is back on."
    if m < 120:
        return "A proper break. Ease back in. Tracking is back on."
    return "Long time away. Tracking is back on."


class IdleMonitor:
    def __init__(self) -> None:
        self.away = False
        self.since: datetime | None = None
        self.last: dict | None = None
        self._away_during_focus = False

    @staticmethod
    def threshold(settings: dict) -> int:
        if not settings.get("idle_detection", True):
            return 0
        return max(0, int(settings.get("idle_pause_minutes") or 0)) * 60

    def update(self, idle_sec: float, settings: dict, focus_active: bool = False) -> bool:
        """Returns True while the user is considered away."""
        thr = self.threshold(settings)
        now = datetime.now()
        if not thr:
            if self.away:
                self._end(now, settings)
            return False
        if not self.away and idle_sec >= thr:
            self._begin(now, idle_sec, settings, focus_active)
        elif self.away and idle_sec < RETURN_BELOW:
            self._end(now, settings)
        return self.away

    def _begin(self, now: datetime, idle_sec: float, settings: dict, focus_active: bool) -> None:
        self.away, self.since = True, now - timedelta(seconds=idle_sec)
        self._away_during_focus = focus_active
        mins = max(1, round(idle_sec / 60))
        msg = f"No keyboard or mouse activity for {mins} min. Tracking is paused until you're back."
        if focus_active:
            msg = f"Your focus session is still running, but you look away. {msg}"
        db.log_event("idle", {"minutes": mins, "state": "away"})
        if settings.get("idle_alerts", True):
            self._tell("Looks like you're away", msg, tone="info", settings=settings)

    def _end(self, now: datetime, settings: dict) -> None:
        since = self.since or now
        dur = max(0, int((now - since).total_seconds()))
        self.away, self.since = False, None
        period = {"start": since.strftime(ISO), "end": now.strftime(ISO), "seconds": dur, "focus": self._away_during_focus}
        self.last = period
        if dur < 30:
            return
        try:
            with db.conn() as c:
                c.execute("INSERT INTO idle_periods(start_ts,end_ts,duration_sec,during_focus) VALUES(?,?,?,?)",
                          (period["start"], period["end"], dur, 1 if self._away_during_focus else 0))
        except Exception:
            log.exception("could not save idle period")
        db.log_event("idle", {"minutes": round(dur / 60), "state": "back"})
        if settings.get("idle_alerts", True):
            self._tell(f"Welcome back, you were away {fmt(dur)}", welcome_line(dur), tone="good", settings=settings)

    def _tell(self, title: str, message: str, *, tone: str, settings: dict) -> None:
        try:
            from .state import bus
            if settings.get("desktop_notifications", True):
                osdep.desktop_notify(title, message, tone=tone, duration=6000)
            bus.publish({"type": "toast", "tone": tone, "title": title, "message": message})
        except Exception:
            log.exception("idle notification failed")

    def snapshot(self, settings: dict | None = None) -> dict:
        settings = settings or db.get_settings()
        today = date.today().strftime("%Y-%m-%d")
        r = db.rows("SELECT COUNT(*) n, COALESCE(SUM(duration_sec),0) s FROM idle_periods WHERE start_ts>=?", (today + "T00:00:00",))
        n, total = (int(r[0]["n"]), int(r[0]["s"])) if r else (0, 0)
        away_sec = int((datetime.now() - self.since).total_seconds()) if self.away and self.since else 0
        return {"enabled": self.threshold(settings) > 0, "away": self.away, "away_sec": away_sec,
                "since": self.since.strftime(ISO) if self.since else None,
                "threshold_sec": self.threshold(settings) or int(settings.get("idle_pause_minutes") or 0) * 60,
                "today_sec": total + away_sec, "today_count": n + (1 if self.away else 0), "last": self.last}

    def reset(self) -> None:
        self.away, self.since, self.last = False, None, None


monitor = IdleMonitor()


def _secs(ts: str) -> int:
    d = datetime.strptime(ts, ISO)
    return d.hour * 3600 + d.minute * 60 + d.second


def day_periods(day: date) -> list[dict]:
    """Away periods on one day as seconds-from-midnight ranges, for the Day Ribbon."""
    a, b = day.strftime("%Y-%m-%dT00:00:00"), (day + timedelta(days=1)).strftime("%Y-%m-%dT00:00:00")
    out = []
    for r in db.rows("SELECT start_ts,end_ts,duration_sec FROM idle_periods WHERE start_ts<? AND end_ts>? ORDER BY start_ts", (b, a)):
        s = _secs(r["start_ts"]) if r["start_ts"] >= a else 0
        e = _secs(r["end_ts"]) if r["end_ts"] < b else 86400
        if e > s:
            out.append({"s": s, "e": e, "sec": int(r["duration_sec"])})
    if monitor.away and monitor.since and day == date.today():
        out.append({"s": _secs(monitor.since.strftime(ISO)), "e": _secs(datetime.now().strftime(ISO)), "sec": monitor.snapshot()["away_sec"], "live": True})
    return out


def summary(days: int = 14) -> dict:
    days = max(1, min(90, int(days)))
    start = (date.today() - timedelta(days=days - 1)).strftime("%Y-%m-%dT00:00:00")
    rows = db.rows("SELECT start_ts,end_ts,duration_sec,during_focus FROM idle_periods WHERE start_ts>=? ORDER BY start_ts DESC", (start,))
    by_day: dict[str, int] = {}
    by_hour = [0] * 24
    for r in rows:
        by_day[r["start_ts"][:10]] = by_day.get(r["start_ts"][:10], 0) + int(r["duration_sec"])
        try:
            s, e = datetime.strptime(r["start_ts"], ISO), datetime.strptime(r["end_ts"], ISO)
            t = s
            while t < e:
                nxt = min(e, t.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
                by_hour[t.hour] += int((nxt - t).total_seconds())
                t = nxt
        except Exception:
            pass
    series = [{"date": (date.today() - timedelta(days=i)).isoformat(),
               "sec": by_day.get((date.today() - timedelta(days=i)).isoformat(), 0)} for i in range(days - 1, -1, -1)]
    total = sum(int(r["duration_sec"]) for r in rows)
    longest = max((int(r["duration_sec"]) for r in rows), default=0)
    best_h = max(range(24), key=lambda h: by_hour[h]) if any(by_hour) else None
    return {"days": days, "total_sec": total, "count": len(rows), "longest_sec": longest,
            "avg_sec": int(total / len(rows)) if rows else 0, "during_focus": sum(1 for r in rows if r["during_focus"]),
            "by_hour": by_hour, "busiest_hour": best_h, "series": series,
            "recent": [{"start": r["start_ts"], "end": r["end_ts"], "sec": int(r["duration_sec"]), "focus": bool(r["during_focus"])} for r in rows[:30]],
            "now": monitor.snapshot()}
