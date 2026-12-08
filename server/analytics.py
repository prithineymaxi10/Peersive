"""Aggregation, scoring, insights and achievements. Everything is computed from the usage table."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta

from . import categories as cats
from . import db

DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FULL = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday", "Fri": "Friday", "Sat": "Saturday", "Sun": "Sunday"}
BROWSER_NAMES = {"chrome", "edge", "firefox", "brave", "opera", "vivaldi", "safari", "arc", "chromium"}


def fmt_dur(sec: float) -> str:
    sec = int(sec or 0)
    h, m = sec // 3600, (sec % 3600) // 60
    if h and m:
        return f"{h}h {m}m"
    if h:
        return f"{h}h"
    if m:
        return f"{m}m"
    return f"{sec}s" if sec else "0m"


def _dt(d: date) -> str:
    return datetime(d.year, d.month, d.day).strftime(db.ISO)


def window(period: str, anchor: date) -> tuple[date, date, date, date]:
    """(start, end_exclusive, prev_start, prev_end_exclusive)"""
    days = DAYS.get(period, 1)
    start = anchor - timedelta(days=days - 1)
    end = anchor + timedelta(days=1)
    return start, end, start - timedelta(days=days), start


def _class_of(cache: dict, category: str) -> str:
    c = cache.get(category)
    if c is None:
        c = cache[category] = db.category_class(category)
    return c


def focus_score(total: int, prod: int, neutral: int, blocks: int, focus_min: float, days: int) -> dict | None:
    if total <= 0:
        return None
    base = 100.0 * (prod + 0.5 * neutral) / total
    d = max(1, days)
    penalty = min(20.0, 2.0 * blocks / d)
    bonus = min(10.0, (focus_min / d) / 6.0)
    value = max(0, min(100, round(base - penalty + bonus)))
    return {"value": value, "base": round(base), "penalty": round(penalty), "bonus": round(bonus)}


def dashboard(period: str = "day", anchor: date | None = None) -> dict:
    period = period if period in DAYS else "day"
    anchor = anchor or date.today()
    start, end, pstart, pend = window(period, anchor)
    s_iso, e_iso = _dt(start), _dt(end)

    grouped = db.rows(
        "SELECT substr(ts,1,10) d, CAST(substr(ts,12,2) AS INTEGER) h, category, app_display, website, COUNT(*) n, SUM(duration_sec) s "
        "FROM usage WHERE ts>=? AND ts<? GROUP BY d,h,category,app_display,website", (s_iso, e_iso))
    prev = db.one("SELECT COALESCE(SUM(duration_sec),0) s FROM usage WHERE ts>=? AND ts<?", (_dt(pstart), _dt(pend)))
    prev_sec = int(prev["s"]) if prev else 0

    cls_cache: dict = {}
    total = 0
    by_class = defaultdict(int)
    per_cat: dict[str, int] = defaultdict(int)
    per_app: dict[str, list] = {}
    per_site: dict[str, list] = {}
    heat = [[0] * 24 for _ in range(7)]
    hours = [0] * 24
    day_tot: dict[str, int] = defaultdict(int)
    switches = 0

    if period == "day":
        keys = list(range(24))
        labels = [f"{h:02d}" for h in keys]
    elif period in ("week", "month"):
        keys = [(start + timedelta(days=i)).isoformat() for i in range((end - start).days)]
        labels = [date.fromisoformat(k).strftime("%a" if period == "week" else "%d %b") for k in keys]
    else:
        keys, labels = [], []
        y, m = anchor.year, anchor.month
        months = []
        for _ in range(12):
            months.append((y, m))
            m -= 1
            if m == 0:
                y, m = y - 1, 12
        for (yy, mm) in reversed(months):
            keys.append(f"{yy:04d}-{mm:02d}")
            labels.append(date(yy, mm, 1).strftime("%b"))
    bins = {k: {"productive": 0, "neutral": 0, "distracting": 0} for k in keys}

    for r in grouped:
        s, n = int(r["s"] or 0), int(r["n"] or 0)
        cat = r["category"] or cats.UNCATEGORIZED
        cls = _class_of(cls_cache, cat)
        total += s
        switches += n
        by_class[cls] += s
        per_cat[cat] += s
        wd = date.fromisoformat(r["d"]).weekday()
        heat[wd][r["h"]] += s
        hours[r["h"]] += s
        day_tot[r["d"]] += s
        if r["app_display"]:
            app_cat = "Web browser" if r["app_display"].lower() in BROWSER_NAMES else cat
            a = per_app.setdefault(r["app_display"], [0, 0, app_cat])
            a[0] += s
            a[1] += n
        if r["website"]:
            w = per_site.setdefault(r["website"], [0, 0, cat])
            w[0] += s
            w[1] += n
        bk = r["h"] if period == "day" else r["d"] if period in ("week", "month") else r["d"][:7]
        if bk in bins:
            bins[bk][cls] += s

    def top(table: dict, limit: int = 12) -> list[dict]:
        out = []
        for name, (sec, n, cat) in sorted(table.items(), key=lambda kv: -kv[1][0])[:limit]:
            out.append({"name": name, "seconds": sec, "sessions": n, "category": cat,
                        "class": "neutral" if cat == "Web browser" else _class_of(cls_cache, cat),
                        "pct": round(100 * sec / total, 1) if total else 0})
        return out

    blocks = db.rows("SELECT payload FROM events WHERE kind='block' AND ts>=? AND ts<?", (s_iso, e_iso))
    block_names: dict[str, int] = defaultdict(int)
    for b in blocks:
        try:
            block_names[json.loads(b["payload"]).get("name", "?")] += 1
        except Exception:
            pass
    fs = db.one("SELECT COALESCE(SUM(actual_sec),0) s, COUNT(*) n, COALESCE(SUM(completed),0) c FROM focus_sessions WHERE start_ts>=? AND start_ts<?", (s_iso, e_iso))
    focus_min = (fs["s"] if fs else 0) / 60.0
    active_days = len(day_tot)
    score = focus_score(total, by_class["productive"], by_class["neutral"], len(blocks), focus_min, max(1, active_days))

    peak_hour = max(range(24), key=lambda h: hours[h]) if total else None
    dow_tot = [sum(heat[i]) for i in range(7)]
    series = [{"key": k, "label": labels[i], **bins[k], "total": sum(bins[k].values())} for i, k in enumerate(keys)]

    change = None
    if prev_sec > 0:
        change = round((total - prev_sec) / prev_sec * 100, 1)

    return {
        "period": period, "from": start.isoformat(), "to": anchor.isoformat(),
        "label": _label(period, start, anchor),
        "is_current": anchor >= date.today(),
        "totals": {
            "seconds": total, "prev_seconds": prev_sec, "change_pct": change,
            "avg_daily_seconds": int(total / active_days) if active_days else 0, "active_days": active_days,
            "productive": by_class["productive"], "neutral": by_class["neutral"], "distracting": by_class["distracting"],
            "blocks": len(blocks), "focus_minutes": round(focus_min), "focus_sessions": fs["n"] if fs else 0, "switches": switches,
        },
        "series": series,
        "per_category": [{"name": k, "seconds": v, "class": _class_of(cls_cache, k)} for k, v in sorted(per_cat.items(), key=lambda kv: -kv[1])],
        "top_apps": top(per_app), "top_sites": top(per_site),
        "heat": heat, "hours": hours, "dow": [{"label": WEEKDAYS[i], "seconds": dow_tot[i]} for i in range(7)],
        "peak_hour": peak_hour,
        "score": score,
        "top_blocked": [{"name": k, "count": v} for k, v in sorted(block_names.items(), key=lambda kv: -kv[1])[:8]],
    }


def _label(period: str, start: date, anchor: date) -> str:
    today = date.today()
    if period == "day":
        if anchor == today:
            return "Today"
        if anchor == today - timedelta(days=1):
            return "Yesterday"
        return anchor.strftime("%a, %d %b %Y")
    if period == "year":
        return f"{start.strftime('%b %Y')} – {anchor.strftime('%b %Y')}"
    suffix = " (this week)" if period == "week" and anchor == today else ""
    return f"{start.strftime('%d %b')} – {anchor.strftime('%d %b')}{suffix}"


def _secs(ts: str) -> int:
    return int(ts[11:13]) * 3600 + int(ts[14:16]) * 60 + int(ts[17:19])


def segments_between(start_dt: str, end_dt: str, merge_gap: int = 90) -> list[dict]:
    rows = db.rows("SELECT ts, end_ts, app_display, website, category, activity, duration_sec FROM usage WHERE ts>=? AND ts<? ORDER BY ts", (start_dt, end_dt))
    cls_cache: dict = {}
    segs: list[dict] = []
    for r in rows:
        day = r["ts"][:10]
        s = _secs(r["ts"])
        e = s + int(r["duration_sec"] or 0)
        cls = _class_of(cls_cache, r["category"] or cats.UNCATEGORIZED)
        last = segs[-1] if segs else None
        if last and last["day"] == day and last["app"] == r["app_display"] and last["site"] == (r["website"] or "") and s - last["e"] <= merge_gap:
            last["e"] = max(last["e"], e)
            continue
        segs.append({"day": day, "s": s, "e": e, "app": r["app_display"] or "", "site": r["website"] or "",
                     "cat": r["category"] or cats.UNCATEGORIZED, "cls": cls, "title": r["activity"] or ""})
    return segs


def longest_focus(segs: list[dict]) -> int:
    """Longest run (seconds) of productive work. Short neutral gaps (<2 min) don't break it, distractions do."""
    best = run = 0
    run_end = None
    run_day = None
    for sg in segs:
        dur = sg["e"] - sg["s"]
        if sg["cls"] == "productive":
            if run_end is not None and run_day == sg["day"] and sg["s"] - run_end <= 120:
                run += dur + (sg["s"] - run_end)
            else:
                run = dur
            run_end, run_day = sg["e"], sg["day"]
            best = max(best, run)
        elif sg["cls"] == "neutral" and dur < 120 and run_end is not None and run_day == sg["day"]:
            continue
        else:
            run_end = None
            run = 0
    return best


