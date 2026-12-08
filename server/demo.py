"""Realistic demo data so the dashboard is explorable on a fresh install (and for tests/screenshots)."""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta

from . import db, forest, hydration
from .context import build_context

WORK = [
    ("code.exe", "{f} - peersive - Visual Studio Code", 30),
    ("chrome.exe", "How to debounce a request in Flask - Stack Overflow - Google Chrome", 8),
    ("chrome.exe", "Pull request #214 · acme/api - GitHub - Google Chrome", 9),
    ("chrome.exe", "Design review notes - Google Docs - Google Chrome", 8),
    ("winword.exe", "Quarterly report.docx - Word", 9),
    ("excel.exe", "Budget FY27.xlsx - Excel", 6),
    ("slack.exe", "Slack | #product | Acme", 9),
    ("chrome.exe", "Inbox (6) - you@example.com - Gmail - Google Chrome", 9),
    ("windowsterminal.exe", "pwsh - peersive", 5),
    ("chrome.exe", "Sprint board - Notion - Google Chrome", 5),
]
LEISURE = [
    ("chrome.exe", "(2) lofi beats to relax/study to - YouTube - Google Chrome", 22),
    ("chrome.exe", "Home / X - Google Chrome", 9),
    ("chrome.exe", "Instagram - Google Chrome", 10),
    ("chrome.exe", "r/programming - Reddit - Google Chrome", 8),
    ("chrome.exe", "Netflix - Google Chrome", 12),
    ("spotify.exe", "Spotify Free", 9),
    ("whatsapp.exe", "WhatsApp", 8),
    ("chrome.exe", "Amazon.in: wireless earbuds - Google Chrome", 6),
    ("steam.exe", "Steam", 6),
    ("chrome.exe", "Wikipedia - Google Chrome", 4),
]
FILES = ["tracker.py", "analytics.py", "app.js", "enforce.py", "overview.js", "test_core.py", "README.md"]
BLOCK_NAMES = [("instagram.com", "social"), ("youtube.com", "video"), ("reddit.com", "social"), ("x.com", None), ("netflix.com", "video"), ("tiktok.com", "social")]


def _pick(rng: random.Random, pool: list, prev: int | None = None) -> tuple[str, str, int]:
    """Pick the next thing to do."""
    if prev is not None and rng.random() < 0.4:
        i = (prev + rng.choice([1, 1, 2])) % len(pool)
    else:
        i = rng.choices(range(len(pool)), weights=[p[2] for p in pool])[0]
    exe, title, _ = pool[i]
    return exe, title.replace("{f}", rng.choice(FILES)), i


def _insert(c, start: datetime, dur: int, exe: str, title: str) -> None:
    ctx = build_context(exe, title)
    start = start.replace(microsecond=0)
    while dur > 0:
        room = max(1, int((start.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1) - start).total_seconds()))
        d = min(dur, room)
        end = start + timedelta(seconds=d)
        c.execute(
            "INSERT INTO usage(ts,end_ts,app_exe,app_display,activity,website,category,is_website,duration_sec,source) VALUES(?,?,?,?,?,?,?,?,?,'demo')",
            (start.strftime(db.ISO), end.strftime(db.ISO), ctx.app_exe, ctx.app_display, title, ctx.website, ctx.category,
             1 if ctx.website else 0, d))
        start, dur = end, dur - d


def _kv_get(c=None):
    r = (c.execute("SELECT value FROM settings WHERE key='_demo_baseline'").fetchone() if c is not None else db.one("SELECT value FROM settings WHERE key='_demo_baseline'"))
    return json.loads(r["value"]) if r and r["value"] else None


