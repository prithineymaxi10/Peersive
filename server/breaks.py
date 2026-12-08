"""Smart break intelligence."""
from __future__ import annotations

import statistics
import time
from datetime import date, datetime, timedelta

from . import db, hydration, wellbeing
from .state import bus

GAP = 300
DEFAULT_DUE = 50
DUE_RANGE = (30, 60)
EYES_EVERY = 20
BUCKET = 10
MIN_LONG = 30 * 60
HISTORY_DAYS = 28

_cache: dict = {"at": 0.0, "profile": None}
_last = {"nudge": 0.0, "eyes": 0.0, "tick": 0.0}


def _epoch(ts: str) -> float:
    return datetime.strptime(ts, db.ISO).timestamp()


def _intervals(start: datetime, end: datetime) -> list[tuple]:
    """(start, end, class, app/site key) for every usage row in the window, oldest first."""
    cls: dict = {}
    out = []
    for r in db.rows("SELECT ts, duration_sec, category, app_display, website FROM usage WHERE ts>=? AND ts<? ORDER BY ts", (start.strftime(db.ISO), end.strftime(db.ISO))):
        d = int(r["duration_sec"] or 0)
        if d <= 0:
            continue
        c = cls.get(r["category"])
        if c is None:
            c = cls[r["category"]] = db.category_class(r["category"] or "")
        s = _epoch(r["ts"])
        out.append((s, s + d, c, (r["app_display"] or "", r["website"] or "")))
    return out


def _stretches(ivs: list[tuple]) -> list[dict]:
    out: list[dict] = []
    cur = None
    for iv in ivs:
        if cur and iv[0] - cur["e"] <= GAP:
            cur["rows"].append(iv)
            cur["e"] = max(cur["e"], iv[1])
        else:
            cur = {"s": iv[0], "e": iv[1], "rows": [iv]}
            out.append(cur)
    return out


def _apply_rests(stretches: list[dict], rests: list[tuple]) -> list[dict]:
    """A break you logged ends the stretch it happened in. rests = [(rest started, rest ended)]."""
    for rs, re in rests:
        new = []
        for st in stretches:
            if st["s"] < rs < st["e"] + GAP and rs < re:
                before = [r for r in st["rows"] if r[0] < rs]
                after = [r for r in st["rows"] if r[0] >= re - 1]
                if before:
                    new.append({"s": st["s"], "e": min(st["e"], rs), "rows": before})
                if after:
                    new.append({"s": after[0][0], "e": max(r[1] for r in after), "rows": after})
            else:
                new.append(st)
        stretches = new
    return stretches


def _switches(rows: list[tuple]) -> int:
    return sum(1 for a, b in zip(rows, rows[1:]) if a[3] != b[3])


