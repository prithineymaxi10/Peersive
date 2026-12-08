"""Water log, daily pace and the 'moisture' score that drives the forest's weather."""
from __future__ import annotations

import time
from datetime import date, datetime, timedelta

from . import db, osdep
from .state import bus

_last_reminder = 0.0

DRINKS = {
    "water": ("Water", 1.0), "sparkling": ("Sparkling water", 1.0), "tea": ("Tea", 0.9), "milk": ("Milk", 0.95),
    "juice": ("Juice", 0.85), "smoothie": ("Smoothie", 0.8), "coffee": ("Coffee", 0.8),
}
_CREDIT = "ml * CASE source " + " ".join(f"WHEN '{k}' THEN {f}" for k, (_l, f) in DRINKS.items() if f != 1.0) + " ELSE 1.0 END"


def factor(source: str | None) -> float:
    return DRINKS.get(source or "", ("", 1.0))[1]


def drink_key(source: str | None) -> str:
    return source if source in DRINKS else "water"


def _bounds(d: date) -> tuple[str, str]:
    return (datetime(d.year, d.month, d.day).strftime(db.ISO),
            (datetime(d.year, d.month, d.day) + timedelta(days=1)).strftime(db.ISO))


def goal_ml() -> int:
    return int(db.get_setting("hydration_goal_ml", 2500))


def window_hours() -> tuple[int, int]:
    a, b = int(db.get_setting("hydration_start_hour", 7)), int(db.get_setting("hydration_end_hour", 22))
    return (a, b) if b > a else (7, 22)


def total(d: date) -> int:
    s, e = _bounds(d)
    return int(round((db.one(f"SELECT COALESCE(SUM({_CREDIT}),0) t FROM water WHERE ts>=? AND ts<?", (s, e)) or {"t": 0})["t"]))


def entries(d: date) -> list[dict]:
    s, e = _bounds(d)
    out = db.rows("SELECT id, ts, ml, source FROM water WHERE ts>=? AND ts<? ORDER BY ts DESC", (s, e))
    for r in out:
        k = drink_key(r["source"])
        r["drink"], r["drink_label"], r["credit_ml"] = k, DRINKS[k][0], int(round(r["ml"] * DRINKS[k][1]))
    return out


def add(ml: int, ts: datetime | None = None, source: str = "water") -> int:
    return db.run("INSERT INTO water(ts, ml, source) VALUES(?,?,?)", ((ts or datetime.now()).strftime(db.ISO), int(ml), drink_key(source)))


def remove(wid: int) -> None:
    db.run("DELETE FROM water WHERE id=?", (wid,))


def expected_fraction(now: datetime | None = None) -> float:
    """How much of today's goal you should have had by now (0 before the window, 1 after it)."""
    now = now or datetime.now()
    a, b = window_hours()
    h = now.hour + now.minute / 60
    return 0.0 if h <= a else 1.0 if h >= b else (h - a) / (b - a)


def first_log_day() -> date | None:
    r = db.one("SELECT MIN(ts) t FROM water")
    return datetime.strptime(r["t"], db.ISO).date() if r and r["t"] else None


def history(days: int = 14, end: date | None = None) -> list[dict]:
    end = end or date.today()
    goal = goal_ml()
    out = []
    for i in range(days - 1, -1, -1):
        d = end - timedelta(days=i)
        ml = total(d)
        out.append({"date": d.isoformat(), "ml": ml, "pct": round(100 * ml / goal) if goal else 0, "met": ml >= goal})
    return out


def full_days() -> int:
    goal = goal_ml()
    return int((db.one(f"SELECT COUNT(*) n FROM (SELECT substr(ts,1,10) d, SUM({_CREDIT}) s FROM water GROUP BY d HAVING s>=?)", (goal,)) or {"n": 0})["n"])


def streak() -> int:
    """Consecutive days at goal, ending today (or yesterday if today isn't done yet)."""
    goal, d, n = goal_ml(), date.today(), 0
    if total(d) < goal:
        d -= timedelta(days=1)
    while total(d) >= goal:
        n += 1
        d -= timedelta(days=1)
    return n