def day_timeline(day: date) -> dict:
    segs = segments_between(_dt(day), _dt(day + timedelta(days=1)))
    by = defaultdict(int)
    for s in segs:
        by[s["cls"]] += s["e"] - s["s"]
    return {
        "date": day.isoformat(), "segments": segs,
        "first": segs[0]["s"] if segs else None, "last": segs[-1]["e"] if segs else None,
        "longest_focus_sec": longest_focus(segs), "by_class": dict(by),
    }


def streaks() -> dict:
    goal = int(db.get_setting("daily_goal_minutes") or 480) * 60
    since = _dt(date.today() - timedelta(days=400))
    rows = db.rows("SELECT substr(ts,1,10) d, SUM(duration_sec) s FROM usage WHERE ts>=? GROUP BY d", (since,))
    tot = {r["d"]: int(r["s"]) for r in rows}
    today = date.today()

    def ok(d: date) -> bool:
        s = tot.get(d.isoformat())
        return s is not None and 0 < s <= goal

    d = today if today.isoformat() in tot else today - timedelta(days=1)
    cur = 0
    while ok(d):
        cur += 1
        d -= timedelta(days=1)
    best = run = 0
    for i in range(400, -1, -1):
        if ok(today - timedelta(days=i)):
            run += 1
            best = max(best, run)
        else:
            run = 0
    return {"current": cur, "best": best, "goal_minutes": goal // 60}


def _hour_name(h: int) -> str:
    return f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}"