def _bucket_analysis(stretches: list[dict]) -> dict:
    """Share of distracting time by how far into a stretch you are."""
    tot: dict[int, float] = {}
    dist: dict[int, float] = {}
    reach: dict[int, int] = {}
    longs = [s for s in stretches if s["e"] - s["s"] >= MIN_LONG]
    for st in longs:
        seen = set()
        for s, e, c, _k in st["rows"]:
            b = int((s - st["s"]) // 60 // BUCKET) * BUCKET
            tot[b] = tot.get(b, 0.0) + (e - s)
            if c == "distracting":
                dist[b] = dist.get(b, 0.0) + (e - s)
            seen.add(b)
        for b in seen:
            reach[b] = reach.get(b, 0) + 1
    share = {b: dist.get(b, 0.0) / tot[b] for b in tot if tot[b] > 0}
    early = [b for b in (0, BUCKET) if b in tot]
    base = sum(dist.get(b, 0.0) for b in early) / max(1.0, sum(tot[b] for b in early)) if early else 0.0
    slip = None
    for b in sorted(share):
        if b < 2 * BUCKET or reach.get(b, 0) < 4:
            continue
        nxt = share.get(b + BUCKET)
        if share[b] >= max(base * 1.3, base + 0.05) and (nxt is None or nxt >= base * 1.15):
            slip = b
            break
    return {"slip": slip, "base_share": round(base, 3), "long_stretches": len(longs), "share": {str(b): round(v, 3) for b, v in sorted(share.items())}}


def profile(force: bool = False) -> dict:
    """What the last four weeks say about you. Cached for 20 minutes."""
    if not force and _cache["profile"] and time.time() - _cache["at"] < 1200:
        return _cache["profile"]
    now = datetime.now()
    start = datetime(now.year, now.month, now.day) - timedelta(days=HISTORY_DAYS)
    st = _stretches(_intervals(start, now))
    active_days = len({date.fromtimestamp(s["s"]).isoformat() for s in st})
    lens = [(s["e"] - s["s"]) / 60 for s in st if s["e"] - s["s"] >= 600]
    rates = [_switches(s["rows"]) / ((s["e"] - s["s"]) / 60) for s in st if s["e"] - s["s"] >= 1200]
    an = _bucket_analysis(st)
    personal = an["long_stretches"] >= 5 and active_days >= 5
    slip = an["slip"] if personal else None
    due = max(DUE_RANGE[0], min(DUE_RANGE[1], slip if slip else DEFAULT_DUE))
    by_day: dict[str, dict] = {}
    for s in st:
        d = date.fromtimestamp(s["s"]).isoformat()
        m = (s["e"] - s["s"]) / 60
        row = by_day.setdefault(d, {"longest": 0, "over": 0, "stretches": 0, "active": 0})
        row["longest"] = max(row["longest"], round(m))
        row["over"] += max(0, round(m - due))
        row["stretches"] += 1
        row["active"] += round(m)
    p = {"due": due, "slip": slip, "slip_found": slip is not None, "personal": personal, "active_days": active_days, "long_stretches": an["long_stretches"],
         "median_stretch": round(statistics.median(lens)) if lens else None, "switch_base": round(statistics.median(rates), 2) if len(rates) >= 5 else None,
         "base_share": an["base_share"], "share": an["share"], "by_day": by_day}
    _cache.update(at=time.time(), profile=p)
    return p


def _rests_today(now: datetime) -> list[tuple]:
    start = datetime(now.year, now.month, now.day)
    out = []
    for r in wellbeing.rest_events(start.strftime(db.ISO), (now + timedelta(seconds=1)).strftime(db.ISO)):
        re = _epoch(r["ts"])
        out.append((re - max(10, r["seconds"] or 0), re))
    return out


def _level(m: float, due: int) -> str:
    return "fresh" if m < 0.6 * due else "soon" if m < due else "now" if m < 1.4 * due else "overdue"


def status(now: datetime | None = None) -> dict:
    now = now or datetime.now()
    prof = profile()
    due = prof["due"]
    day0 = datetime(now.year, now.month, now.day)
    rests = _rests_today(now)
    ivs = _intervals(day0, now + timedelta(seconds=1))
    sts = _apply_rests(_stretches(ivs), rests)
    t = now.timestamp()
    last = sts[-1] if sts else None
    last_rest_end = max((re for _rs, re in rests), default=0)
    working = bool(last) and t - last["e"] <= GAP and last_rest_end <= last["e"]
    stretch_min = (t - last["s"]) / 60 if working else 0.0
    resting_since = (t - max(last["e"] if last else day0.timestamp(), last_rest_end)) / 60
    level = _level(stretch_min, due) if working else "resting"

    recent = [r for r in (last["rows"] if working else []) if r[1] >= t - 900]
    mins = max(1.0, min(15.0, (t - recent[0][0]) / 60)) if recent else 1.0
    rate = _switches(recent) / mins if recent else 0.0
    rtot = sum(min(e, t) - max(s, t - 900) for s, e, _c, _k in recent)
    rdist = sum(min(e, t) - max(s, t - 900) for s, e, c, _k in recent if c == "distracting")
    dshare = rdist / rtot if rtot > 0 else 0.0
    base = prof["switch_base"] or 1.2
    overload = working and len(recent) >= 6 and ((rate >= max(2.0, 1.5 * base)) or (dshare >= 0.5 and rtot >= 300))

    counts = wellbeing.counts(now.date())
    goal = hydration.goal_ml()
    behind = max(0, int(goal * hydration.expected_fraction(now) - hydration.total(now.date())))
    day_active = sum(r[1] - r[0] for r in ivs) / 3600
    eyes_since = stretch_min

    sug: list[dict] = []
    if working:
        if overload:
            sug.append({"kind": "breathe", "priority": 1, "title": "Take a minute to breathe",
                        "why": (f"You have switched apps {rate:.1f} times a minute for the last quarter of an hour" if rate >= max(2.0, 1.5 * base)
                                else f"{round(dshare * 100)}% of the last 15 minutes went to distracting things") + ". A slow minute of breathing resets that better than pushing on.",
                        "minutes": 1, "pattern": "sigh" if rate >= 3 else "calm"})
        if level in ("now", "overdue"):
            walk_ok = (level == "overdue" or day_active >= 5) and counts["walk"]["n"] == 0
            sug.append({"kind": "walk" if walk_ok else "stretch", "priority": 2, "title": "Walk for five minutes" if walk_ok else "Stand up and stretch",
                        "why": f"{round(stretch_min)} minutes without a break" + (f". Your focus usually starts to slip around {prof['slip']} minutes in." if prof["slip_found"] else f". A break every {due} minutes or so keeps you sharp."),
                        "minutes": 5 if walk_ok else 2, **({} if walk_ok else {"routine": "back" if counts["stretch"]["n"] % 2 == 0 else "neck"})})
        if eyes_since >= EYES_EVERY:
            sug.append({"kind": "eyes", "priority": 3 if level in ("now", "overdue") else 2, "title": "Rest your eyes for 20 seconds",
                        "why": f"{round(eyes_since)} minutes of looking at a screen. Look at something 6 metres (20 feet) away.", "minutes": 0})
        if behind >= 250 and stretch_min >= 30:
            sug.append({"kind": "water", "priority": 4, "title": "Refill your glass", "why": f"You are about {behind} ml behind your water pace. Fetch it on your break.", "minutes": 0})
    elif resting_since >= 2 and last:
        sug.append({"kind": "rest", "priority": 9, "title": "Nice. You are on a break", "why": f"You stepped away {round(resting_since)} minutes ago. Fully away from the screen is best.", "minutes": 0})
    sug.sort(key=lambda s: s["priority"])

    today = [(s["e"] - s["s"]) / 60 for s in sts]
    gaps = sum(1 for a, b in zip(sts, sts[1:]) if b["s"] - a["e"] >= GAP)
    over = sum(max(0, m - due) for m in today)
    active = sum(today)
    quality = None if active < 20 else max(0, min(100, round(100 * (1 - over / active))))
    week = []
    for i in range(6, -1, -1):
        d = (now.date() - timedelta(days=i)).isoformat()
        row = prof["by_day"].get(d, {})
        if d == now.date().isoformat():
            row = {"longest": round(max(today, default=0)), "over": round(over), "stretches": len(sts), "active": round(active)}
        week.append({"date": d, "longest": row.get("longest", 0), "over": row.get("over", 0), "active": row.get("active", 0)})
    return {
        "now": now.strftime(db.ISO), "state": "working" if working else "resting", "level": level, "stretch_min": round(stretch_min), "resting_min": round(resting_since) if not working else 0,
        "due_min": due, "eyes_every": EYES_EVERY,
        "learned": {"personal": prof["personal"], "slip_min": prof["slip"], "median_stretch": prof["median_stretch"], "days": prof["active_days"], "long_stretches": prof["long_stretches"],
                    "share": prof["share"], "base_share": prof["base_share"]},
        "signals": {"switch_rate": round(rate, 2), "switch_base": prof["switch_base"], "recent_distracting": round(dshare, 2), "overload": bool(overload)},
        "suggestions": sug[:3],
        "today": {"stretches": len(sts), "longest_min": round(max(today, default=0)), "natural_breaks": gaps, "logged_breaks": sum(counts[k]["n"] for k in wellbeing.REST_KINDS),
                  "over_min": round(over), "active_min": round(active), "quality": quality},
        "week": week,
    }


def take(kind: str, seconds: int = 0, note: str = "") -> int:
    """You took a break: it counts, and the stretch starts again."""
    return wellbeing.log(kind, seconds, note=note)


def maybe_nudge() -> None:
    """Called about once a minute."""
    s = db.get_settings()
    now = datetime.now()
    if not s.get("smart_breaks", True) or not (int(s.get("day_start_hour", 6)) <= now.hour < int(s.get("day_end_hour", 23))):
        return
    st = status(now)
    if st["state"] != "working" or not st["suggestions"]:
        return
    top = st["suggestions"][0]
    t = time.time()
    focusing = bool(s.get("focus_state"))
    if focusing and st["level"] != "overdue":
        return
    if top["kind"] == "eyes":
        if not s.get("eye_reminders", True) or t - _last["eyes"] < 25 * 60 or t - _last["nudge"] < 15 * 60:
            return
        _last["eyes"] = t
    else:
        if top["kind"] == "water" or t - _last["nudge"] < 40 * 60:
            return
        _last["nudge"] = t
    db.log_event("break", {"smart": True, "suggestion": top["kind"], "stretch_min": st["stretch_min"]})
    if s.get("desktop_notifications", True):
        from . import osdep
        osdep.desktop_notify(top["title"], top["why"], tone="rest")
    bus.publish({"type": "toast", "tone": "info", "title": top["title"], "message": top["why"], "ts": db.now_iso(), "link": "/wellbeing"})
