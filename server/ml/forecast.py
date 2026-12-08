"""Overview: forecast of today's total screen time at midnight."""
from __future__ import annotations

from datetime import datetime

import numpy as np

from .. import db
from . import data, dayend

SPEC = {"name": "forecast", "tab": "overview", "title": "Today's forecast", "algorithm": "Tree ensemble or ridge vs median rules (chosen on training days)", "needed": 10, "unit": "days",
        "question": "How much screen time will today add up to?"}


def fit():
    arr = {d: a.sum(axis=1) for d, a in data.hourly().items()}
    return dayend.fit(arr, 10, scale=1 / 60)


def today_vec() -> np.ndarray:
    return next((a.sum(axis=1) for d, a in data.hourly().items() if d == datetime.now().date()), np.zeros(24))


def predict(state, now: datetime | None = None):
    now = now or datetime.now()
    p = dayend.predict(state, today_vec_fresh(now), now.hour, now.date(), scale=1 / 60)
    goal = int(db.get_setting("daily_goal_minutes") or 480)
    p["goal"] = goal
    p["chance_over_goal"] = dayend.chance_over(p["samples"], goal)
    p["vs_usual"] = p["projected"] - p["usual"]
    p["samples"] = []
    arr = today_vec_fresh(now)
    p["by_hour"] = [round(float(x) / 60, 1) for x in arr]
    return p


def today_vec_fresh(now: datetime) -> np.ndarray:
    h = data.hourly()
    a = h.get(now.date())
    return a.sum(axis=1) if a is not None else np.zeros(24)