def moisture(now: datetime | None = None) -> dict:
    """0-100 score of how well-watered the land is, and the weather that goes with it."""
    now = now or datetime.now()
    goal = goal_ml()
    today = now.date()
    first = first_log_day()
    exp = expected_fraction(now)
    ml = total(today)
    pct = ml / goal if goal else 0
    weights, fracs = [0.4, 0.25, 0.15, 0.1, 0.1], []
    for i in range(4, 0, -1):
        d = today - timedelta(days=i)
        if first is not None and d >= first:
            fracs.append((weights[i], min(1.0, total(d) / goal if goal else 0)))
    hist = sum(w * f for w, f in fracs) / sum(w for w, _ in fracs) if fracs else None
    if pct >= 1:
        today_frac = 1.0
    elif exp <= 0:
        today_frac = hist if hist is not None else 0.5
    else:
        today_frac = min(1.0, pct / max(exp, 0.2))
    score = 100 * today_frac if hist is None else 100 * (0.75 * today_frac + 0.25 * hist)
    if ml == 0 and exp > 0:
        score = min(score, 12)
    state = "rain" if score >= 75 else "mist" if score >= 55 else "sun" if score >= 35 else "dry" if score >= 18 else "drought"
    label, detail = {
        "rain": ("Rain is falling", "You're keeping up with your water. The land is thriving."),
        "mist": ("Light drizzle", "Nicely hydrated. A few more glasses brings the rain."),
        "sun": ("Clear skies", "A bit behind on water. The land is fine, but thirsty soon."),
        "dry": ("Getting dry", "The soil is cracking. Drink some water to turn it around."),
        "drought": ("Drought", "No water yet. The animals are hiding until you drink a glass and the rain returns." if ml == 0 else "Too many dry days. The animals are hiding until the rain returns."),
    }[state]
    return {"score": round(score), "state": state, "today_pct": round(100 * pct), "expected_pct": round(100 * exp),
            "pace": round(today_frac, 2), "label": label, "detail": detail, "started": first is not None}


def by_hour(d: date) -> list[int]:
    """Hydration credit (ml) for each hour of one day."""
    s, e = _bounds(d)
    out = [0] * 24
    for r in db.rows(f"SELECT CAST(substr(ts,12,2) AS INTEGER) h, SUM({_CREDIT}) t FROM water WHERE ts>=? AND ts<? GROUP BY h", (s, e)):
        out[int(r["h"])] = int(round(r["t"] or 0))
    return out


def habit_hours(days: int = 14) -> list[int]:
    """Average ml per hour over recent days that have any log, so the chart can show your usual rhythm."""
    end = date.today()
    sums, n = [0] * 24, 0
    for i in range(1, days + 1):
        hrs = by_hour(end - timedelta(days=i))
        if sum(hrs):
            n += 1
            sums = [a + b for a, b in zip(sums, hrs)]
    return [round(x / n) for x in sums] if n else [0] * 24


def best_streak() -> int:
    goal = goal_ml()
    days = [r["d"] for r in db.rows(f"SELECT substr(ts,1,10) d, SUM({_CREDIT}) s FROM water GROUP BY d HAVING s>=? ORDER BY d", (goal,))]
    best = run = 0
    prev = None
    for d in days:
        cur = date.fromisoformat(d)
        run = run + 1 if prev and (cur - prev).days == 1 else 1
        best, prev = max(best, run), cur
    return best


def stats(days: int = 14) -> dict:
    """Numbers for the Hydration page: averages, best day, goal rate, month total, favourite drink."""
    today = date.today()
    hist = history(days)
    logged = [h for h in hist if h["ml"] > 0]
    best = max(hist, key=lambda h: h["ml"]) if logged else None
    month_start = today.replace(day=1)
    month_ml = sum(total(month_start + timedelta(days=i)) for i in range((today - month_start).days + 1))
    s0 = datetime(today.year, today.month, today.day) - timedelta(days=days - 1)
    fav = db.one("SELECT source, COUNT(*) n FROM water WHERE ts>=? GROUP BY source ORDER BY n DESC LIMIT 1", (s0.strftime(db.ISO),))
    hrs = habit_hours(days)
    a, b = window_hours()
    active = [(h, v) for h, v in enumerate(hrs) if a <= h < b]
    peak = max(active, key=lambda x: x[1]) if active and max(v for _, v in active) else None
    quiet = min(active, key=lambda x: x[1]) if peak else None
    return {"average_ml": round(sum(h["ml"] for h in logged) / len(logged)) if logged else 0,
            "best_day": {"date": best["date"], "ml": best["ml"]} if best else None,
            "best_streak": best_streak(), "goal_rate": round(100 * sum(1 for h in hist if h["met"]) / len(hist)) if hist else 0,
            "days_met": sum(1 for h in hist if h["met"]), "window_days": days, "month_ml": month_ml,
            "top_drink": drink_key(fav["source"]) if fav else None,
            "peak_hour": peak[0] if peak else None, "quiet_hour": quiet[0] if quiet else None}


