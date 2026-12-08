"""Forest: how fast is each thing that grows the forest actually growing, and when will the next animal arrive?"""
from __future__ import annotations

import math
import warnings
from datetime import date, timedelta

import numpy as np
from sklearn.linear_model import HuberRegressor

from .. import db, forest, hydration
from . import Learning, data

SPEC = {"name": "growth", "tab": "forest", "title": "Forest growth forecast", "algorithm": "Blend of six pace estimators + Monte-Carlo", "needed": 14, "unit": "days",
        "question": "When will the next animal move in, and when does the forest level up?"}

COUNT_STATS = ["goal_wins", "focus_sessions", "focus_hours", "hydration_days", "journal_entries", "blocks"]
STREAK_STATS = {"hydration_streak_best": "water", "streak_best": "screen"}
HORIZON = 7
WINDOW = 28
MAX_DAYS = 120
TREND_DAMPING = 0.6


def _day(ts: str) -> date | None:
    try:
        return date.fromisoformat(ts[:10])
    except ValueError:
        return None


def _daily() -> tuple[date, dict[str, np.ndarray], dict[str, np.ndarray]]:
    """Per-day increments of each count stat, and per-day 0/1 of the two streak conditions."""
    inc: dict[str, dict[date, float]] = {k: {} for k in COUNT_STATS}

    def add(stat, d, v=1.0):
        if d:
            inc[stat][d] = inc[stat].get(d, 0.0) + v
    for r in db.rows("SELECT start_ts, actual_sec FROM focus_sessions WHERE completed=1"):
        d = _day(r["start_ts"] or "")
        add("focus_sessions", d); add("focus_hours", d, (r["actual_sec"] or 0) / 3600)
    for r in db.rows("SELECT day FROM journal_entries WHERE length(body)>0"):
        add("journal_entries", _day(r["day"] or ""))
    for r in db.rows("SELECT substr(ts,1,10) d, COUNT(*) n FROM events WHERE kind='block' GROUP BY d"):
        add("blocks", _day(r["d"]), float(r["n"]))
    for r in db.rows("SELECT substr(ts,1,10) d, COUNT(*) n FROM goal_wins GROUP BY d"):
        add("goal_wins", _day(r["d"]), float(r["n"]))
    water = data.water_hourly()
    gml = hydration.goal_ml()
    for d, a in water.items():
        if float(a.sum()) >= gml:
            add("hydration_days", d)
    hourly = data.hourly()
    firsts = [min(v) for v in inc.values() if v] + ([min(water)] if water else []) + ([min(d for d in hourly if hourly[d].sum() > 0)] if any(a.sum() > 0 for a in hourly.values()) else [])
    if not firsts:
        raise Learning(0, SPEC["needed"], "days")
    first, today = min(firsts), date.today()
    span = min((today - first).days + 1, MAX_DAYS)
    first = today - timedelta(days=span - 1)
    series = {k: np.array([inc[k].get(first + timedelta(days=i), 0.0) for i in range(span)]) for k in COUNT_STATS}
    goal = int(db.get_setting("daily_goal_minutes") or 480) * 60
    cond = {"water": np.array([1.0 if float(water.get(first + timedelta(days=i), np.zeros(1)).sum()) >= gml else 0.0 for i in range(span)]),
            "screen": np.array([_screen_ok(hourly.get(first + timedelta(days=i)), goal) for i in range(span)])}
    return first, series, cond


def _screen_ok(a, goal: float) -> float:
    if a is None or float(a.sum()) <= 0:
        return float("nan")
    return 1.0 if float(a.sum()) <= goal else 0.0