def patterns(days: int = 28, anchor: date | None = None) -> dict:
    """Longer-range behaviour: when you're sharp, what pulls you off track, how consistent you are."""
    days = max(7, min(90, int(days)))
    anchor = anchor or date.today()
    start, end = anchor - timedelta(days=days - 1), anchor + timedelta(days=1)
    pstart = start - timedelta(days=days)
    cls_cache: dict = {}

    heat = {c: [[0] * 24 for _ in range(7)] for c in ("all", "productive", "distracting")}
    hour = {c: [0] * 24 for c in ("all", "productive", "distracting")}
    day: dict[str, dict] = {}
    cat_now: dict[str, int] = defaultdict(int)
    for r in db.rows("SELECT substr(ts,1,10) d, CAST(substr(ts,12,2) AS INTEGER) h, category, SUM(duration_sec) s, COUNT(*) n "
                     "FROM usage WHERE ts>=? AND ts<? GROUP BY d,h,category", (_dt(start), _dt(end))):
        sec, cat = int(r["s"] or 0), r["category"] or cats.UNCATEGORIZED
        cls = _class_of(cls_cache, cat)
        wd = date.fromisoformat(r["d"]).weekday()
        d = day.setdefault(r["d"], {"all": 0, "productive": 0, "neutral": 0, "distracting": 0, "n": 0})
        d["all"] += sec; d[cls] += sec; d["n"] += int(r["n"] or 0)
        for key in ("all", cls) if cls in ("productive", "distracting") else ("all",):
            heat[key][wd][r["h"]] += sec
            hour[key][r["h"]] += sec
        cat_now[cat] += sec
    cat_prev: dict[str, int] = defaultdict(int)
    for r in db.rows("SELECT category, SUM(duration_sec) s FROM usage WHERE ts>=? AND ts<? GROUP BY category", (_dt(pstart), _dt(start))):
        cat_prev[r["category"] or cats.UNCATEGORIZED] += int(r["s"] or 0)

    active = {k: v for k, v in day.items() if v["all"] >= 300}
    series = []
    for i in range(days):
        k = (start + timedelta(days=i)).isoformat()
        v = day.get(k)
        sc = focus_score(v["all"], v["productive"], v["neutral"], 0, 0, 1) if v and v["all"] >= 300 else None
        series.append({"date": k, "total": v["all"] if v else 0, "productive": v["productive"] if v else 0,
                       "distracting": v["distracting"] if v else 0, "score": sc["value"] if sc else None})
    good_days = sum(1 for x in series if x["score"] is not None and x["score"] >= 60)

    floor = max(600, int(0.08 * max(hour["all"] or [0])))
    ranked = [h for h in range(24) if hour["all"][h] >= floor]
    best_hours = sorted(ranked, key=lambda h: -hour["productive"][h] / hour["all"][h])[:3]
    worst_hours = [h for h in sorted(ranked, key=lambda h: -hour["distracting"][h] / hour["all"][h])[:3] if hour["distracting"][h] > 0]
    hours_out = [{"hour": h, "all": hour["all"][h], "productive": hour["productive"][h], "distracting": hour["distracting"][h],
                  "share": round(100 * hour["productive"][h] / hour["all"][h]) if hour["all"][h] else None} for h in range(24)]

    wk = []
    for w in range(7):
        ds = [v for k, v in active.items() if date.fromisoformat(k).weekday() == w]
        tot = sum(v["all"] for v in ds)
        wk.append({"label": WEEKDAYS[w], "days": len(ds), "avg_seconds": int(tot / len(ds)) if ds else 0,
                   "productive_pct": round(100 * sum(v["productive"] for v in ds) / tot) if tot else None,
                   "distracting_pct": round(100 * sum(v["distracting"] for v in ds) / tot) if tot else None})

    segs = segments_between(_dt(start), _dt(end))
    triggers: dict[str, list] = {}
    runs, run, prev = [], 0, None
    by_day: dict[str, list] = defaultdict(list)
    for sg in segs:
        by_day[sg["day"]].append(sg)
        if sg["cls"] == "distracting":
            if prev and prev["day"] == sg["day"] and prev["cls"] != "distracting":
                if run:
                    runs.append(run)
                run = 0
                key = prev["site"] or prev["app"] or "Unknown"
                t = triggers.setdefault(key, [0, 0, 0, prev["cls"]])
                t[0] += 1
                t[2] = sg["s"] // 3600 if not t[2] else t[2]
            run += sg["e"] - sg["s"]
        else:
            if run:
                runs.append(run)
            run = 0
        prev = sg
    if run:
        runs.append(run)
    longest = {k: longest_focus(v) for k, v in by_day.items()}
    best_focus = max(longest.values()) if longest else 0
    avg_focus = int(sum(longest.values()) / len(longest)) if longest else 0
    switches_day = round(sum(v["n"] for v in active.values()) / len(active)) if active else 0

    fdays = {r["d"] for r in db.rows("SELECT DISTINCT substr(start_ts,1,10) d FROM focus_sessions WHERE completed=1 AND start_ts>=?", (_dt(anchor - timedelta(days=120)),))}
    cur, d = 0, anchor if anchor.isoformat() in fdays else anchor - timedelta(days=1)
    while d.isoformat() in fdays:
        cur += 1
        d -= timedelta(days=1)
    best = run_ = 0
    for i in range(120, -1, -1):
        if (anchor - timedelta(days=i)).isoformat() in fdays:
            run_ += 1
            best = max(best, run_)
        else:
            run_ = 0

    trend = []
    for cat, sec in sorted(cat_now.items(), key=lambda kv: -kv[1])[:7]:
        before = cat_prev.get(cat, 0)
        trend.append({"name": cat, "seconds": sec, "prev_seconds": before, "class": _class_of(cls_cache, cat),
                      "change_pct": round(100 * (sec - before) / before) if before else None})

    findings = []
    if best_hours:
        h = best_hours[0]
        findings.append({"tone": "good", "icon": "sunrise", "title": f"You're sharpest around {_hour_name(h)}",
                         "body": f"{round(100 * hour['productive'][h] / hour['all'][h])}% of your time in that hour is productive. Protect it for your hardest work."})
    if worst_hours:
        h = worst_hours[0]
        findings.append({"tone": "warn", "icon": "flame", "title": f"{_hour_name(h)} is your drift hour",
                         "body": f"{round(100 * hour['distracting'][h] / hour['all'][h])}% of that hour goes to distractions. A scheduled block there would help."})
    wk_ok = [w for w in wk if w["distracting_pct"] is not None and w["days"] >= 2]
    if len(wk_ok) >= 3:
        wd_worst = max(wk_ok, key=lambda w: w["distracting_pct"])
        wd_best = max(wk_ok, key=lambda w: w["productive_pct"])
        findings.append({"tone": "info", "icon": "calendar-days", "title": f"{FULL[wd_best['label']]}s are your best day, {FULL[wd_worst['label']]}s your hardest",
                         "body": f"{wd_best['productive_pct']}% productive on {FULL[wd_best['label']]}s against {wd_worst['distracting_pct']}% distracting on {FULL[wd_worst['label']]}s."})
    if triggers:
        k, v = max(triggers.items(), key=lambda kv: kv[1][0])
        findings.append({"tone": "warn", "icon": "route", "title": f"You often drift after {k}", "body": f"{v[0]} times in {days} days, a distraction followed right after {k}. Notice it, and take a breath before switching."})
    if avg_focus:
        findings.append({"tone": "info", "icon": "timer", "title": f"Typical focus stretch: {fmt_dur(avg_focus)}", "body": f"Your best uninterrupted stretch was {fmt_dur(best_focus)}. Focus sessions help stretch it."})
    if switches_day:
        findings.append({"tone": "info", "icon": "shuffle", "title": f"About {switches_day} context switches a day",
                         "body": "Each switch costs a few minutes of refocus. Fewer, longer blocks of work usually raise your score."})

    return {
        "days": days, "from": start.isoformat(), "to": anchor.isoformat(), "active_days": len(active),
        "heat": heat, "hours": hours_out, "best_hours": best_hours, "worst_hours": worst_hours,
        "weekdays": wk, "series": series,
        "consistency": {"score": round(100 * good_days / len(active)) if active else None, "good_days": good_days, "active_days": len(active),
                        "regularity": round(100 * len(active) / days)},
        "focus": {"avg_longest_sec": avg_focus, "best_sec": best_focus, "switches_per_day": switches_day,
                  "session_streak": cur, "session_streak_best": best},
        "distractions": {"avg_run_sec": int(sum(runs) / len(runs)) if runs else 0, "runs": len(runs),
                         "triggers": [{"name": k, "count": v[0], "class": v[3]} for k, v in sorted(triggers.items(), key=lambda kv: -kv[1][0])[:6]]},
        "categories": trend, "findings": findings,
    }


