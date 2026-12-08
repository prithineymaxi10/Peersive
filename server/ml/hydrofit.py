"""Hydration: forecast of today's total intake (gradient boosting) and a model of when you drink on your own,..."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .. import db, hydration
from . import data, dayend

SPEC = {"name": "hydrofit", "tab": "hydration", "title": "Water forecast and reminders", "algorithm": "Forecast bake-off (tree ensemble vs rules) + logistic hazard model", "needed": 10, "unit": "days",
        "question": "Will I reach my water goal today, and when will I need a nudge?"}
BIN = 30


def _logs() -> dict[date, list[tuple[datetime, float]]]:
    out: dict[date, list] = {}
    for r in db.rows("SELECT ts, ml FROM water ORDER BY ts"):
        try:
            t = datetime.fromisoformat(r["ts"])
        except ValueError:
            continue
        out.setdefault(t.date(), []).append((t, float(r["ml"])))
    return out


def _x(t: datetime, since_min: float, cum: float, goal: float, w0: int, w1: int):
    frac = min(1.0, max(0.0, ((t.hour + t.minute / 60) - w0) / max(1, w1 - w0)))
    r = 2 * np.pi * (t.hour + t.minute / 60) / 24
    return [np.log1p(min(max(since_min, 0.0), 360)), np.sin(r), np.cos(r), cum / goal - frac, cum / goal, float(t.weekday() >= 5)]


def _bins(logs: dict, days: list[date], goal: float, w0: int, w1: int):
    X, y = [], []
    for d in days:
        ev = logs[d]
        for h in range(w0, w1):
            for m in (0, BIN):
                t = datetime(d.year, d.month, d.day, h, m)
                before = [e for e in ev if e[0] < t]
                since = (t - before[-1][0]).total_seconds() / 60 if before else (t - datetime(d.year, d.month, d.day, w0)).total_seconds() / 60
                cum = sum(e[1] for e in before)
                X.append(_x(t, since, cum, goal, w0, w1)); y.append(int(any(t <= e[0] < t + timedelta(minutes=BIN) for e in ev)))
    return np.array(X), np.array(y)


def _pipe():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.7, max_iter=400))


def fit():
    arr = data.water_hourly()
    state, metrics, n = dayend.fit(arr, 10, scale=1.0)
    logs = _logs(); goal = float(hydration.goal_ml()); w0, w1 = hydration.window_hours()
    days = sorted(d for d in logs if d < date.today() and len(logs[d]) >= 2)
    out = {"dayend": state, "hazard": None}
    if len(days) >= 8:
        cut = int(0.7 * len(days))
        Xa, ya = _bins(logs, days[:cut], goal, w0, w1); Xb, yb = _bins(logs, days[cut:], goal, w0, w1)
        if len(set(ya)) > 1 and len(set(yb)) > 1:
            m = _pipe().fit(Xa, ya); p = m.predict_proba(Xb)[:, 1]
            br, br_b = brier_score_loss(yb, p), brier_score_loss(yb, np.full(len(yb), ya.mean()))
            metrics.update({"hazard_auc": float(roc_auc_score(yb, p)), "hazard_improvement": float(1 - br / br_b)})
            Xf, yf = _bins(logs, days, goal, w0, w1)
            out["hazard"] = _pipe().fit(Xf, yf)
    return out, metrics, n


def predict(st, now: datetime | None = None):
    now = now or datetime.now(); goal = float(hydration.goal_ml()); w0, w1 = hydration.window_hours()
    arr = dict(data.water_hourly()); today = arr.get(now.date(), np.zeros(24)).copy()
    p = dayend.predict(st["dayend"], today, now.hour, now.date(), scale=1.0)
    out = {"so_far": round(p["so_far"]), "projected": round(p["projected"]), "p10": round(p["p10"]), "p90": round(p["p90"]), "goal": int(goal), "usual": round(p["usual"]),
           "chance_goal": round(dayend.chance_over(p["samples"], goal * 0.98), 3), "method": p["method"], "reminders": [], "p_drink_next": None}
    out["shortfall"] = max(0, round(goal - p["projected"]))
    hz = st.get("hazard")
    if hz is None:
        return out
    logs = _logs().get(now.date(), [])
    cum = sum(e[1] for e in logs); last = logs[-1][0] if logs else datetime(now.year, now.month, now.day, w0)
    t = now.replace(minute=(now.minute // BIN) * BIN, second=0, microsecond=0)
    first = True; reminders = []; since_last_nudge = None
    while t.hour < w1:
        if t >= now - timedelta(minutes=BIN):
            pr = float(hz.predict_proba(np.array([_x(t, (t - last).total_seconds() / 60, cum, goal, w0, w1)]))[0, 1])
            if first:
                out["p_drink_next"] = round(pr, 2); first = False
            behind = cum / goal < ((t.hour + t.minute / 60) - w0) / max(1, w1 - w0) - 0.05
            if pr < 0.3 and behind and (since_last_nudge is None or (t - since_last_nudge).total_seconds() >= 5400) and t > now:
                reminders.append({"time": t.strftime("%H:%M"), "p_self": round(pr, 2)}); since_last_nudge = t
                if len(reminders) >= 3:
                    break
        t += timedelta(minutes=BIN)
    out["reminders"] = reminders
    out["since_last_min"] = round((now - last).total_seconds() / 60)
    return out
