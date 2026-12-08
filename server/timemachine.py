"""Digital Time Machine: put any two days side by side, and see a whole year of days as a calendar heatmap."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from . import analytics, db, hydration, wellbeing

METRICS = {
    "screen": ("Screen time", "h", "lower"), "productive": ("Productive time", "h", "higher"), "distracting": ("Distracting time", "h", "lower"),
    "focus": ("Focus sessions", "min", "higher"), "score": ("Focus score", "pts", "higher"), "water": ("Water", "ml", "higher"),
    "blocks": ("Blocked attempts", "", "lower"), "wellbeing": ("Wellbeing score", "pts", "higher"),
}


def _iso(d: date) -> str:
    return datetime(d.year, d.month, d.day).strftime(db.ISO)


def day_stats(start: date, end: date) -> dict[str, dict]:
    """Everything per day between start and end (inclusive) in a handful of queries."""
    s, e = _iso(start), _iso(end + timedelta(days=1))
    cls: dict = {}
    days: dict[str, dict] = {}

    def day(d: str) -> dict:
        return days.setdefault(d, {"seconds": 0, "productive": 0, "neutral": 0, "distracting": 0, "switches": 0, "blocks": 0, "focus_min": 0, "focus_sessions": 0,
                                   "water_ml": 0, "first": None, "last": None})
    for r in db.rows("SELECT substr(ts,1,10) d, category, SUM(duration_sec) s, COUNT(*) n FROM usage WHERE ts>=? AND ts<? GROUP BY d, category", (s, e)):
        c = cls.get(r["category"])
        if c is None:
            c = cls[r["category"]] = db.category_class(r["category"] or "")
        x = day(r["d"])
        x["seconds"] += int(r["s"] or 0)
        x[c] += int(r["s"] or 0)
        x["switches"] += int(r["n"] or 0)
    for r in db.rows("SELECT substr(ts,1,10) d, MIN(substr(ts,12,5)) a, MAX(substr(COALESCE(end_ts, ts),12,5)) b FROM usage WHERE ts>=? AND ts<? GROUP BY d", (s, e)):
        day(r["d"])["first"], day(r["d"])["last"] = r["a"], r["b"]
    for r in db.rows("SELECT substr(ts,1,10) d, COUNT(*) n FROM events WHERE kind='block' AND ts>=? AND ts<? GROUP BY d", (s, e)):
        if r["d"] in days:
            days[r["d"]]["blocks"] = int(r["n"])
    for r in db.rows("SELECT substr(start_ts,1,10) d, COALESCE(SUM(actual_sec),0) sec, COUNT(*) n FROM focus_sessions WHERE start_ts>=? AND start_ts<? GROUP BY d", (s, e)):
        if r["d"] in days:
            days[r["d"]]["focus_min"], days[r["d"]]["focus_sessions"] = round(int(r["sec"]) / 60), int(r["n"])
    water = {r["d"]: int(round(r["t"])) for r in db.rows(f"SELECT substr(ts,1,10) d, COALESCE(SUM({hydration._CREDIT}),0) t FROM water WHERE ts>=? AND ts<? GROUP BY d", (s, e))}
    wb = wellbeing.per_day(start, end)
    goal = hydration.goal_ml()
    for d in set(days) | set(water) | set(wb):
        x = day(d)
        x["water_ml"] = water.get(d, 0)
        w = wb.get(d, {})
        x["wellbeing"] = wellbeing.score_from({k: w.get(k, 0) for k in wellbeing.TARGETS}, x["water_ml"], goal, w.get("mood") is not None)["value"] if (w or water.get(d)) else None
        x["mood"], x["sleep"] = w.get("mood"), w.get("sleep")
        sc = analytics.focus_score(x["seconds"], x["productive"], x["neutral"], x["blocks"], x["focus_min"], 1)
        x["score"] = sc["value"] if sc else None
    return {d: v for d, v in days.items() if v["seconds"] or v["water_ml"] or v["wellbeing"]}


def _metric_value(metric: str, x: dict):
    if metric in ("screen", "productive", "distracting"):
        sec = x["seconds"] if metric == "screen" else x[metric]
        return round(sec / 3600, 2) if x["seconds"] else None
    if metric == "focus":
        return x["focus_min"] if x["seconds"] else None
    if metric == "score":
        return x["score"]
    if metric == "water":
        return x["water_ml"] if x["water_ml"] else None
    if metric == "blocks":
        return x["blocks"] if x["seconds"] else None
    if metric == "wellbeing":
        return x.get("wellbeing")
    return None


def heatmap(metric: str, start: date, end: date) -> dict:
    metric = metric if metric in METRICS else "screen"
    stats = day_stats(start, end)
    vals = {d: _metric_value(metric, x) for d, x in stats.items()}
    nz = sorted(v for v in vals.values() if v)
    cut = [nz[int(len(nz) * q)] for q in (0.25, 0.5, 0.75)] if len(nz) >= 4 else ([nz[len(nz) // 2]] * 3 if nz else [0, 0, 0])
    out = []
    d = start
    while d <= end:
        k = d.isoformat()
        v = vals.get(k)
        level = 0 if v is None else 1 if v <= cut[0] else 2 if v <= cut[1] else 3 if v <= cut[2] else 4
        if v == 0:
            level = 0
        out.append({"date": k, "value": v, "level": level})
        d += timedelta(days=1)
    have = [x for x in out if x["value"] is not None]
    if len(have) > 1:
        have = [x for x in have if x["date"] != date.today().isoformat()]
    wd = defaultdict(list)
    for x in have:
        wd[date.fromisoformat(x["date"]).weekday()].append(x["value"])
    label, unit, better = METRICS[metric]
    best = (max if better == "higher" else min)(have, key=lambda x: x["value"], default=None)
    worst = (min if better == "higher" else max)(have, key=lambda x: x["value"], default=None)
    return {"metric": metric, "label": label, "unit": unit, "better": better, "from": start.isoformat(), "to": end.isoformat(), "days": out,
            "tracked_days": len(have), "avg": round(sum(x["value"] for x in have) / len(have), 2) if have else None, "max": max((x["value"] for x in have), default=None),
            "best": best, "worst": worst, "weekday_avg": [round(sum(wd[i]) / len(wd[i]), 2) if wd.get(i) else None for i in range(7)], "cuts": cut}


def _detail(d: date, upto: datetime | None = None) -> dict:
    """One day in full. upto cuts the day off at a time of day (used to compare 'at this time')."""
    s = _iso(d)
    e = upto.strftime(db.ISO) if upto else _iso(d + timedelta(days=1))
    cls: dict = {}
    hours = {"productive": [0] * 24, "neutral": [0] * 24, "distracting": [0] * 24}
    per_cat: dict[str, int] = defaultdict(int)
    apps: dict[str, list] = {}
    sites: dict[str, list] = {}
    total = 0
    for r in db.rows("SELECT CAST(substr(ts,12,2) AS INTEGER) h, category, app_display, website, SUM(duration_sec) s FROM usage WHERE ts>=? AND ts<? GROUP BY h, category, app_display, website", (s, e)):
        c = cls.get(r["category"])
        if c is None:
            c = cls[r["category"]] = db.category_class(r["category"] or "")
        sec = int(r["s"] or 0)
        total += sec
        hours[c][r["h"]] += sec
        per_cat[r["category"] or "Uncategorized"] += sec
        if r["app_display"] and r["app_display"].lower() not in analytics.BROWSER_NAMES:
            a = apps.setdefault(r["app_display"], [0, c])
            a[0] += sec
        if r["website"]:
            w = sites.setdefault(r["website"], [0, c])
            w[0] += sec
    prod, neu, dis = (sum(hours[k]) for k in ("productive", "neutral", "distracting"))
    st = day_stats(d, d).get(d.isoformat()) or {"seconds": 0, "productive": 0, "neutral": 0, "distracting": 0, "switches": 0, "blocks": 0, "focus_min": 0, "focus_sessions": 0, "water_ml": 0,
                                                  "first": None, "last": None, "score": None, "wellbeing": None, "mood": None, "sleep": None}
    if upto:
        st = {**st, "seconds": total, "productive": prod, "neutral": neu, "distracting": dis}
    cum, run = [], 0
    for h in range(24):
        run += hours["productive"][h] + hours["neutral"][h] + hours["distracting"][h]
        cum.append(round(run / 60))
    top = lambda t: [{"name": k, "seconds": v[0], "class": v[1]} for k, v in sorted(t.items(), key=lambda kv: -kv[1][0])[:8]]  # noqa: E731
    return {"date": d.isoformat(), "weekday": d.strftime("%A"), "stats": st, "hours": hours, "cumulative_min": cum, "per_category": dict(per_cat),
            "top_apps": top(apps), "top_sites": top(sites), "total": total}


def _dur(sec: float) -> str:
    sec = abs(int(sec))
    h, m = sec // 3600, (sec % 3600) // 60
    return f"{h}h {m:02d}m" if h else f"{m}m"


def _delta(a: float, b: float) -> dict:
    d = a - b
    return {"a": a, "b": b, "diff": d, "pct": round(100 * d / b) if b else None}


def compare(a: date, b: date) -> dict:
    """a is the day you look at, b the day it is compared with."""
    now = datetime.now()
    live = a == now.date()
    A = _detail(a)
    cut = None
    if live:
        cut = datetime(b.year, b.month, b.day, now.hour, now.minute, now.second)
        B_same = _detail(b, cut)
    B = _detail(b)
    sa, sb = A["stats"], B["stats"]
    metrics = {k: _delta(sa[k], sb[k]) for k in ("seconds", "productive", "neutral", "distracting", "focus_min", "focus_sessions", "blocks", "water_ml", "switches")}
    for k in ("score", "wellbeing", "mood", "sleep"):
        metrics[k] = _delta(sa.get(k) or 0, sb.get(k) or 0) if (sa.get(k) is not None or sb.get(k) is not None) else None
    same_time = None
    if live:
        sbs = B_same["stats"]
        same_time = {"at": now.strftime("%H:%M"), "b_seconds": B_same["total"], "a_seconds": A["total"], "b_productive": sbs["productive"], "a_productive": sa["productive"],
                     "b_distracting": sbs["distracting"], "a_distracting": sa["distracting"], "diff_seconds": A["total"] - B_same["total"]}
    cats = []
    for k in set(A["per_category"]) | set(B["per_category"]):
        x, y = A["per_category"].get(k, 0), B["per_category"].get(k, 0)
        cats.append({"name": k, "a": x, "b": y, "diff": x - y, "class": db.category_class(k)})
    cats.sort(key=lambda r: -max(r["a"], r["b"]))
    apps = {}
    for tag, D in (("a", A), ("b", B)):
        for r in D["top_apps"]:
            apps.setdefault(r["name"], {"name": r["name"], "a": 0, "b": 0, "class": r["class"]})[tag] = r["seconds"]
    apps = sorted(apps.values(), key=lambda r: -max(r["a"], r["b"]))[:8]
    sites = {}
    for tag, D in (("a", A), ("b", B)):
        for r in D["top_sites"]:
            sites.setdefault(r["name"], {"name": r["name"], "a": 0, "b": 0, "class": r["class"]})[tag] = r["seconds"]
    sites = sorted(sites.values(), key=lambda r: -max(r["a"], r["b"]))[:8]
    hl = highlights(A, B, cats, live, same_time)
    return {"a": A, "b": B, "metrics": metrics, "same_time": same_time, "categories": cats[:10], "apps": apps, "sites": sites, "highlights": hl, "verdict": verdict(A, B, same_time),
            "live": live, "hour_now": now.hour if live else None}


def verdict(A: dict, B: dict, same: dict | None) -> dict:
    sa, sb = A["stats"], B["stats"]
    if not sa["seconds"] and not sb["seconds"]:
        return {"tone": "info", "title": "Nothing recorded on either day", "detail": "Pick days with some activity to compare."}
    if not sa["seconds"]:
        return {"tone": "info", "title": "Nothing recorded on the first day yet", "detail": "Once Peersive has tracked something you will see the comparison here."}
    if not sb["seconds"]:
        return {"tone": "info", "title": "Nothing to compare with", "detail": "The other day has no tracked time."}
    ref = same["b_seconds"] if same else sb["seconds"]
    if same and (ref < 1800 or sa["seconds"] < 1800):
        return {"tone": "info", "title": "Too early to say", "detail": f"Not enough of either day is recorded up to {same['at']} to compare fairly. Check back later today."}
    ref_dist = same["b_distracting"] if same else sb["distracting"]
    ref_prod = same["b_productive"] if same else sb["productive"]
    a_share = sa["productive"] / sa["seconds"]
    b_share = (ref_prod / ref) if ref else 0
    d_dist = (sa["distracting"] - ref_dist) / 60
    d_share = (a_share - b_share) * 100
    when = f" by {same['at']}" if same else ""
    if d_share >= 5 and d_dist <= 5:
        return {"tone": "good", "title": "A more focused day", "detail": f"{round(d_share)} points more of your time went to productive things{when}, with {_dur(abs(d_dist) * 60)} {'less' if d_dist < 0 else 'more'} distraction."}
    if d_share <= -5 or (d_dist >= 20 and d_share < 5):
        return {"tone": "warn", "title": "A more scattered day", "detail": f"{_dur(abs(d_dist) * 60)} {'more' if d_dist >= 0 else 'less'} distracting time{when}, and productive share is {abs(round(d_share))} points {'down' if d_share < 0 else 'up'}."}
    return {"tone": "info", "title": "About the same", "detail": f"The two days look alike{when}: similar total time and a similar mix."}


def highlights(A: dict, B: dict, cats: list, live: bool, same: dict | None) -> list[dict]:
    out = []
    sa, sb = A["stats"], B["stats"]
    if same:
        ds = same["diff_seconds"]
        if abs(ds) >= 600:
            out.append({"tone": "bad" if ds > 0 else "good", "text": f"By {same['at']} you have used the screen for {_dur(ds)} {'more' if ds > 0 else 'less'} than at the same time on {B['weekday']}."})
    elif sa["seconds"] and sb["seconds"] and abs(sa["seconds"] - sb["seconds"]) >= 900:
        d = sa["seconds"] - sb["seconds"]
        out.append({"tone": "bad" if d > 0 else "good", "text": f"{_dur(d)} {'more' if d > 0 else 'less'} total screen time than {B['weekday']}."})
    for name, key, good_when_more in (("productive time", "productive", True), ("distracting time", "distracting", False)):
        d = sa[key] - (same[f"b_{key}"] if same else sb[key])
        if abs(d) >= 900:
            out.append({"tone": "good" if (d > 0) == good_when_more else "bad", "text": f"{_dur(d)} {'more' if d > 0 else 'less'} {name}."})
    movers = sorted([c for c in cats if abs(c["diff"]) >= 900], key=lambda c: -abs(c["diff"]))[:2]
    for c in movers:
        up = c["diff"] > 0
        out.append({"tone": ("bad" if up else "good") if c["class"] == "distracting" else ("good" if up else "info") if c["class"] == "productive" else "info",
                    "text": f"{c['name']}: {_dur(c['diff'])} {'more' if up else 'less'}."})
    if sa["first"] and sb["first"]:
        m = lambda t: int(t[:2]) * 60 + int(t[3:5])  # noqa: E731
        d = m(sa["first"]) - m(sb["first"])
        if abs(d) >= 30:
            out.append({"tone": "info", "text": f"You started {abs(d)} minutes {'later' if d > 0 else 'earlier'} ({sa['first']} against {sb['first']})."})
    if sa["focus_min"] != sb["focus_min"] and not live:
        d = sa["focus_min"] - sb["focus_min"]
        if abs(d) >= 10:
            out.append({"tone": "good" if d > 0 else "info", "text": f"{abs(d)} minutes {'more' if d > 0 else 'less'} in focus sessions."})
    if abs(sa["blocks"] - sb["blocks"]) >= 3 and not live:
        out.append({"tone": "good" if sa["blocks"] < sb["blocks"] else "bad", "text": f"{abs(sa['blocks'] - sb['blocks'])} {'fewer' if sa['blocks'] < sb['blocks'] else 'more'} blocked attempts."})
    if abs(sa["water_ml"] - sb["water_ml"]) >= 400 and not live:
        out.append({"tone": "good" if sa["water_ml"] > sb["water_ml"] else "info", "text": f"{abs(sa['water_ml'] - sb['water_ml'])} ml {'more' if sa['water_ml'] > sb['water_ml'] else 'less'} water."})
    return out[:7]
