"""The forest: a living summary of your habits."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from . import analytics, db, hydration, osdep
from .state import bus

LEVELS = [(0, "Clearing"), (60, "Meadow"), (200, "Grove"), (450, "Woodland"), (900, "Forest"), (1600, "Wildwood")]

ANIMALS = [
    ("rabbit", "Meadow rabbit", "goal_wins", 1, "Meet your first goal.", "meadow"),
    ("bee", "Honeybee", "focus_sessions", 3, "Complete 3 focus sessions.", "flowers"),
    ("frog", "Pond frog", "hydration_days", 2, "Reach your water goal on 2 days.", "pond"),
    ("butterfly", "Monarch butterfly", "journal_entries", 5, "Write 5 notebook pages.", "flowers"),
    ("hummingbird", "Hummingbird", "hydration_streak_best", 3, "Hit your water goal 3 days in a row.", "flowers"),
    ("deer", "Forest deer", "goal_wins", 3, "Meet 3 goals.", "woods"),
    ("squirrel", "Red squirrel", "blocks", 25, "Resist 25 distractions.", "trees"),
    ("fox", "Red fox", "focus_sessions", 10, "Complete 10 focus sessions.", "woods"),
    ("owl", "Wise owl", "streak_best", 3, "Stay under your daily screen goal 3 days running.", "trees"),
    ("koi", "Koi fish", "hydration_days", 5, "Reach your water goal on 5 days.", "pond"),
    ("bear", "Brown bear", "focus_hours", 10, "Focus for 10 hours in total.", "woods"),
    ("eagle", "Golden eagle", "goal_wins", 10, "Meet 10 goals.", "sky"),
    ("wolf", "Grey wolf", "hydration_streak_best", 7, "Hit your water goal 7 days in a row.", "woods"),
    ("ladybug", "Ladybug", "journal_entries", 10, "Write 10 notebook pages.", "flowers"),
    ("dragonfly", "Dragonfly", "hydration_days", 4, "Reach your water goal on 4 days.", "pond"),
    ("mouse", "Field mouse", "goal_wins", 5, "Meet 5 goals.", "meadow"),
    ("bluebird", "Bluebird", "focus_sessions", 6, "Complete 6 focus sessions.", "trees"),
    ("woodpecker", "Woodpecker", "focus_hours", 5, "Focus for 5 hours in total.", "trees"),
    ("hedgehog", "Hedgehog", "blocks", 50, "Resist 50 distractions.", "woods"),
    ("duck", "Mallard duck", "hydration_days", 8, "Reach your water goal on 8 days.", "pond"),
    ("heron", "Grey heron", "hydration_streak_best", 5, "Hit your water goal 5 days in a row.", "pond"),
    ("turtle", "Pond turtle", "hydration_days", 12, "Reach your water goal on 12 days.", "pond"),
    ("otter", "River otter", "focus_hours", 25, "Focus for 25 hours in total.", "pond"),
]

ROLES = {
    "pollinators": ("Pollinators", ["bee", "butterfly", "hummingbird", "ladybug"], "Spread pollen, so more flowers bloom."),
    "grazers": ("Grazers", ["rabbit", "deer", "squirrel", "mouse"], "Eat plants and spread seeds, and feed the hunters."),
    "insect_eaters": ("Insect eaters", ["frog", "dragonfly", "bluebird", "woodpecker", "hedgehog"], "Keep insects in check, so trees stay healthy."),
    "water_life": ("Pond life", ["koi", "duck", "turtle", "heron", "otter"], "Clean and stir the water, and move nutrients around."),
    "hunters": ("Hunters", ["fox", "owl", "eagle", "wolf", "bear"], "Keep grazers in balance, so plants are not stripped bare."),
}
WEB = [
    ("bee", "plants", "pollinates"), ("butterfly", "plants", "pollinates"), ("hummingbird", "plants", "pollinates"), ("ladybug", "insects", "eats aphids from"),
    ("rabbit", "plants", "grazes on"), ("deer", "plants", "browses"), ("mouse", "plants", "gathers seeds from"), ("squirrel", "plants", "plants acorns for"),
    ("frog", "insects", "snaps up"), ("dragonfly", "insects", "hunts"), ("bluebird", "insects", "picks off"), ("woodpecker", "insects", "digs out"), ("hedgehog", "insects", "snuffles up"),
    ("fox", "rabbit", "hunts"), ("fox", "mouse", "pounces on"), ("owl", "mouse", "hunts at night"), ("eagle", "rabbit", "swoops on"), ("wolf", "deer", "tracks"),
    ("bear", "koi", "fishes for"), ("heron", "koi", "stalks"), ("otter", "koi", "chases"), ("duck", "insects", "dabbles for"), ("turtle", "plants", "nibbles water plants with"),
    ("fungi", "plants", "recycles leaves for"),
]
NOTE_ACTIONS = {
    "pollinates": "{a} is working the flowers.", "grazes on": "{a} is grazing in the meadow.", "browses": "{a} is browsing at the edge of the trees.",
    "hunts": "{a} is out hunting.", "hunts at night": "{a} is awake and listening.", "pounces on": "{a} is stalking the long grass.", "tracks": "{a} is following a trail.",
    "swoops on": "{a} is circling high above.", "fishes for": "{a} is fishing in the pond.", "stalks": "{a} is standing very still at the water's edge.", "chases": "{a} is playing in the pond.",
    "snaps up": "{a} is catching flies by the pond.", "eats aphids from": "{a} is guarding the roses.", "gathers seeds from": "{a} is gathering seeds.", "plants acorns for": "{a} is burying acorns.",
    "picks off": "{a} is singing from a branch.", "digs out": "{a} is drumming on a trunk.", "snuffles up": "{a} is snuffling through the leaves.", "dabbles for": "{a} is dabbling in the shallows.",
    "nibbles water plants with": "{a} is sunning itself on a log.", "recycles leaves for": "The mushrooms are quietly turning old leaves into soil.", "eats insects": "{a} is hunting.",
}
SEASONS = ["winter", "winter", "spring", "spring", "spring", "summer", "summer", "summer", "autumn", "autumn", "autumn", "winter"]


def _window(period: str, back: int, today: date) -> tuple[date, date, str]:
    if period == "day":
        s = today - timedelta(days=back)
        return s, s + timedelta(days=1), s.isoformat()
    if period == "week":
        s = today - timedelta(days=today.weekday()) - timedelta(weeks=back)
        return s, s + timedelta(days=7), "W" + s.isoformat()
    y, m = today.year, today.month - back
    while m < 1:
        y, m = y - 1, m + 12
    s = date(y, m, 1)
    e = date(y + (m == 12), m % 12 + 1, 1)
    return s, e, f"{y}-{m:02d}"


def _goal_value(g: dict, s: date, e: date) -> tuple[int, int]:
    a, b = datetime(s.year, s.month, s.day).strftime(db.ISO), datetime(e.year, e.month, e.day).strftime(db.ISO)
    cls = {"productive": 0, "neutral": 0, "distracting": 0}
    for r in db.rows("SELECT category, SUM(duration_sec) t FROM usage WHERE ts>=? AND ts<? GROUP BY category", (a, b)):
        cls[db.category_class(r["category"])] += int(r["t"] or 0)
    tracked = sum(cls.values())
    if g["metric"] == "focus":
        cur = int((db.one("SELECT COALESCE(SUM(actual_sec),0) t FROM focus_sessions WHERE start_ts>=? AND start_ts<?", (a, b)) or {"t": 0})["t"])
    elif g["metric"] == "screen_time":
        cur = tracked
    else:
        cur = cls[g["metric"]]
    return cur, tracked


def record_goal_wins() -> int:
    today = date.today()
    new = 0
    for g in db.rows("SELECT * FROM goals"):
        created = datetime.strptime(g["created_at"], db.ISO).date()
        target = g["target_minutes"] * 60
        for back in range(0, 6):
            s, e, key = _window(g["period"], back, today)
            if e <= created:
                break
            cur, tracked = _goal_value(g, s, e)
            complete = e <= today
            if g["direction"] == "min":
                won = cur >= target
            else:
                won = complete and tracked > 0 and cur <= target
            if won:
                if db.run("INSERT OR IGNORE INTO goal_wins(goal_id, period_key, ts) VALUES(?,?,?)", (g["id"], key, db.now_iso())):
                    new += 1
    return new


def stats() -> dict:
    fs = db.one("SELECT COUNT(*) n, COALESCE(SUM(actual_sec),0) t FROM focus_sessions WHERE completed=1") or {"n": 0, "t": 0}
    return {
        "goal_wins": int((db.one("SELECT COUNT(*) n FROM goal_wins") or {"n": 0})["n"]),
        "focus_sessions": int(fs["n"]),
        "focus_hours": round(fs["t"] / 3600, 1),
        "hydration_days": hydration.full_days(),
        "hydration_streak_best": hydration.best_streak(),
        "streak_best": analytics.streaks()["best"],
        "blocks": int((db.one("SELECT COUNT(*) n FROM events WHERE kind='block'") or {"n": 0})["n"]),
        "journal_entries": int((db.one("SELECT COUNT(*) n FROM journal_entries WHERE length(body)>0") or {"n": 0})["n"]),
        "quest_days": int((db.one("SELECT COUNT(*) n FROM quest_days") or {"n": 0})["n"]),
        "calm_days": calm_days(),
    }


def calm_days() -> int:
    """Days on which your screen time stayed within your daily goal (the days that keep the worlds healthy)."""
    goal = int(db.get_setting("daily_goal_minutes") or 480) * 60
    since = (datetime.now() - timedelta(days=400)).strftime(db.ISO)
    rows = db.rows("SELECT SUM(duration_sec) s FROM usage WHERE ts>=? GROUP BY substr(ts,1,10)", (since,))
    return sum(1 for r in rows if 0 < int(r["s"] or 0) <= goal)


def _points(s: dict) -> int:
    return (s["goal_wins"] * 25 + s["focus_sessions"] * 10 + int(s["focus_hours"]) * 8 + s["hydration_days"] * 12
            + s["journal_entries"] * 3 + s["blocks"] // 5 + s["streak_best"] * 5 + s["quest_days"] * 10 + CHEST_BONUS * sum(1 for c in _chests() if s.get(c[3], 0) >= c[4]))


def _level(points: int) -> dict:
    idx = max(i for i, (at, _n) in enumerate(LEVELS) if points >= at)
    nxt = LEVELS[idx + 1] if idx + 1 < len(LEVELS) else None
    base = LEVELS[idx][0]
    return {"index": idx, "name": LEVELS[idx][1], "points": points, "next_name": nxt[1] if nxt else None,
            "next_at": nxt[0] if nxt else None,
            "progress": round(100 * (points - base) / (nxt[0] - base)) if nxt else 100}


def quests(today: date | None = None, record: bool = True) -> dict:
    """Four small things for today. Finishing all four makes a 'bloom day' that earns bonus points."""
    today = today or date.today()
    a, b = hydration._bounds(today)
    goal, drunk = hydration.goal_ml(), hydration.total(today)
    sessions = int((db.one("SELECT COUNT(*) n FROM focus_sessions WHERE start_ts>=? AND start_ts<? AND actual_sec>=300", (a, b)) or {"n": 0})["n"])
    pages = int((db.one("SELECT COUNT(*) n FROM journal_entries WHERE day=? AND length(body)>0", (today.isoformat(),)) or {"n": 0})["n"])
    cls = {"productive": 0, "neutral": 0, "distracting": 0}
    for r in db.rows("SELECT category, SUM(duration_sec) t FROM usage WHERE ts>=? AND ts<? GROUP BY category", (a, b)):
        cls[db.category_class(r["category"])] += int(r["t"] or 0)
    tracked = sum(cls.values())
    dist_share = round(100 * cls["distracting"] / tracked) if tracked else 0
    items = [
        {"key": "water", "title": "Reach your water goal", "detail": f"{drunk} of {goal} ml", "progress": min(1.0, drunk / goal) if goal else 0, "done": goal > 0 and drunk >= goal, "to": "/hydration", "cta": "Log water"},
        {"key": "focus", "title": "Finish a focus session", "detail": f"{sessions} of 1 today", "progress": min(1.0, float(sessions)), "done": sessions >= 1, "to": "/focus", "cta": "Start focus"},
        {"key": "notebook", "title": "Write a notebook page", "detail": "Any length counts", "progress": 1.0 if pages else 0.0, "done": pages >= 1, "to": "/notebook?new=1", "cta": "Write"},
        {"key": "calm", "title": "Keep distractions under 25%", "detail": (f"{dist_share}% of {tracked // 60} min so far" if tracked >= 600 else "Counts after 10 min of tracked time"),
         "progress": (min(1.0, max(0.0, 1 - max(0, dist_share - 25) / 75)) if tracked >= 600 else 0.0), "done": tracked >= 600 and dist_share < 25, "to": "/insights", "cta": "See why"},
    ]
    all_done = all(q["done"] for q in items)
    if all_done and record:
        db.run("INSERT OR IGNORE INTO quest_days(day, ts) VALUES(?,?)", (today.isoformat(), db.now_iso()))
    streak, d = 0, today if all_done else today - timedelta(days=1)
    have = {r["day"] for r in db.rows("SELECT day FROM quest_days")}
    while d.isoformat() in have:
        streak += 1
        d -= timedelta(days=1)
    return {"items": items, "done": sum(1 for q in items if q["done"]), "total": len(items), "all_done": all_done,
            "bloom_days": len(have), "bloom_streak": streak}


BADGES = [
    ("first_drop", "First drop", "Log your first drink.", "Droplet", "water_logs", 1),
    ("hydro_habit", "Hydro habit", "Hit your water goal 3 days in a row.", "Droplets", "hydration_streak_best", 3),
    ("rainmaker", "Rainmaker", "Hit your water goal 7 days in a row.", "CloudRain", "hydration_streak_best", 7),
    ("goal_getter", "Goal getter", "Meet 5 goals.", "Target", "goal_wins", 5),
    ("deep_worker", "Deep worker", "Focus for 5 hours in total.", "Timer", "focus_hours", 5),
    ("shield", "Shield up", "Resist 10 distractions.", "ShieldCheck", "blocks", 10),
    ("scribe", "Scribe", "Write 10 notebook pages.", "PenLine", "journal_entries", 10),
    ("bloom", "Bloom day", "Finish every daily quest in one day.", "Flower2", "quest_days", 1),
    ("gardener", "Gardener", "Finish every daily quest on 5 days.", "Sprout", "quest_days", 5),
    ("treasure", "Treasure hunter", "Open 5 treasure chests.", "Gem", "chests_open", 5),
    ("explorer", "Explorer", "Open 4 different worlds.", "Compass", "worlds_open", 4),
    ("calm_month", "Calm month", "Keep screen time within your goal on 30 days.", "Sun", "calm_days", 30),
    ("full_house", "Full house", f"Meet all {len(ANIMALS)} animals.", "PawPrint", "animals", len(ANIMALS)),
]


def achievements(st: dict, animals_unlocked: int, pts: int = 0) -> list[dict]:
    st = {**st, "water_logs": int((db.one("SELECT COUNT(*) n FROM water") or {"n": 0})["n"]), "animals": animals_unlocked}
    st = {**st, "chests_open": sum(1 for c in CHESTS if st.get(c[3], 0) >= c[4]), "worlds_open": sum(1 for w in WORLDS if pts >= w[2])}
    return [{"key": k, "name": n, "desc": d, "icon": ic, "progress": min(goal, int(st.get(stat, 0))), "goal": goal, "done": st.get(stat, 0) >= goal}
            for k, n, d, ic, stat, goal in BADGES]


def timeline(limit: int = 12) -> list[dict]:
    """Recent milestones, newest first: animals that arrived, goals met, bloom days."""
    ev = []
    names = {k: (n, how) for k, n, _s, _g, how, _h in ANIMALS}
    names.update({k: (n, how) for k, n, _s, _g, how, _w in RESIDENTS})
    for r in db.rows("SELECT key, ts FROM unlocks ORDER BY ts DESC LIMIT ?", (limit,)):
        if r["key"] in names:
            ev.append({"kind": "animal", "key": r["key"], "title": f"{names[r['key']][0]} arrived", "detail": names[r["key"]][1], "ts": r["ts"]})
    for r in db.rows("SELECT w.ts, w.period_key, g.title FROM goal_wins w JOIN goals g ON g.id=w.goal_id ORDER BY w.ts DESC LIMIT ?", (limit,)):
        ev.append({"kind": "goal", "key": "goal", "title": "Goal met", "detail": r["title"], "ts": r["ts"]})
    for r in db.rows("SELECT day, ts FROM quest_days ORDER BY day DESC LIMIT 5"):
        ev.append({"kind": "bloom", "key": "bloom", "title": "Bloom day", "detail": "Every daily quest done.", "ts": r["ts"]})
    ev.sort(key=lambda e: e["ts"], reverse=True)
    return ev[:limit]


WORLDS = [
    ("meadow", "Sunny Meadow", 0, "meadow", "Where every forest begins: rolling grass, wildflowers and a small pond."),
    ("woods", "Whispering Woods", 60, "woods", "Tall pines, mossy paths and shy animals between the trunks."),
    ("lake", "Mirror Lake", 200, "lake", "A wide lake with reeds, lily pads and a wooden pier. Water habits matter most here."),
    ("dunes", "Sun Dunes", 400, "dunes", "Warm sand, cacti and an oasis. Calm, steady days keep it from drying out."),
    ("amber", "Amber Hills", 700, "amber", "Autumn orchards and golden leaves on gentle hills."),
    ("frost", "Frost Peaks", 1100, "frost", "Snowy ridges, frozen ponds and northern lights. Long streaks climb here."),
    ("starlight", "Starlight Isle", 1600, "starlight", "A glowing island under a sky full of stars. For the most patient travellers."),
]
HOME_WORLD = {"meadow": "meadow", "flowers": "meadow", "woods": "woods", "trees": "woods", "pond": "lake", "sky": "frost"}
RESIDENTS = [
    ("pony", "Meadow pony", "goal_wins", 6, "Meet 6 goals.", "meadow"),
    ("boar", "Wild boar", "focus_sessions", 15, "Complete 15 focus sessions.", "woods"),
    ("raccoon", "Raccoon", "journal_entries", 15, "Write 15 notebook pages.", "woods"),
    ("swan", "Swan", "hydration_days", 15, "Reach your water goal on 15 days.", "lake"),
    ("beaver", "Beaver", "focus_hours", 30, "Focus for 30 hours in total.", "lake"),
    ("camel", "Camel", "streak_best", 5, "Stay under your daily screen goal 5 days running.", "dunes"),
    ("fennec", "Fennec fox", "goal_wins", 12, "Meet 12 goals.", "dunes"),
    ("lizard", "Sand lizard", "blocks", 80, "Resist 80 distractions.", "dunes"),
    ("stag", "Great stag", "focus_hours", 50, "Focus for 50 hours in total.", "amber"),
    ("pheasant", "Pheasant", "journal_entries", 30, "Write 30 notebook pages.", "amber"),
    ("badger", "Badger", "goal_wins", 20, "Meet 20 goals.", "amber"),
    ("arctic_fox", "Arctic fox", "streak_best", 8, "Stay under your daily screen goal 8 days running.", "frost"),
    ("snowy_owl", "Snowy owl", "focus_sessions", 40, "Complete 40 focus sessions.", "frost"),
    ("goat", "Mountain goat", "hydration_days", 25, "Reach your water goal on 25 days.", "frost"),
    ("firefly", "Firefly swarm", "calm_days", 30, "Keep screen time within your goal on 30 days.", "starlight"),
    ("bat", "Fruit bat", "streak_best", 14, "Stay under your daily screen goal 14 days running.", "starlight"),
    ("seal", "Seal", "hydration_days", 40, "Reach your water goal on 40 days.", "starlight"),
    ("crab", "Shore crab", "blocks", 150, "Resist 150 distractions.", "starlight"),
]
CHEST_BONUS = 15
CHESTS = [
    ("meadow", "seed_pouch", "Seed pouch", "goal_wins", 1), ("meadow", "dew_jar", "Dew jar", "hydration_days", 3), ("meadow", "clover", "Clover charm", "focus_sessions", 5),
    ("woods", "log_stash", "Hollow-log stash", "journal_entries", 8), ("woods", "mossy", "Mossy chest", "blocks", 20), ("woods", "lamp", "Woodcutter's lamp", "focus_hours", 8),
    ("lake", "casket", "Sunken casket", "hydration_days", 10), ("lake", "pearl", "Pearl", "hydration_streak_best", 5), ("lake", "net", "Fisher's net", "calm_days", 10),
    ("dunes", "urn", "Buried urn", "streak_best", 4), ("dunes", "mirage", "Mirage lamp", "goal_wins", 10), ("dunes", "crate", "Caravan crate", "blocks", 60),
    ("amber", "basket", "Harvest basket", "journal_entries", 25), ("amber", "acorns", "Acorn hoard", "focus_sessions", 25), ("amber", "leaf", "Golden leaf", "calm_days", 20),
    ("frost", "icechest", "Ice chest", "streak_best", 7), ("frost", "aurora", "Aurora shard", "focus_hours", 30), ("frost", "drift", "Snowdrift cache", "hydration_streak_best", 10),
    ("starlight", "moon", "Moon chest", "calm_days", 40), ("starlight", "starmap", "Star map", "journal_entries", 50), ("starlight", "comet", "Comet core", "goal_wins", 30),
]
STAT_NAMES = {"goal_wins": "goals met", "focus_sessions": "focus sessions", "focus_hours": "focus hours", "hydration_days": "water-goal days", "hydration_streak_best": "day water streak",
              "streak_best": "day calm streak", "blocks": "distractions resisted", "journal_entries": "notebook pages", "calm_days": "days within your screen goal"}


def _chests() -> list[tuple]:
    return [(w, k, n, st, t) for w, k, n, st, t in CHESTS]


def sky_mood() -> dict:
    """The sky over every world follows today's screen time: calm when distractions are low, gloomy when they pile up."""
    a, b = hydration._bounds(date.today())
    cls = {"productive": 0, "neutral": 0, "distracting": 0}
    for r in db.rows("SELECT category, SUM(duration_sec) t FROM usage WHERE ts>=? AND ts<? GROUP BY category", (a, b)):
        cls[db.category_class(r["category"])] += int(r["t"] or 0)
    tracked = sum(cls.values())
    goal = int(db.get_setting("daily_goal_minutes") or 480) * 60
    if tracked < 600:
        return {"state": "fresh", "label": "A fresh day", "tip": "Use your devices for a while and the sky will show how the day is going.", "distracting_pct": 0, "tracked_min": tracked // 60}
    share = round(100 * cls["distracting"] / tracked)
    over = tracked > goal
    if over or share >= 45:
        state, label = "gloomy", "Gloomy sky"
        tip = "Over your screen goal today, so clouds are rolling in." if over else f"{share}% of today is distracting, so the sky is clouding over."
    elif share <= 25:
        state, label, tip = "bright", "Bright sky", f"Only {share}% distracting so far. Butterflies are out."
    else:
        state, label, tip = "ok", "Clear sky", f"{share}% distracting so far. Keep it under 25% for a bright sky."
    return {"state": state, "label": label, "tip": tip, "distracting_pct": share, "tracked_min": tracked // 60}


def worlds_view(st: dict, pts: int, unlocked: dict, weather: dict) -> list[dict]:
    out = []
    for key, name, need, biome, blurb in WORLDS:
        chests = [{"key": k, "name": n, "stat": stat, "label": STAT_NAMES[stat], "target": t, "progress": min(t, int(st.get(stat, 0))), "open": st.get(stat, 0) >= t, "bonus": CHEST_BONUS}
                  for w, k, n, stat, t in CHESTS if w == key]
        res = [{"key": k, "name": n, "how": how, "stat": stat, "goal": g, "label": STAT_NAMES[stat], "progress": min(g, int(st.get(stat, 0))), "unlocked": k in unlocked,
                "unlocked_at": unlocked.get(k), "hiding": k in unlocked and weather["state"] == "drought"} for k, n, stat, g, how, w in RESIDENTS if w == key]
        out.append({"key": key, "name": name, "need": need, "biome": biome, "blurb": blurb, "open": pts >= need, "points_to_go": max(0, need - pts),
                    "chests": chests, "chests_open": sum(1 for c in chests if c["open"]), "residents": res,
                    "animals": [a[0] for a in ANIMALS if HOME_WORLD.get(a[5]) == key]})
    return out


def sync(announce: bool = True) -> list[dict]:
    """Record wins and unlock animals. Returns animals unlocked by this call."""
    record_goal_wins()
    try:
        quests()
    except Exception:
        pass
    st = stats()
    have = {r["key"] for r in db.rows("SELECT key FROM unlocks")}
    fresh = []
    for key, name, stat, goal, how, home in ANIMALS:
        if key not in have and st[stat] >= goal:
            db.run("INSERT OR IGNORE INTO unlocks(key, ts) VALUES(?,?)", (key, db.now_iso()))
            fresh.append({"key": key, "name": name})
            if announce:
                bus.publish({"type": "toast", "tone": "good", "title": f"New animal: {name}", "message": "Open your forest to meet it.", "ts": db.now_iso()})
                if db.get_setting("desktop_notifications", True):
                    osdep.desktop_notify("A new animal arrived", f"{name} has moved into your forest.", tone="good")
    for key, name, stat, goal, how, home in RESIDENTS:
        if key not in have and st.get(stat, 0) >= goal:
            db.run("INSERT OR IGNORE INTO unlocks(key, ts) VALUES(?,?)", (key, db.now_iso()))
            fresh.append({"key": key, "name": name})
            if announce:
                bus.publish({"type": "toast", "tone": "good", "title": f"New resident: {name}", "message": "Visit its world to meet it.", "ts": db.now_iso()})
    return fresh


def ecosystem(animals: list[dict], land: dict, weather: dict, today: date | None = None) -> dict:
    """How healthy and balanced the forest is, who eats whom, and what happened in it today."""
    have = {a["key"] for a in animals if a["unlocked"]}
    names = {a["key"]: a["name"] for a in animals}
    tiers = []
    for key, (label, members, note) in ROLES.items():
        present = [m for m in members if m in have]
        tiers.append({"key": key, "name": label, "note": note, "have": len(present), "total": len(members), "members": members, "present": present})
    alive = {"plants": land["trees"] + land["flowers"] + land["bushes"] > 0, "insects": land["flowers"] > 0 or land["trees"] > 3, "fungi": land["mushrooms"] > 0}
    nodes = lambda k: (k in have) or alive.get(k, False)
    web = [{"from": a, "to": b, "verb": v, "from_name": names.get(a, "Mushrooms" if a == "fungi" else a.title()), "to_name": names.get(b, b.title()),
            "active": nodes(a) and nodes(b)} for a, b, v in WEB]
    graz, hunt = len(tiers[1]["present"]), len(tiers[4]["present"])
    if graz == 0 and hunt == 0:
        bal = {"status": "empty", "tip": "Grazers and hunters will find their balance as animals arrive."}
    elif hunt == 0:
        bal = {"status": "no_hunters", "tip": "No hunters yet. Grazers will multiply, so earn a fox or an owl."}
    elif graz == 0:
        bal = {"status": "no_grazers", "tip": "Hunters have nothing to eat. Meet a few goals to welcome rabbits and deer."}
    elif graz > 3 * hunt:
        bal = {"status": "too_many_grazers", "tip": "Plenty of grazers, few hunters. A fox, owl or wolf would restore the balance."}
    elif hunt > graz + 1:
        bal = {"status": "too_many_hunters", "tip": "More hunters than grazers. Welcome a rabbit, deer or mouse to feed them."}
    else:
        bal = {"status": "balanced", "tip": "Grazers and hunters are in balance."}
    bal.update({"grazers": graz, "hunters": hunt})
    filled = sum(1 for t in tiers if t["have"])
    diversity = len(have) / max(1, len(ANIMALS))
    factor = {"balanced": 1.0, "empty": 0.2}.get(bal["status"], 0.55)
    score = round(100 * (0.35 * diversity + 0.25 * (filled / len(tiers)) + 0.15 * factor + 0.25 * min(1.0, weather["score"] / 100)))
    if not have:
        score = min(score, 15 if weather["state"] != "drought" else 5)
    label = "Seedling" if score < 20 else "Fragile" if score < 40 else "Growing" if score < 60 else "Thriving" if score < 80 else "Flourishing"
    import random
    rng = random.Random(f"nature-{(today or date.today()).isoformat()}")
    active = [w for w in web if w["active"] and w["from"] in have or (w["from"] == "fungi" and w["active"])]
    rng.shuffle(active)
    notes, seen = [], set()
    for w in active:
        if w["from"] in seen: continue
        seen.add(w["from"])
        notes.append({"key": w["from"], "text": NOTE_ACTIONS.get(w["verb"], "{a} is out and about.").format(a=w["from_name"])})
        if len(notes) == 4: break
    if weather["state"] == "drought":
        notes.insert(0, {"key": "weather", "text": "The pond is low and the animals are sheltering. Drink some water to bring the rain back."})
    effects = []
    if tiers[0]["have"]: effects.append(f"Pollinators added {land['bonus']['flowers']} extra flowers.")
    if tiers[2]["have"]: effects.append(f"Insect eaters kept {land['bonus']['trees']} more trees healthy.")
    if tiers[1]["have"]: effects.append(f"Grazers spread seeds that grew {land['bonus']['mushrooms']} more mushrooms and bushes.")
    return {"score": score, "label": label, "tiers": tiers, "web": web, "balance": bal, "notes": notes, "effects": effects,
            "species": len(have), "total_species": len(ANIMALS), "season": SEASONS[(today or date.today()).month - 1]}


def snapshot() -> dict:
    fresh = sync()
    st = stats()
    pts = _points(st)
    weather = hydration.moisture()
    thirsty = weather["state"] in ("dry", "drought")
    unlocked = {r["key"]: r["ts"] for r in db.rows("SELECT key, ts FROM unlocks")}
    animals = []
    for key, name, stat, goal, how, home in ANIMALS:
        animals.append({"key": key, "name": name, "how": how, "home": home, "stat": stat, "goal": goal,
                        "progress": min(goal, st[stat]), "unlocked": key in unlocked, "unlocked_at": unlocked.get(key),
                        "hiding": key in unlocked and weather["state"] == "drought", "thirsty": key in unlocked and thirsty})
    lvl = _level(pts)
    land = {"trees": min(34, 2 + pts // 22), "flowers": min(28, st["hydration_days"] * 2 + st["goal_wins"]),
            "pond": 0 if st["hydration_days"] < 2 else 1 if st["hydration_days"] < 6 else 2,
            "bushes": min(14, pts // 40), "level": lvl["index"]}
    L, pond = lvl["index"], land["pond"]
    pol = sum(1 for k in ROLES["pollinators"][1] if k in unlocked)
    ins = sum(1 for k in ROLES["insect_eaters"][1] if k in unlocked)
    gra = sum(1 for k in ROLES["grazers"][1] if k in unlocked)
    base = dict(land)
    land["flowers"] = min(40, land["flowers"] + 2 * pol)
    land["trees"] = min(38, land["trees"] + ins)
    land["bushes"] = min(18, land["bushes"] + gra)
    land["bonus"] = {"flowers": land["flowers"] - base["flowers"], "trees": land["trees"] - base["trees"], "mushrooms": gra * 2 + (land["bushes"] - base["bushes"])}
    land.update({"rocks": min(10, 2 + pts // 60), "mushrooms": min(16, pts // 50 + gra * 2), "lanterns": 0 if L < 2 else min(6, 2 + (L - 2) * 2),
                 "flags": min(6, st["goal_wins"] // 2), "cabin": L >= 3, "bridge": pond >= 2, "campfire": st["focus_sessions"] >= 5,
                 "windmill": L >= 4, "boat": L >= 4 and pond >= 1, "balloon": L >= 5, "path": L >= 3})
    land["items"] = [
        {"key": "pond", "name": "Pond", "have": pond >= 1, "hint": "Reach your water goal on 2 days"},
        {"key": "bridge", "name": "Wooden bridge", "have": land["bridge"], "hint": "Reach your water goal on 6 days"},
        {"key": "lanterns", "name": "Lanterns", "have": land["lanterns"] > 0, "hint": "Grow to a Grove"},
        {"key": "cabin", "name": "Cosy cabin", "have": land["cabin"], "hint": "Grow to a Woodland"},
        {"key": "campfire", "name": "Campfire", "have": land["campfire"], "hint": "Complete 5 focus sessions"},
        {"key": "flags", "name": "Goal flags", "have": land["flags"] > 0, "hint": "Meet 2 goals"},
        {"key": "windmill", "name": "Windmill", "have": land["windmill"], "hint": "Grow to a Forest"},
        {"key": "boat", "name": "Little boat", "have": land["boat"], "hint": "Grow to a Forest with a pond"},
        {"key": "balloon", "name": "Hot-air balloon", "have": land["balloon"], "hint": "Grow to a Wildwood"},
    ]
    g = hydration.summary()
    tips = []
    if weather["state"] in ("dry", "drought"):
        if g["today"]["ml"] == 0:
            tips.append("It is a drought: drink a glass of water to start the rain.")
        else:
            tips.append(f"Drink {max(1, g['today']['glasses_left'])} glass{'es' if g['today']['glasses_left'] != 1 else ''} to bring the rain.")
    locked = [a for a in animals if not a["unlocked"]]
    if locked:
        nxt = max(locked, key=lambda a: a["progress"] / a["goal"])
        tips.append(f"Next up: {nxt['name']} ({nxt['progress']}/{nxt['goal']}). {nxt['how']}")
    eco = ecosystem(animals, land, weather)
    return {"level": lvl, "weather": weather, "land": land, "animals": animals, "ecosystem": eco, "stats": st, "newly": fresh,
            "hydration": {"today_ml": g["today"]["ml"], "goal_ml": g["goal_ml"], "pct": g["today"]["pct"], "streak": g["streak"]},
            "tips": tips, "unlocked_count": sum(1 for a in ANIMALS if a[0] in unlocked), "total_animals": len(ANIMALS),
            "worlds": worlds_view(st, pts, unlocked, weather), "sky": sky_mood(), "residents_total": len(RESIDENTS), "residents_met": sum(1 for r in RESIDENTS if r[0] in unlocked),
            "home_world": {a[0]: HOME_WORLD.get(a[5], "meadow") for a in ANIMALS},
            "quests": quests(), "forecast": hydration.forecast(), "timeline": timeline(),
            "achievements": achievements(st, sum(1 for a in ANIMALS if a[0] in unlocked), pts),
            "growth": {"points": pts, "trees": land["trees"], "flowers": land["flowers"], "bushes": land["bushes"], "ponds": land["pond"],
                       "next_level_in": (lvl["next_at"] - pts) if lvl["next_at"] else 0}}