def insights(period: str = "week", anchor: date | None = None) -> list[dict]:
    d = dashboard(period, anchor)
    t = d["totals"]
    out: list[dict] = []
    if t["seconds"] == 0:
        return [{"id": "empty", "tone": "info", "icon": "info", "title": "No activity yet",
                 "body": "Leave Peersive running and insights will appear here as soon as there's data. Or load demo data from Settings to explore."}]
    total = t["seconds"]
    prod_pct, dist_pct = round(100 * t["productive"] / total), round(100 * t["distracting"] / total)

    if prod_pct >= 55:
        out.append({"id": "prod", "tone": "good", "icon": "circle-check", "title": f"{prod_pct}% of your time was productive",
                    "body": f"{fmt_dur(t['productive'])} on work and learning. That's a strong balance for this {period}."})
    elif dist_pct >= 40:
        out.append({"id": "dist", "tone": "warn", "icon": "triangle-alert", "title": f"{dist_pct}% went to distractions",
                    "body": f"{fmt_dur(t['distracting'])} on entertainment, social and shopping. A scheduled block or a daily limit would help."})
    else:
        out.append({"id": "mix", "tone": "info", "icon": "chart-column", "title": f"{prod_pct}% productive, {dist_pct}% distracting",
                    "body": "The rest is neutral time such as browsing and utilities. Reclassify categories in Settings if that doesn't look right."})

    if t["change_pct"] is not None:
        c = t["change_pct"]
        if c >= 20:
            out.append({"id": "trend_up", "tone": "warn", "icon": "arrow-up-right", "title": f"Screen time is up {c:.0f}%",
                        "body": f"{fmt_dur(total)} compared with {fmt_dur(t['prev_seconds'])} in the previous {period}."})
        elif c <= -10:
            out.append({"id": "trend_down", "tone": "good", "icon": "arrow-down-right", "title": f"Screen time is down {abs(c):.0f}%",
                        "body": f"You spent {fmt_dur(t['prev_seconds'] - total)} less than in the previous {period}."})

    if d["top_sites"] or d["top_apps"]:
        worst = next((x for x in (d["top_sites"] + d["top_apps"]) if x["class"] == "distracting"), None)
        if worst and worst["seconds"] >= 600:
            share = round(100 * worst["seconds"] / total)
            out.append({"id": "top_dist", "tone": "warn", "icon": "eye-off", "title": f"{worst['name']} took {fmt_dur(worst['seconds'])}",
                        "body": f"That's {share}% of your total, your biggest distraction. Add it to the blocklist or set a limit."})

    if d["peak_hour"] is not None and period != "day":
        h = d["peak_hour"]
        label = datetime(2000, 1, 1, h).strftime("%I %p").lstrip("0")
        out.append({"id": "peak", "tone": "info", "icon": "clock", "title": f"You're busiest around {label}",
                    "body": "Protect that hour for your hardest task and turn on a focus session before it starts."})

    late = sum(d["hours"][h] for h in (23, 0, 1, 2, 3, 4))
    if late >= 1200:
        out.append({"id": "late", "tone": "warn", "icon": "moon-star", "title": f"{fmt_dur(late)} of late-night use",
                    "body": "Screens between 11 PM and 5 AM tend to cut into sleep. A schedule can lock distractions after 11."})

    lf_end = anchor or date.today()
    segs = segments_between(_dt(max(date.fromisoformat(d["from"]), lf_end - timedelta(days=13))), _dt(lf_end + timedelta(days=1)))
    lf = longest_focus(segs)
    if lf >= 1500:
        out.append({"id": "deep", "tone": "good", "icon": "brain", "title": f"Your longest focus stretch was {fmt_dur(lf)}",
                    "body": "Unbroken work like this is where the real output comes from."})

    days = max(1, t["active_days"])
    per_hour = t["switches"] / max(1, total / 3600)
    if per_hour >= 40:
        out.append({"id": "switch", "tone": "warn", "icon": "refresh-cw", "title": f"{per_hour:.0f} app switches per hour",
                    "body": "Frequent switching fragments attention. Try closing chat and mail during focus sessions."})

    goal = int(db.get_setting("daily_goal_minutes") or 480) * 60
    avg = total / days
    if avg <= goal:
        out.append({"id": "goal_ok", "tone": "good", "icon": "target", "title": "Under your daily goal",
                    "body": f"You average {fmt_dur(avg)} a day against a {fmt_dur(goal)} goal."})
    else:
        out.append({"id": "goal_over", "tone": "warn", "icon": "target", "title": "Over your daily goal",
                    "body": f"You average {fmt_dur(avg)} a day, {fmt_dur(avg - goal)} above your {fmt_dur(goal)} goal."})

    if t["blocks"]:
        top = d["top_blocked"][0]
        out.append({"id": "blocks", "tone": "info", "icon": "shield-check", "title": f"{t['blocks']} distractions stopped",
                    "body": f"{top['name']} was blocked most often ({top['count']}×)."})
    return out[:8]