def _score(base: date, today_total: int | None) -> tuple[int, str]:
    """Moisture on the morning of `base`, assuming the day before it ended at `today_total` ml."""
    goal, first = goal_ml(), first_log_day()
    weights, fracs, prev = [0.4, 0.25, 0.15, 0.1, 0.1], [], None
    for i in range(4, 0, -1):
        d = base - timedelta(days=i)
        if first is None or d < first and not (today_total is not None and d == date.today()):
            continue
        ml = today_total if (today_total is not None and d == date.today()) else total(d)
        prev = min(1.0, ml / goal)
        fracs.append((weights[i], prev))
    fracs.append((weights[0], prev if prev is not None else 0.6))
    score = 100 * sum(w * f for w, f in fracs) / sum(w for w, _ in fracs)
    return round(score), "rain" if score >= 75 else "mist" if score >= 55 else "sun" if score >= 35 else "dry" if score >= 18 else "drought"


def forecast() -> dict:
    """Tomorrow morning's weather under two simple scenarios, so the effort of the next glass feels concrete."""
    goal, today = goal_ml(), date.today()
    tomorrow, now_ml = today + timedelta(days=1), total(today)
    hit, skip = _score(tomorrow, max(goal, now_ml)), _score(tomorrow, now_ml)
    return {"tomorrow": tomorrow.isoformat(),
            "if_goal": {"score": hit[0], "state": hit[1]}, "if_stop": {"score": skip[0], "state": skip[1]},
            "needed_ml": max(0, goal - now_ml)}


def summary() -> dict:
    today = date.today()
    goal, ml = goal_ml(), total(today)
    glass = int(db.get_setting("hydration_glass_ml", 250))
    a, b = window_hours()
    return {"goal_ml": goal, "glass_ml": glass, "today": {"ml": ml, "pct": round(100 * ml / goal) if goal else 0,
            "glasses_left": max(0, -(-(goal - ml) // glass)), "entries": entries(today)},
            "week": history(14), "streak": streak(), "full_days": full_days(), "weather": moisture(),
            "window": {"start": a, "end": b}, "hours": by_hour(today), "habit": habit_hours(), "stats": stats(),
            "forecast": forecast(), "drinks": [{"key": k, "label": l, "factor": f} for k, (l, f) in DRINKS.items()]}


def maybe_remind() -> None:
    """Gentle nudge when you're behind pace and haven't had water for a while."""
    global _last_reminder
    s = db.get_settings()
    if not s.get("hydration_reminders", True):
        return
    now = datetime.now()
    a, b = window_hours()
    if not (a <= now.hour < b):
        return
    goal = goal_ml()
    ml = total(now.date())
    if ml >= goal or ml / goal >= expected_fraction(now):
        return
    last = db.one("SELECT MAX(ts) t FROM water WHERE ts>=?", (_bounds(now.date())[0],))
    last_drink = datetime.strptime(last["t"], db.ISO).timestamp() if last and last["t"] else datetime(now.year, now.month, now.day, a).timestamp()
    gap = int(s.get("hydration_interval_minutes", 90)) * 60
    if time.time() - max(last_drink, _last_reminder) < gap:
        return
    _last_reminder = time.time()
    glass = int(s.get("hydration_glass_ml", 250))
    msg = f"You're at {ml} ml of {goal} ml. A glass ({glass} ml) keeps the rain coming."
    if s.get("desktop_notifications", True):
        osdep.desktop_notify("Time for some water", msg, tone="water")
    bus.publish({"type": "toast", "tone": "info", "title": "Time for some water", "message": msg, "ts": db.now_iso()})
