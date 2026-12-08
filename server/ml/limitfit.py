"""Limits & goals: the chance of going over each daily limit (end-of-day forecast per limit) and limits you could realistically keep (quantile regression)."""
from __future__ import annotations

import math
import warnings
from datetime import date, datetime, timedelta

import numpy as np
from sklearn.linear_model import QuantileRegressor

from .. import appnames, db
from .. import categories as cats
from . import Learning, data, dayend

SPEC = {"name": "limitfit", "tab": "limits", "title": "Limit forecasts", "algorithm": "Per-limit gradient boosting + quantile regression", "needed": 10, "unit": "days",
        "question": "Will I go over my limits today, and what limit could I actually keep?"}
GOAL_METRICS = {"screen_time": "Screen time", "productive": "Productive time", "distracting": "Distracting time", "focus": "Focus time"}


def _series_for(kind: str, name: str) -> dict[date, np.ndarray]:
    n = cats.norm(name)
    if kind == "category":
        sql, params = "SELECT substr(ts,1,10) d, CAST(substr(ts,12,2) AS INTEGER) h, SUM(duration_sec) s FROM usage WHERE lower(category)=? GROUP BY d,h", (n,)
    elif kind == "website":
        sql, params = "SELECT substr(ts,1,10) d, CAST(substr(ts,12,2) AS INTEGER) h, SUM(duration_sec) s FROM usage WHERE lower(website)=? OR lower(website) LIKE ? GROUP BY d,h", (n, "%." + n)
    else:
        groups = [(r["app_exe"], r["app_display"]) for r in db.rows("SELECT DISTINCT app_exe, app_display FROM usage WHERE app_exe IS NOT NULL")
                  if appnames.same_app(n, r["app_exe"]) or appnames.same_app(n, r["app_display"])]
        if not groups:
            return {}
        sql = "SELECT substr(ts,1,10) d, CAST(substr(ts,12,2) AS INTEGER) h, SUM(duration_sec) s FROM usage WHERE (" + " OR ".join("(app_exe IS ? AND app_display IS ?)" for _ in groups) + ") GROUP BY d,h"
        params = tuple(x for g in groups for x in g)
    out: dict[date, np.ndarray] = {}
    for r in db.rows(sql, params):
        out.setdefault(date.fromisoformat(r["d"]), np.zeros(24))[int(r["h"])] += float(r["s"] or 0)
    return out


def _goal_series(metric: str) -> dict[date, np.ndarray]:
    h = data.hourly()
    if metric == "screen_time": return {d: a.sum(axis=1) for d, a in h.items()}
    if metric == "productive": return {d: a[:, 0].copy() for d, a in h.items()}
    if metric == "distracting": return {d: a[:, 2].copy() for d, a in h.items()}
    return data.focus_hourly()


def _targets() -> list[dict]:
    out = []
    for r in db.rows("SELECT id, kind, name, limit_minutes, period FROM limits WHERE enabled=1 AND period IN ('day','week')"):
        out.append({"key": f"limit:{r['id']}", "type": "limit", "id": r["id"], "kind": r["kind"], "name": r["name"], "target_min": int(r["limit_minutes"]), "direction": "max", "period": r["period"]})
    for r in db.rows("SELECT id, title, metric, direction, target_minutes, period FROM goals WHERE period IN ('day','week')"):
        out.append({"key": f"goal:{r['id']}", "type": "goal", "id": r["id"], "kind": "goal", "name": r["title"], "metric": r["metric"], "target_min": int(r["target_minutes"]), "direction": r["direction"], "period": r["period"]})
    return out


def _series(t: dict) -> dict:
    return _series_for(t["kind"], t["name"]) if t["type"] == "limit" else _goal_series(t["metric"])


