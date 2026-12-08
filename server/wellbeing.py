"""Everything for wellbeing that is not drinking water: breaks, breathing, eye rest, stretches, walks, mood and sleep."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from . import db, hydration

KINDS = {"break", "breathe", "eyes", "stretch", "walk", "mood", "sleep"}
REST_KINDS = ("break", "breathe", "eyes", "stretch", "walk")
TARGETS = {"eyes": 4, "stretch": 2, "breathe": 2, "walk": 1}
WEIGHTS = {"water": 30, "eyes": 20, "stretch": 15, "breathe": 15, "walk": 10, "mood": 10}

BREATHING = {
    "box": {"name": "Box breathing", "best_for": "Steadying yourself before something hard", "phases": [["Breathe in", 4], ["Hold", 4], ["Breathe out", 4], ["Hold", 4]],
            "how": "In for 4, hold for 4, out for 4, hold for 4."},
    "calm": {"name": "Calm 5-5", "best_for": "A quick reset between tasks", "phases": [["Breathe in", 5], ["Breathe out", 5]],
             "how": "Slow and even: in for 5, out for 5. About six breaths a minute."},
    "sleep": {"name": "4-7-8", "best_for": "Winding down, or an anxious moment", "phases": [["Breathe in", 4], ["Hold", 7], ["Breathe out", 8]],
              "how": "In for 4, hold for 7, out for 8. The long breath out is what slows the heart."},
    "sigh": {"name": "Double sigh", "best_for": "Fastest way to calm down", "phases": [["Breathe in", 2], ["Sip more air in", 1], ["Long breath out", 6]],
             "how": "A deep breath in through the nose, a small second sip on top, then a long breath out."},
}
STRETCHES = [
    {"key": "neck", "name": "Neck and shoulders", "seconds": 90, "steps": [
        ["Roll your shoulders back, slowly", 20], ["Tilt your head to the right, ear toward shoulder", 20], ["Tilt to the left", 20], ["Chin to chest, let the weight stretch the back of the neck", 15], ["Look up gently, then back to centre", 15]]},
    {"key": "wrists", "name": "Wrists and hands", "seconds": 75, "steps": [
        ["Arm out, palm up, pull the fingers back with the other hand", 20], ["Palm down, press the fingers gently toward you", 20], ["Switch arms and repeat both", 20], ["Shake your hands out", 15]]},
    {"key": "back", "name": "Back and chest", "seconds": 90, "steps": [
        ["Stand up. Hands behind your head, elbows wide, open the chest", 20], ["Reach both arms to the ceiling and lean to the right", 15], ["Lean to the left", 15], ["Hands on hips, gently arch your back", 20], ["Fold forward and let your arms hang", 20]]},
    {"key": "legs", "name": "Legs and hips", "seconds": 90, "steps": [
        ["Stand, hold the desk, pull your right heel toward you", 20], ["Switch legs", 20], ["Step back into a gentle lunge on the right", 15], ["Switch sides", 15], ["Ten slow squats or a slow march on the spot", 20]]},
]
EYES = {"name": "20-20-20", "how": "Look at something 20 feet (6 metres) away for 20 seconds.",
        "phases": [["Look far away", 20]], "steps": ["Look out of a window or across the room", "Blink slowly ten times", "Let your eyes soften, do not focus on anything"]}


def _bounds(d: date) -> tuple[str, str]:
    a = datetime(d.year, d.month, d.day)
    return a.strftime(db.ISO), (a + timedelta(days=1)).strftime(db.ISO)


def log(kind: str, seconds: int = 0, value: float | None = None, note: str = "", ts: datetime | None = None, source: str = "live") -> int:
    if kind not in KINDS:
        raise ValueError("unknown kind")
    return db.run("INSERT INTO wellbeing_log(ts, kind, seconds, value, note, source) VALUES(?,?,?,?,?,?)",
                  ((ts or datetime.now()).strftime(db.ISO), kind, max(0, int(seconds)), value, (note or "")[:200], source))


def remove(wid: int) -> None:
    db.run("DELETE FROM wellbeing_log WHERE id=?", (wid,))


def entries(d: date, kinds: tuple | None = None) -> list[dict]:
    s, e = _bounds(d)
    out = db.rows("SELECT id, ts, kind, seconds, value, note FROM wellbeing_log WHERE ts>=? AND ts<? ORDER BY ts DESC", (s, e))
    return [r for r in out if not kinds or r["kind"] in kinds]


def counts(d: date) -> dict:
    out = {k: {"n": 0, "seconds": 0} for k in KINDS}
    for r in entries(d):
        out[r["kind"]]["n"] += 1
        out[r["kind"]]["seconds"] += r["seconds"]
    return out


def rest_events(start: str, end: str) -> list[dict]:
    """Times you rested from the screen on purpose, as (end of the rest, how long) so a stretch can be cut there."""
    q = ",".join("?" * len(REST_KINDS))
    return db.rows(f"SELECT ts, seconds, kind FROM wellbeing_log WHERE ts>=? AND ts<? AND kind IN ({q}) ORDER BY ts", (start, end, *REST_KINDS))


def per_day(start: date, end: date) -> dict[str, dict]:
    """{'2026-11-16': {'breathe': 2, 'eyes': 3, ..., 'mood': 4.0, 'sleep': 7.5}} for the days that have anything."""
    s, _ = _bounds(start)
    _, e = _bounds(end)
    out: dict[str, dict] = {}
    for r in db.rows("SELECT substr(ts,1,10) d, kind, COUNT(*) n, AVG(value) v, SUM(seconds) sec FROM wellbeing_log WHERE ts>=? AND ts<? GROUP BY d, kind", (s, e)):
        day = out.setdefault(r["d"], {})
        if r["kind"] in ("mood", "sleep"):
            day[r["kind"]] = round(r["v"], 1) if r["v"] is not None else None
        else:
            day[r["kind"]] = r["n"]
            day[r["kind"] + "_sec"] = int(r["sec"] or 0)
    return out


def _done(n: int, target: int) -> float:
    return min(1.0, n / target) if target else 0.0


def score_from(n: dict, water_ml: float, goal_ml: float, mood: bool) -> dict:
    """0-100 for how well a day looked after you."""
    parts = {"water": _done(water_ml, goal_ml), "mood": 1.0 if mood else 0.0}
    for k, t in TARGETS.items():
        parts[k] = _done(n.get(k, 0), t)
    return {"value": round(sum(WEIGHTS[k] * parts[k] for k in WEIGHTS)), "parts": {k: round(v, 2) for k, v in parts.items()}, "weights": WEIGHTS}


def score(d: date | None = None) -> dict:
    d = d or date.today()
    c = counts(d)
    return score_from({k: v["n"] for k, v in c.items()}, hydration.total(d), hydration.goal_ml(), bool(c["mood"]["n"]))


def streak() -> int:
    """Days in a row (counting back from today, today may still be empty) with at least one deliberate rest or a mood note."""
    days = per_day(date.today() - timedelta(days=60), date.today())
    n, d = 0, date.today()
    if not any(days.get(d.isoformat(), {}).get(k) for k in (*REST_KINDS, "mood")):
        d -= timedelta(days=1)
    while any(days.get(d.isoformat(), {}).get(k) for k in (*REST_KINDS, "mood")):
        n += 1
        d -= timedelta(days=1)
    return n


def history(days: int = 14) -> list[dict]:
    end = date.today()
    start = end - timedelta(days=days - 1)
    pd = per_day(start, end)
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        row = pd.get(d.isoformat(), {})
        out.append({"date": d.isoformat(), "eyes": row.get("eyes", 0), "stretch": row.get("stretch", 0), "breathe": row.get("breathe", 0), "walk": row.get("walk", 0),
                    "break": row.get("break", 0), "mood": row.get("mood"), "sleep": row.get("sleep"), "mindful_sec": row.get("breathe_sec", 0)})
    return out


def last_sleep() -> dict | None:
    r = db.one("SELECT ts, value FROM wellbeing_log WHERE kind='sleep' ORDER BY ts DESC LIMIT 1")
    return {"hours": r["value"], "date": r["ts"][:10]} if r and r["value"] is not None else None


def summary() -> dict:
    today = date.today()
    c = counts(today)
    mood = [e for e in entries(today, ("mood",))]
    sleep_today = [e for e in entries(today, ("sleep",))]
    hist = history(14)
    moods = [h["mood"] for h in hist if h["mood"] is not None]
    sleeps = [h["sleep"] for h in hist if h["sleep"] is not None]
    return {
        "today": {k: c[k] for k in KINDS}, "targets": TARGETS, "score": score(today), "streak": streak(),
        "mood_today": mood[0]["value"] if mood else None, "sleep_today": sleep_today[0]["value"] if sleep_today else None, "sleep_last": last_sleep(),
        "mood_avg": round(sum(moods) / len(moods), 1) if moods else None, "sleep_avg": round(sum(sleeps) / len(sleeps), 1) if sleeps else None,
        "week": hist, "log": entries(today, REST_KINDS)[:30],
        "catalog": {"breathing": BREATHING, "stretches": STRETCHES, "eyes": EYES},
    }