def achievements() -> list[dict]:
    fs = db.one("SELECT COUNT(*) n, COALESCE(MAX(actual_sec),0) mx, COALESCE(SUM(actual_sec),0) tot FROM focus_sessions WHERE completed=1") or {"n": 0, "mx": 0, "tot": 0}
    blocks = (db.one("SELECT COUNT(*) n FROM events WHERE kind='block'") or {"n": 0})["n"]
    journal = (db.one("SELECT COUNT(*) n FROM journal_entries WHERE length(body)>0") or {"n": 0})["n"]
    st = streaks()
    zero = db.rows(
        "SELECT substr(ts,1,10) d, SUM(duration_sec) s FROM usage GROUP BY d HAVING s>=1800")
    clean = 0
    if zero:
        dist_by_day = defaultdict(int)
        cache: dict = {}
        for r in db.rows("SELECT substr(ts,1,10) d, category, SUM(duration_sec) s FROM usage GROUP BY d, category"):
            if _class_of(cache, r["category"]) == "distracting":
                dist_by_day[r["d"]] += r["s"]
        clean = sum(1 for r in zero if dist_by_day.get(r["d"], 0) == 0)

    def a(id, title, desc, icon, progress, goal):
        return {"id": id, "title": title, "description": desc, "icon": icon, "progress": min(progress, goal), "goal": goal, "unlocked": progress >= goal}

    return [
        a("first_focus", "First focus", "Complete a focus session.", "timer", fs["n"], 1),
        a("deep_diver", "Deep diver", "Finish a focus session of 50 minutes or more.", "brain", fs["mx"] // 60, 50),
        a("focus_10", "Ten sessions", "Complete ten focus sessions.", "target", fs["n"], 10),
        a("focus_hours", "Ten hours of focus", "Add up ten hours inside focus sessions.", "hourglass", int(fs["tot"] // 3600), 10),
        a("streak_3", "Three-day streak", "Stay under your daily goal three days running.", "flame", st["best"], 3),
        a("streak_7", "Week streak", "Stay under your daily goal seven days running.", "flame", st["best"], 7),
        a("shield_25", "Shield up", "Stop 25 distractions.", "shield-check", blocks, 25),
        a("clean_day", "Clean day", "Use your devices for 30+ minutes with zero distracting time.", "sparkles", clean, 1),
        a("journal_3", "Reflective", "Write three notebook pages.", "notebook-pen", journal, 3),
    ]