def _quantile(series: dict, q: float = 0.8):
    """A limit you could keep on ~80% of days, from a linear quantile regression on weekend/weekday and recent trend (versus a flat 80th percentile)."""
    days = sorted(d for d, a in series.items() if d < date.today() and a.sum() > 0)[-60:]
    if len(days) < 12:
        return None
    y = np.array([series[d].sum() / 60 for d in days]); X = np.array([[d.weekday() >= 5, i / len(days)] for i, d in enumerate(days)], dtype=float)
    cut = int(0.7 * len(days))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        qr = QuantileRegressor(quantile=q, alpha=0.0, solver="highs").fit(X[:cut], y[:cut])
        flat = float(np.quantile(y[:cut], q))
        pin = lambda p, t: float(np.mean(np.maximum(q * (t - p), (q - 1) * (t - p))))
        loss_q, loss_f = pin(qr.predict(X[cut:]), y[cut:]), pin(np.full(len(y) - cut, flat), y[cut:])
        cover = float(np.mean(y[cut:] <= qr.predict(X[cut:])))
        final = QuantileRegressor(quantile=q, alpha=0.0, solver="highs").fit(X, y)
    use = loss_q < loss_f * 0.98
    flat_all = float(np.quantile(y, q))
    cover_flat = float(np.mean(y[cut:] <= flat))
    return {"model": final, "use": use, "flat": flat_all, "n": len(days), "loss": min(loss_q, loss_f) if use else loss_f, "loss_flat": loss_f, "coverage": cover if use else cover_flat, "median": float(np.median(y))}


def suggest_for(q: dict, weekend: bool) -> float:
    return float(q["model"].predict(np.array([[weekend, 1.0]]))[0]) if q["use"] else q["flat"]


def fit():
    h = data.hourly()
    if len([d for d in data.sorted_days(h)]) < 10:
        raise Learning(len(data.sorted_days(h)), 10)
    states, imps = {}, []
    for t in _targets():
        ser = _series(t)
        active = [d for d, a in ser.items() if a.sum() > 0]
        st = {"t": t, "series": ser, "dayend": None, "q": _quantile(ser)}
        if len(active) >= 12 and t["period"] == "day":
            try:
                s, m, _ = dayend.fit(ser, 10, scale=1 / 60); st["dayend"] = s; imps.append(m["improvement"])
            except Learning:
                pass
        states[t["key"]] = st
    qs = [s["q"] for s in states.values() if s["q"]]
    gain = float(np.mean([1 - q["loss"] / q["loss_flat"] for q in qs if q["loss_flat"] > 0])) if qs else None
    metrics = {"targets": len(states), "modelled": sum(1 for s in states.values() if s["dayend"]), "improvement": gain, "baseline": "a flat 80th-percentile limit",
               "coverage": float(np.mean([q["coverage"] for q in qs])) if qs else None,
               "note": "" if states else "Add a daily limit or goal and its forecast will appear here."}
    return states, metrics, len(data.sorted_days(h))


def predict(states):
    now = datetime.now(); items = []
    for key, st in states.items():
        t = st["t"]; ser = _series(t) if False else st["series"]
        ser = {**ser}; fresh = _series(t); today = fresh.get(now.date(), np.zeros(24)); ser[now.date()] = today
        used = float(today.sum() / 60)
        if t["period"] == "week":
            items.append(_weekly(st, ser, now)); continue
        if st["dayend"]:
            p = dayend.predict(st["dayend"], today, now.hour, now.date(), scale=1 / 60); proj, samples = p["projected"], p["samples"]
        else:
            past = [a.sum() / 60 for d, a in ser.items() if d < now.date() and a.sum() > 0][-14:]
            proj = max(used, float(np.mean(past))) if past else used; samples = [proj]
        tgt = t["target_min"]
        p_over = float(np.mean(np.array(samples) > tgt)) if t["direction"] == "max" else float(np.mean(np.array(samples) < tgt))
        if used >= tgt and t["direction"] == "max": p_over = 1.0
        sug = None
        if st["q"]:
            wk = now.weekday() >= 5
            sug = int(round(max(5, suggest_for(st["q"], wk)) / 5.0) * 5)
        status = ("over" if (t["direction"] == "max" and used >= tgt) else "will_exceed" if p_over >= 0.7 else "at_risk" if p_over >= 0.35 else "on_track") if t["direction"] == "max" else \
                 ("met" if used >= tgt else "unlikely" if p_over >= 0.7 else "behind" if p_over >= 0.35 else "on_track")
        items.append({"key": key, "period": "day", "type": t["type"], "id": t["id"], "kind": t["kind"], "name": t["name"], "direction": t["direction"], "target_min": tgt, "used_min": round(used), "projected_min": round(proj),
                      "chance": round(p_over, 2), "status": status, "suggested_min": sug, "usual_median_min": round(st["q"]["median"]) if st["q"] else None, "modelled": bool(st["dayend"]),
                      "coverage": None if not st["q"] else round(st["q"]["coverage"], 2)})
    items.sort(key=lambda i: -i["chance"])
    return {"items": items, "suggestions": _suggest(states)}