def _kv_set(v) -> None:
    with db.conn() as c:
        if v is None:
            c.execute("DELETE FROM settings WHERE key='_demo_baseline'")
        else:
            c.execute("INSERT INTO settings(key,value) VALUES('_demo_baseline',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(v),))


def _baseline() -> dict:
    """What the derived tables held before the sample data was loaded, so clearing it can put everything back exactly."""
    return {
        "unlocks": [r["key"] for r in db.rows("SELECT key FROM unlocks")],
        "goal_wins": [r["id"] for r in db.rows("SELECT id FROM goal_wins")],
        "quest_days": [r["day"] for r in db.rows("SELECT day FROM quest_days")],
        "daily_seen": [r["day"] for r in db.rows("SELECT day FROM daily_seen")],
        "wisdom_saved": [[r["kind"], r["item_id"]] for r in db.rows("SELECT kind, item_id FROM wisdom_saved")],
        "wisdom_feedback_max": int((db.one("SELECT COALESCE(MAX(id),0) m FROM wisdom_feedback") or {"m": 0})["m"]),
    }


def seed_demo(days: int = 45, seed: int = 7) -> dict:
    if not has_demo() and _kv_get() is None:
        _kv_set(_baseline())
    rng = random.Random(seed)
    now = datetime.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    n_seg = n_block = n_focus = 0
    with db.conn() as c:
        for back in range(days - 1, -1, -1):
            day = today - timedelta(days=back)
            weekend = day.weekday() >= 5
            blocks = [(11.0, 14.0, 0.55), (15.0, 19.0, 0.5), (20.5, 23.5, 0.7)] if weekend else \
                     [(9.0, 13.0, 0.18), (14.0, 18.5, 0.22), (20.0, 23.0, 0.6)]
            if rng.random() < 0.15:
                blocks = [(10.0, 12.0, 0.4), (21.0, 23.0, 0.7)]
            if back == 0:
                nh = now.hour + now.minute / 60
                blocks = [(max(0.2, nh - 6.0), nh, 0.25)]
            prev_pool, prev_i = None, None
            for (h0, h1, pd) in blocks:
                t = day + timedelta(hours=h0 + rng.uniform(-0.25, 0.4))
                end = day + timedelta(hours=h1 + rng.uniform(-0.3, 0.3))
                while t < end and t < now:
                    p_leisure = 0.55 * pd + 0.45 * (1.0 if prev_pool is LEISURE else 0.0)
                    pool = LEISURE if rng.random() < p_leisure else WORK
                    exe, title, idx = _pick(rng, pool, prev_i if pool is prev_pool else None)
                    prev_pool, prev_i = pool, idx
                    dur = int(max(60, min(rng.lognormvariate(5.9, 0.7), 2400)))
                    if t + timedelta(seconds=dur) > now:
                        dur = int((now - t).total_seconds())
                        if dur < 30:
                            break
                    _insert(c, t, dur, exe, title)
                    n_seg += 1
                    if pool is LEISURE and not weekend and h0 < 19 and rng.random() < 0.35:
                        name, pack = rng.choice(BLOCK_NAMES)
                        ts = (t + timedelta(seconds=min(dur, 20))).strftime(db.ISO)
                        c.execute("INSERT INTO events(ts,kind,payload,source) VALUES(?,?,?,'demo')",
                                  (ts, "block", json.dumps({"name": name, "source": "blocklist", "pack": pack, "action": "redirected"}), ))
                        n_block += 1
                    t += timedelta(seconds=dur + rng.randint(20, 600))
            if not weekend:
                grow = (days - 1 - back) / max(1, days - 1)
                for _ in range(rng.choice([0, 1, 1, 2] if grow < 0.5 else [1, 2, 2, 3] if grow < 0.8 else [2, 2, 3, 3])):
                    start = day + timedelta(hours=rng.choice([9.5, 10.25, 14.5, 16.0]))
                    if start >= now:
                        continue
                    planned = rng.choice([25, 25, 50, 50, 90])
                    done = rng.random() < max(0.35, 0.96 - 0.0045 * (planned - 25) - (0.22 if start.hour >= 16 else 0.0) + (0.04 if start.hour < 11 else 0.0))
                    actual = planned * 60 if done else int(planned * 60 * rng.uniform(0.3, 0.8))
                    c.execute("INSERT INTO focus_sessions(start_ts,end_ts,planned_min,actual_sec,completed,blocks,label,source) VALUES(?,?,?,?,?,?,?,'demo')",
                              (start.strftime(db.ISO), (start + timedelta(seconds=actual)).strftime(db.ISO), planned, actual, 1 if done else 0,
                               rng.randint(0, 3), rng.choice(["Deep work", "Write spec", "Code review", "Study"])))
                    n_focus += 1
    n_idle = _seed_idle(rng, days)
    n_water = _seed_water(rng, days)
    _seed_wellbeing(rng, days)
    n_pages = _seed_notebook(rng, days)
    _seed_wisdom(rng, days)
    forest.sync(announce=False)
    return {"segments": n_seg, "blocks": n_block, "focus_sessions": n_focus, "days": days, "water": n_water, "pages": n_pages, "idle": n_idle}


def _seed_wellbeing(rng: random.Random, days: int) -> None:
    """Breathing, eye rests, stretches, walks, mood and sleep for the demo days, busier on days that went well."""
    now = datetime.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    with db.conn() as c:
        for back in range(days - 1, -1, -1):
            day = today - timedelta(days=back)
            good = rng.random()
            if rng.random() < 0.12:
                continue
            def add(kind, hour, seconds=0, value=None):
                ts = day + timedelta(hours=hour, minutes=rng.randint(0, 40))
                if ts < now:
                    c.execute("INSERT INTO wellbeing_log(ts,kind,seconds,value,note,source) VALUES(?,?,?,?,?,'demo')", (ts.strftime(db.ISO), kind, seconds, value, ""))
            for h in rng.sample([9, 10, 11, 13, 14, 15, 16, 17], k=int(1 + good * 4)):
                add("eyes", h, 20)
            for h in rng.sample([10, 12, 15, 17], k=int(good * 3)):
                add("stretch", h, rng.choice([75, 90]))
            for h in rng.sample([9, 13, 16, 20], k=int(good * 3)):
                add("breathe", h, rng.choice([60, 120, 180]))
            if rng.random() < 0.35 + 0.3 * good:
                add("walk", rng.choice([12, 13, 18]), rng.choice([600, 900, 1200]))
            add("mood", 21, 0, max(1, min(5, round(2.2 + 2.4 * good + rng.uniform(-.6, .6)))))
            add("sleep", 8, 0, round(5.6 + 2.6 * rng.random(), 1))


def _seed_wisdom(rng: random.Random, days: int) -> None:
    """A person who keeps nature, calm and focus items and skips most of the rest, so the Daily taste model has something to learn."""
    from . import wisdom
    like = {"nature": 0.6, "calm": 0.5, "focus": 0.45}
    start = datetime.now() - timedelta(days=days)
    with db.conn() as c:
        for d in range(days):
            for kind, src in (("quote", wisdom.QUOTES), ("story", wisdom.STORIES)):
                if rng.random() < 0.55:
                    continue
                i = rng.randrange(len(src)); th = src[i][2] if kind == "quote" else src[i][1]
                p = like.get(th, 0.12)
                r = 1.0 if rng.random() < p else (0.0 if rng.random() < 0.6 else 0.25)
                ts = (start + timedelta(days=d, hours=8, minutes=rng.randrange(60))).strftime(db.ISO)
                c.execute("INSERT INTO wisdom_feedback(ts,kind,item_id,theme,reward,source) VALUES(?,?,?,?,?,'demo')", (ts, kind, i, th, r))


def _seed_idle(rng: random.Random, days: int) -> int:
    """A lunch break, a coffee gap or two and the odd longer step-away on most weekdays."""
    now = datetime.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    n = 0
    with db.conn() as c:
        for back in range(days):
            day = today - timedelta(days=back)
            if day.weekday() >= 5 and rng.random() < 0.6:
                continue
            gaps = [(rng.uniform(12.3, 13.2), rng.randint(25, 55))]
            gaps += [(rng.uniform(9.8, 17.5), rng.randint(6, 18)) for _ in range(rng.choice([0, 1, 2, 3]))]
            if rng.random() < 0.3:
                gaps.append((rng.uniform(17.5, 21.0), rng.randint(20, 70)))
            for hr, mins in gaps:
                start = day + timedelta(hours=hr)
                end = start + timedelta(minutes=mins)
                if end >= now:
                    continue
                c.execute("INSERT INTO idle_periods(start_ts,end_ts,duration_sec,during_focus,source) VALUES(?,?,?,?,'demo')",
                          (start.strftime(db.ISO), end.strftime(db.ISO), mins * 60, 1 if rng.random() < 0.08 else 0))
                n += 1
    return n


def _seed_water(rng: random.Random, days: int) -> int:
    """A believable hydration history: you drink at habitual times (morning, with meals, mid-afternoon, evening), most days reach the goal and a few are thirsty."""
    goal, n = hydration.goal_ml(), 0
    now = datetime.now()
    habit = [7.8, 10.3, 12.7, 15.0, 17.3, 19.6]
    with db.conn() as c:
        for back in range(min(days, 60) - 1, -1, -1):
            day = (now - timedelta(days=back)).replace(hour=0, minute=0, second=0, microsecond=0)
            thirsty = rng.random() >= 0.72
            target = goal * (rng.uniform(0.35, 0.8) if thirsty else rng.uniform(1.0, 1.25))
            if back == 0:
                target = goal * 0.55
            total = 0
            for hr in habit:
                if total >= target:
                    break
                if rng.random() < (0.55 if thirsty else 0.93):
                    ts = day + timedelta(hours=hr + rng.uniform(-0.4, 0.5))
                    if ts > now:
                        break
                    ml = rng.choice([330, 500, 500, 600]) if not thirsty else rng.choice([200, 250, 250])
                    c.execute("INSERT INTO water(ts, ml, source) VALUES(?,?,'demo')", (ts.strftime(db.ISO), ml))
                    total, n = total + ml, n + 1
    return n


PAGES = [
    ("Shipped the tracker", "Good deep-work morning. Phone stayed in the other room and it really helped.\n\n- [x] Finish the segment splitter\n- [x] Review PR\n- [ ] Write the release notes", ["work", "wins"], 5),
    ("Scrolling again", "Lost an hour to videos after lunch. The block screen kicked in and I actually went for a walk.", ["distraction", "reset"], 3),
    ("Quiet Sunday", "Read for two hours, cooked, called home. Barely touched the laptop.", ["rest", "family"], 5),
    ("Planning the week", "Three things matter: finish the spec, ship the beta, sleep properly.", ["planning"], 4),
    ("Low energy", "Slept badly. Kept sessions short and still got the important thing done.", ["health"], 2),
    ("Gratitude", "Grateful for: a clear head, good coffee, the neighbour's dog.", ["gratitude"], 4),
]


THEMES = {
    "work": (["Good deep-work morning. Phone stayed in the other room and it really helped.", "Shipped the feature and cleared the review queue before lunch.", "Long focused stretch on the spec. The outline finally clicked.",
              "Pair-debugged the sync bug and fixed it with a tiny change.", "Wrote the release notes and closed three tickets."], ["work", "wins"]),
    "distraction": (["Lost an hour to videos after lunch. The block screen kicked in and I walked outside.", "Scrolled through feeds far too long. Need the phone out of reach.",
                     "Kept opening social tabs between tasks and nothing got finished.", "Drifted into shopping sites twice. Frustrating afternoon."], ["distraction", "reset"]),
    "rest": (["Read for two hours, cooked, called home. Barely touched the laptop.", "Slow Sunday with a long walk and a good book.", "Cooked with family and slept early. Felt rested."], ["rest", "family"]),
    "planning": (["Three things matter this week: finish the spec, ship the beta, sleep properly.", "Mapped the sprint and picked the two tasks that matter most.", "Planned the month and wrote down what I will say no to."], ["planning"]),
    "health": (["Slept badly. Kept sessions short and still got the important thing done.", "Drank more water and stretched between meetings. Head felt clearer.", "Went for a run before work and the whole day felt easier."], ["health"]),
    "learning": (["Studied the new framework for an hour and built a small demo.", "Read two chapters on databases and took notes.", "Watched a talk on habits and tried one idea straight away."], ["learning", "ideas"]),
    "gratitude": (["Grateful for a clear head, good coffee and the neighbour's dog.", "Thankful for a quiet evening and a kind message from a friend."], ["gratitude"]),
}


def _seed_notebook(rng: random.Random, days: int) -> int:
    """About 40 pages."""
    now = datetime.now()
    n = 0
    with db.conn() as c:
        for back in range(1, min(days, 45)):
            if rng.random() > 0.8:
                continue
            day = (now - timedelta(days=back)).strftime("%Y-%m-%d")
            rows = c.execute("SELECT category, SUM(duration_sec) s FROM usage WHERE ts>=? AND ts<? GROUP BY category", (day + "T00:00:00", day + "T23:59:59")).fetchall()
            tot = sum(int(r["s"] or 0) for r in rows) or 1
            dist = sum(int(r["s"] or 0) for r in rows if db.category_class(r["category"]) == "distracting") / tot
            prod = sum(int(r["s"] or 0) for r in rows if db.category_class(r["category"]) == "productive") / tot
            if dist > 0.3:
                theme = rng.choice(["distraction", "distraction", "health", "gratitude"])
            elif prod > 0.5:
                theme = rng.choice(["work", "work", "work", "planning", "learning"])
            else:
                theme = rng.choice(["rest", "planning", "learning", "health", "gratitude"])
            lines, tags = THEMES[theme]
            body = " ".join(rng.sample(lines, k=min(len(lines), rng.choice([1, 2, 2]))))
            title = {"work": "Shipping day", "distraction": "Scrolling again", "rest": "Quiet day", "planning": "Planning the week", "health": "Body check", "learning": "Learning log", "gratitude": "Gratitude"}[theme]
            mood = int(min(5, max(1, round(3.4 + 2.2 * (prod - dist) + rng.gauss(0, 0.45)))))
            ts = now.strftime(db.ISO)
            c.execute("INSERT INTO journal_entries(day,title,body,mood,tags,pinned,created_at,updated_at,source) VALUES(?,?,?,?,?,?,?,?,'demo')",
                      (day, title, body, mood, json.dumps(tags), 1 if n == 3 else 0, ts, ts))
            n += 1
    return n


def clear_demo() -> dict:
    """Remove the sample data and everything that was derived from it (animals, chests, bloom days, wins, taste..."""
    with db.conn() as c:
        a = c.execute("DELETE FROM usage WHERE source='demo'").rowcount
        b = c.execute("DELETE FROM events WHERE source='demo'").rowcount
        d = c.execute("DELETE FROM focus_sessions WHERE source='demo'").rowcount
        for t in ("water", "wellbeing_log", "idle_periods", "journal_entries", "goal_wins"):
            c.execute(f"DELETE FROM {t} WHERE source='demo'")
        base = _kv_get(c)
        if isinstance(base, dict):
            def keep(table: str, col: str, vals: list) -> None:
                if not vals:
                    c.execute(f"DELETE FROM {table}")
                    return
                c.execute(f"DELETE FROM {table} WHERE {col} NOT IN ({','.join('?' * len(vals))})", vals)
            keep("unlocks", "key", base.get("unlocks", []))
            keep("goal_wins", "id", base.get("goal_wins", []))
            keep("quest_days", "day", base.get("quest_days", []))
            keep("daily_seen", "day", base.get("daily_seen", []))
            c.execute("DELETE FROM wisdom_feedback WHERE id>? AND source='demo'", (int(base.get("wisdom_feedback_max", 0)),))
            c.execute("DELETE FROM wisdom_feedback WHERE source='demo'")
            saved = {tuple(x) for x in base.get("wisdom_saved", [])}
            for r in c.execute("SELECT kind, item_id FROM wisdom_saved").fetchall():
                if (r["kind"], r["item_id"]) not in saved:
                    c.execute("DELETE FROM wisdom_saved WHERE kind=? AND item_id=?", (r["kind"], r["item_id"]))
        else:
            for t in ("unlocks", "goal_wins", "quest_days", "wisdom_feedback"):
                c.execute(f"DELETE FROM {t}" + (" WHERE source='demo'" if t == "wisdom_feedback" else ""))
    _kv_set(None)
    forest.sync(announce=False)
    try:
        from . import ml
        ml.reset()
    except Exception:
        pass
    return {"usage": a, "events": b, "focus_sessions": d}


def has_demo() -> bool:
    r = db.one("SELECT COUNT(*) n FROM usage WHERE source='demo'")
    return bool(r and r["n"])