def _rate(y: np.ndarray, how: str) -> float:
    """Expected per-day increment over the next week, from the days before."""
    y = y[-WINDOW:]
    if not len(y):
        return 0.0
    if how == "last7":
        return float(y[-7:].mean())
    if how == "mean":
        return float(y.mean())
    if how == "ewma":
        w = 0.5 ** (np.arange(len(y))[::-1] / 10.0)
        return float((w * y).sum() / w.sum())
    if how == "median":
        k4 = len(y) // 7
        return float(np.median(y[len(y) - 7 * k4:].reshape(k4, 7).sum(axis=1)) / 7.0) if k4 >= 2 else float(y.mean())
    if how == "blend":
        return float(np.mean([_rate(y, h) for h in ("huber", "last7", "mean", "ewma", "median")]))
    k = len(y) // 7
    if k < 3 or float(y.std()) == 0:
        return float(y.mean())
    w = y[len(y) - 7 * k:].reshape(k, 7).sum(axis=1)
    t = np.arange(k, dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            m = HuberRegressor(alpha=1e-3, epsilon=1.35, max_iter=200).fit(t[:, None], w)
            nxt = float(m.predict(np.array([[float(k)]]))[0])
        except Exception:
            return float(y.mean())
    level = float(w.mean())
    return float(max(0.0, (level + TREND_DAMPING * (nxt - level)) / 7.0))


def _scale(series: dict[str, np.ndarray]) -> dict[str, float]:
    return {k: max(float(v.sum()) / max(len(v), 1), 1e-6) for k, v in series.items()}


def _backtest(series: dict[str, np.ndarray]) -> dict:
    """At each cutoff in the last weeks, forecast the next 7 days of every stat and compare."""
    n = len(next(iter(series.values())))
    sc = _scale(series)
    cuts = list(range(max(14, n - 35), n - HORIZON + 1, 3))
    if not cuts:
        raise Learning(n, SPEC["needed"] + 7, "days")
    errs = {h: [] for h in ("blend", "huber", "last7", "mean", "ewma", "median")}
    for c in cuts:
        for how in errs:
            errs[how].append(float(np.mean([abs(_rate(v[:c], how) * HORIZON - float(v[c:c + HORIZON].sum())) / (sc[k] * HORIZON) for k, v in series.items()])))
    half = len(cuts) // 2 if len(cuts) >= 4 else 0
    pick = min(errs, key=lambda h: float(np.mean(errs[h][:half])) if half else float(np.mean(errs[h])))
    held = slice(half, None)
    out = {h: float(np.mean(e[held])) for h, e in errs.items()}
    return out | {"cuts": len(cuts[held]), "picked": pick}


def fit():
    first, series, cond = _daily()
    n = len(next(iter(series.values())))
    if n < SPEC["needed"]:
        raise Learning(n, SPEC["needed"], "days")
    if sum(float(v.sum()) for v in series.values()) <= 0:
        raise Learning(0, 1, "completed things")
    bt = _backtest(series)
    best = bt["picked"]
    base = bt["last7"]
    improvement = 1 - bt[best] / base if base > 0 else 0.0
    names = {"huber": "a damped weekly trend", "last7": "your last 7 days", "mean": "your 4-week average", "ewma": "a recency-weighted average", "median": "your typical week", "blend": "a blend of five pace estimates"}
    metrics = {"mae": bt[best], "baseline_mae": base, "baseline": "same as the last 7 days", "improvement": float(improvement), "method": names[best], "model_mae": bt[best],
               "test_days": bt["cuts"] * 3, "note": f"Weekly progress error is scaled by each stat's usual pace; used {names[best]}."}
    return {"series": series, "cond": cond, "first": first, "method": best}, metrics, n


def _eta(rate: float, remaining: float, y: np.ndarray, rng: np.random.Generator, how_lazy: bool = False) -> dict | None:
    """Days until `remaining` more has been made."""
    if remaining <= 0:
        return {"days": 0, "low": 0, "high": 0}
    y = y[-WINDOW:]
    if rate <= 1e-9 or not len(y) or float(y.sum()) <= 0:
        return None
    pool = y * (rate / max(float(y.mean()), 1e-9))
    draws = rng.choice(pool, size=(300, MAX_DAYS))
    cum = draws.cumsum(axis=1)
    hit = (cum >= remaining).argmax(axis=1) + 1
    hit = np.where((cum >= remaining).any(axis=1), hit, MAX_DAYS + 1)
    lo, mid, hi = (float(np.percentile(hit, p)) for p in (15, 50, 85))
    if mid > MAX_DAYS:
        return None
    return {"days": int(math.ceil(mid)), "low": int(math.ceil(lo)), "high": int(min(math.ceil(hi), MAX_DAYS))}


def _streak_chance(p: float, k: int, days: int) -> float:
    """Chance of a run of at least k good days within the next `days` days when each is good with probability p (dynamic programme)."""
    if k <= 0:
        return 1.0
    state = np.zeros(k); state[0] = 1.0; done = 0.0
    for _ in range(days):
        new = np.zeros(k)
        new[0] = state.sum() * (1 - p)
        for j in range(k - 1):
            new[j + 1] += state[j] * p
        done += state[k - 1] * p
        state = new
    return float(min(1.0, done))


def _points_per_day(series: dict[str, np.ndarray], rate: dict[str, float]) -> float:
    w = {"goal_wins": 25, "focus_sessions": 10, "focus_hours": 8, "hydration_days": 12, "journal_entries": 3, "blocks": 0.2}
    return float(sum(w[k] * rate[k] for k in w))


def predict(st, **_kw):
    series, cond, method = st["series"], st["cond"], st["method"]
    rng = np.random.default_rng(11)
    cur = forest.stats()
    today = date.today()
    hist = {k: v[:-1] if len(v) > 8 else v for k, v in series.items()}
    rates = {k: _rate(hist[k], method) for k in COUNT_STATS}
    out = []
    for key, name, stat, target, desc, _where in forest.ANIMALS:
        have = cur.get(stat, 0)
        if have >= target:
            continue
        if stat in STREAK_STATS:
            c = cond[STREAK_STATS[stat]]
            c = c[:-1][~np.isnan(c[:-1])][-WINDOW:]
            if len(c) < 7:
                continue
            p = float(np.clip(c.mean(), 0.02, 0.98))
            out.append({"key": key, "name": name, "stat": stat, "have": have, "target": target, "desc": desc, "kind": "streak", "p_day": round(p, 2),
                        "chance_14": round(_streak_chance(p, target, 14), 2), "chance_30": round(_streak_chance(p, target, 30), 2), "eta": None})
            continue
        e = _eta(rates[stat], target - have, hist[stat], rng)
        row = {"key": key, "name": name, "stat": stat, "have": have, "target": target, "desc": desc, "kind": "count", "per_week": round(rates[stat] * 7, 2), "eta": e}
        if e:
            row["date"] = (today + timedelta(days=e["days"])).isoformat()
        out.append(row)
    out.sort(key=lambda r: (r["eta"] is None, r["eta"]["days"] if r["eta"] else 999, -(r.get("chance_14") or 0)))
    pts = forest._points(cur)
    ppd = _points_per_day(hist, rates)
    lv = forest._level(pts)
    level = None
    if lv["next_at"]:
        need = lv["next_at"] - pts
        days = math.ceil(need / ppd) if ppd > 1e-9 else None
        level = {"name": lv["next_name"], "need": int(need), "points_per_day": round(ppd, 1), "days": days,
                 "date": (today + timedelta(days=days)).isoformat() if days is not None and days <= 365 else None}
    return {"next": out[:6], "level": level, "rates": {k: round(v * 7, 2) for k, v in rates.items()}, "pace_note": "Every number assumes your next weeks look like your recent ones."}