def _weekly(st: dict, ser: dict, now: datetime) -> dict:
    """Weekly limits and goals: this week so far + the rest of today + the typical day for each day left, with the spread of your days as the uncertainty."""
    t = st["t"]; start = now.date() - timedelta(days=now.weekday())
    done = sum(a.sum() for d, a in ser.items() if start <= d <= now.date()) / 60
    past = np.array([a.sum() / 60 for d, a in ser.items() if d < start and a.sum() > 0][-21:])
    left = 6 - now.weekday()
    mu = float(past.mean()) if len(past) else 0.0; sd = float(past.std()) if len(past) > 2 else mu * 0.4
    today_extra = max(0.0, mu * (1 - min(1, now.hour / 20)))
    mean = done + today_extra + left * mu; sig = max(1.0, sd * np.sqrt(left + 0.5))
    tgt = t["target_min"]
    z = (tgt - mean) / sig
    p_le = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    p_over = 1 - p_le if t["direction"] == "max" else p_le
    if t["direction"] == "max" and done >= tgt: p_over = 1.0
    if t["direction"] == "min" and done >= tgt: p_over = 0.0
    status = ("over" if (t["direction"] == "max" and done >= tgt) else "will_exceed" if p_over >= 0.7 else "at_risk" if p_over >= 0.35 else "on_track") if t["direction"] == "max" else \
             ("met" if done >= tgt else "unlikely" if p_over >= 0.7 else "behind" if p_over >= 0.35 else "on_track")
    return {"key": t["key"], "period": "week", "type": t["type"], "id": t["id"], "kind": t["kind"], "name": t["name"], "direction": t["direction"], "target_min": tgt, "used_min": round(done),
            "projected_min": round(mean), "chance": round(float(p_over), 2), "status": status, "suggested_min": None, "usual_median_min": None, "modelled": False, "coverage": None,
            "ci": [round(max(done, mean - 1.28 * sig)), round(mean + 1.28 * sig)]}


def _suggest(states: dict, n: int = 5) -> list[dict]:
    """Daily limits you do not have yet, for the things that cost you the most distracting time, at a level you could keep about 4 days in 5."""
    have = {(s["t"]["kind"], cats.norm(s["t"]["name"])) for s in states.values() if s["t"]["type"] == "limit"}
    since = (date.today() - timedelta(days=28)).isoformat()
    cand = []
    for r in db.rows("SELECT category c, SUM(duration_sec) s FROM usage WHERE ts>=? GROUP BY c ORDER BY s DESC", (since,)):
        if db.category_class(r["c"] or "") == "distracting" and ("category", cats.norm(r["c"])) not in have:
            cand.append(("category", r["c"], r["s"]))
    for r in db.rows("SELECT website w, category c, SUM(duration_sec) s FROM usage WHERE ts>=? AND is_website=1 AND website<>'' GROUP BY w ORDER BY s DESC LIMIT 30", (since,)):
        if db.category_class(r["c"] or "") == "distracting" and ("website", cats.norm(r["w"])) not in have:
            cand.append(("website", r["w"], r["s"]))
    cand.sort(key=lambda c: -c[2]); out = []
    for kind, name, sec in cand[:n * 2]:
        ser = _series_for(kind, name)
        daily = np.array([a.sum() / 60 for d, a in ser.items() if a.sum() > 0 and d >= date.today() - timedelta(days=28)])
        if len(daily) < 5:
            continue
        q = _quantile(ser)
        rec = suggest_for(q, date.today().weekday() >= 5) if q else float(np.quantile(daily, 0.8))
        rec = int(max(10, round(rec / 5.0) * 5))
        out.append({"kind": kind, "name": name, "suggested_min": rec, "usual_median_min": round(float(np.median(daily))), "avg_min": round(float(daily.mean())),
                    "saves_min_week": int(max(0, (daily.mean() - min(daily.mean(), rec)) * 7)), "days": len(daily)})
        if len(out) >= n:
            break
    return out
