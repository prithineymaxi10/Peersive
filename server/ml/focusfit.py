"""Focus: how likely is a session to be finished if it starts at this hour for this long?"""
from __future__ import annotations

from datetime import datetime

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

from . import Learning, data

SPEC = {"name": "focusfit", "tab": "focus", "title": "Best time to focus", "algorithm": "Logistic regression", "needed": 25, "unit": "sessions",
        "question": "When should I start a focus session, and how long, so I actually finish it?"}
LENGTHS = (15, 25, 45, 60, 90)


def _x(hour: float, planned: float, weekend: float):
    r = 2 * np.pi * hour / 24
    return [np.sin(r), np.cos(r), np.sin(2 * r), np.cos(2 * r), np.log(max(planned, 5)), weekend]


def _pipe():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=500))


def fit():
    rows = data.focus_rows()
    if len(rows) < 25:
        raise Learning(len(rows), 25, "sessions")
    X = np.array([_x(r["hour"], r["planned"], r["day"].weekday() >= 5) for r in rows]); y = np.array([r["done"] for r in rows])
    n = len(rows)
    first = max(12, int(0.4 * n)); edges = np.linspace(first, n, 5).astype(int)
    P, Y, B = [], [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        if hi <= lo or len(set(y[:lo])) < 2:
            continue
        m = _pipe().fit(X[:lo], y[:lo])
        P.extend(m.predict_proba(X[lo:hi])[:, 1]); Y.extend(y[lo:hi]); B.extend([float(y[:lo].mean())] * (hi - lo))
    if len(set(Y)) < 2:
        raise Learning(len(rows), len(rows) + 10, "sessions")
    P, Y, B = np.array(P), np.array(Y), np.array(B)
    auc = float(roc_auc_score(Y, P)); br = float(brier_score_loss(Y, P)); br_b = float(brier_score_loss(Y, B))
    final = _pipe().fit(X, y)
    metrics = {"auc": auc, "brier": br, "baseline_brier": br_b, "baseline": "the overall finish rate", "improvement": float(1 - br / br_b), "finish_rate": float(y.mean()), "test_sessions": len(Y)}
    from collections import Counter
    used = [L for L, c in sorted(Counter(r["planned"] for r in rows).items()) if c >= 3] or [25]
    starts = {int(r["hour"]) for r in rows}
    support = sorted({(h + d) % 24 for h in starts for d in (-1, 0, 1)})
    return {"model": final, "rate": float(y.mean()), "lengths": used, "support": support}, metrics, len(rows)


def chance(state, hour: float, minutes: float, weekend: bool) -> float:
    return float(state["model"].predict_proba(np.array([_x(hour, minutes, float(weekend))]))[0, 1])


def predict(state, hour: float | None = None, minutes: float | None = None):
    now = datetime.now(); wk = now.weekday() >= 5
    sup = set(state["support"])
    grid = []
    for h in range(6, 22):
        if h not in sup:
            continue
        for L in state["lengths"]:
            p = chance(state, h + 0.5, L, wk)
            grid.append({"hour": h, "minutes": L, "p": round(p, 3), "expected": round(p * L, 1)})
    best = sorted(grid, key=lambda g: (-g["p"] * (g["minutes"] ** 0.35)))[:3]
    by_hour = [{"hour": h, "p": round(float(np.mean([g["p"] for g in grid if g["hour"] == h])), 3) if h in sup else None} for h in range(6, 22)]
    out = {"best": best, "by_hour": by_hour, "finish_rate": round(state["rate"], 3), "now_hour": now.hour,
           "lengths": [{"minutes": L, "p": round(chance(state, now.hour + now.minute / 60, L, wk), 3)} for L in state["lengths"]]}
    if hour is not None or minutes is not None:
        hs = [hour] if hour is not None else sorted(sup & set(range(6, 22)))
        ls = [minutes] if minutes is not None else state["lengths"]
        ps = [chance(state, h if hour is not None else h + 0.5, L, wk) for h in hs for L in ls]
        out["asked"] = {"hour": hour, "minutes": minutes, "p": round(float(np.mean(ps)), 3), "guess": hour is not None and int(hour) not in sup}
    return out
