"""Insights: how likely is each hour of today to turn distracting?"""
from __future__ import annotations

from datetime import date, datetime

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import Learning, data

SPEC = {"name": "risk", "tab": "insights", "title": "Distraction risk", "algorithm": "Tree ensemble, random forest or logistic regression (chosen on training days)", "needed": 14, "unit": "days",
        "question": "Which hours of today are most likely to get away from you?"}
HOURS = range(7, 23)
THRESH = 0.35
MIN_SEC = 300


def _share(a: np.ndarray, h: int):
    t = a[h].sum()
    return (a[h, 2] / t) if t >= MIN_SEC else None


def _prior(days, i, arr, h):
    prev = [d for d in days[max(0, i - 14):i]]
    v = [s for d in prev if (s := _share(arr[d], h)) is not None]
    wd = [s for d in days[:i] if d.weekday() == days[i].weekday() and (s := _share(arr[d], h)) is not None][-4:]
    base = float(np.mean(v)) if v else 0.2
    return base, float(np.mean(wd)) if wd else base


def _freq(days, i, arr, h, n, same_kind=False) -> float:
    """How often hour h turned distracting on the n days before day i (smoothed toward 25% so a few days cannot give 0% or 100%)."""
    pool = days[max(0, i - n):i]
    if same_kind:
        pool = [d for d in pool if (d.weekday() >= 5) == (days[i].weekday() >= 5)]
    v = [s for d in pool if (s := _share(arr[d], h)) is not None]
    return (sum(1 for x in v if x >= THRESH) + 0.25 * 2) / (len(v) + 2)


def _x(days, i, arr, h, a, prev_share=None):
    p, pw = _prior(days, i, arr, h)
    s1 = _share(a, h - 1) if h > 0 else None
    s2 = _share(a, h - 2) if h > 1 else None
    if prev_share is not None:
        s1 = prev_share
    so_far = a[:h, 2].sum() / (a[:h].sum() or 1.0)
    d = days[i]
    f28, fk, f14 = _freq(days, i, arr, h, 28), _freq(days, i, arr, h, 56, True), _freq(days, i, arr, h, 14)
    seen = [_share(a, k) for k in range(7, h)]
    seen = [v for v in seen if v is not None]
    hi = sum(1 for v in seen if v >= THRESH)
    row = [h, d.weekday() >= 5, d.weekday(), p, pw, p if s1 is None else s1, p if s2 is None else s2, a[max(0, h - 1)].sum() / 60, so_far, a[:h].sum() / 3600, f28, fk, f14, hi, hi / max(len(seen), 1)]
    return np.array(row, dtype=float), f28


def _rows(days, arr, idxs):
    X, y, base = [], [], []
    for i in idxs:
        a = arr[days[i]]
        for h in HOURS:
            s = _share(a, h)
            if s is None:
                continue
            x, p = _x(days, i, arr, h, a)
            X.append(x); y.append(int(s >= THRESH)); base.append(p)
    return np.array(X), np.array(y), np.array(base)


def _hgb():
    return HistGradientBoostingClassifier(max_depth=2, learning_rate=0.05, max_iter=90, min_samples_leaf=40, l2_regularization=5.0, random_state=4)


def _extra():
    return ExtraTreesClassifier(n_estimators=200, min_samples_leaf=25, max_features=0.6, random_state=4, n_jobs=1)


def _forest():
    return RandomForestClassifier(n_estimators=200, min_samples_leaf=25, max_features=0.5, random_state=4, n_jobs=1)


def _logit():
    """Plain logistic regression: far fewer moving parts than trees, so it holds up when there are only a few weeks of hours to learn from."""
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.2, max_iter=800))


class _Ensemble:
    """Averages the probabilities of three different models: histogram boosting, extra trees and logistic regression."""
    def __init__(self):
        self.parts = [_logit(), _hgb(), _extra()]

    def fit(self, X, y):
        for m in self.parts:
            m.fit(X, y)
        return self

    def predict_proba(self, X):
        return np.mean([m.predict_proba(X) for m in self.parts], axis=0)


CANDIDATES = {"tree ensemble": _Ensemble, "random forest": _forest, "logistic regression": _logit}


def _choose(days, arr, train_idx) -> str:
    """Choose between the candidates on the *training* days only (fit on the earlier 75%, score on the later 25%)."""
    idx = list(train_idx)
    cut = int(0.75 * len(idx))
    if cut < 6 or len(idx) - cut < 3:
        return "tree ensemble"
    Xa, ya, _ = _rows(days, arr, idx[:cut]); Xb, yb, _ = _rows(days, arr, idx[cut:])
    if len(set(ya)) < 2 or len(set(yb)) < 1 or len(yb) < 10:
        return "logistic regression"
    sc = {k: brier_score_loss(yb, mk().fit(Xa, ya).predict_proba(Xb)[:, 1]) for k, mk in CANDIDATES.items()}
    return min(sc, key=sc.get)


def fit():
    arr = data.hourly()
    days = [d for d in data.sorted_days(arr) if d < date.today()]
    if len(days) < 14:
        raise Learning(len(days), 14)
    n_test = max(4, int(0.3 * len(days))); split = len(days) - n_test
    Xtr, ytr, _ = _rows(days, arr, range(4, split)); Xte, yte, bte = _rows(days, arr, range(split, len(days)))
    if len(set(ytr)) < 2 or len(set(yte)) < 2 or len(ytr) < 40:
        raise Learning(len(days), len(days) + 7)
    kind = _choose(days, arr, range(4, split))
    m = CANDIDATES[kind]().fit(Xtr, ytr); p = m.predict_proba(Xte)[:, 1]
    auc, auc_b = roc_auc_score(yte, p), roc_auc_score(yte, bte)
    br, br_b = brier_score_loss(yte, p), brier_score_loss(yte, np.clip(bte, 0.01, 0.99))
    Xa, ya, _ = _rows(days, arr, range(4, len(days)))
    final = CANDIDATES[kind]().fit(Xa, ya)
    imp = 1 - br / br_b
    metrics = {"auc": float(auc), "baseline_auc": float(auc_b), "brier": float(br), "baseline_brier": float(br_b), "baseline": "how often that hour turned distracting recently", "improvement": float(imp),
               "base_rate": float(ytr.mean()), "test_days": n_test, "method": kind}
    return {"model": final, "days": days, "arr": arr}, metrics, len(days)


def predict(state, now: datetime | None = None):
    now = now or datetime.now()
    arr = data.hourly()
    a = arr.get(now.date(), np.zeros((24, 3)))
    days = [d for d in state["days"] if d < now.date()]
    full = days + [now.date()]
    arr = {**state["arr"], now.date(): a}
    curve, prev = [], None
    for h in HOURS:
        obs = _share(a, h) if h < now.hour else None
        if h < now.hour:
            curve.append({"hour": h, "p": None, "observed": None if obs is None else round(float(obs), 2)}); prev = obs; continue
        x, _ = _x(full, len(full) - 1, arr, h, a, prev_share=prev if h > now.hour else None)
        p = float(state["model"].predict_proba(x.reshape(1, -1))[0, 1])
        curve.append({"hour": h, "p": round(p, 2), "observed": None}); prev = p * 0.6
    future = [c for c in curve if c["p"] is not None]
    nxt = future[0] if future else None
    return {"curve": curve, "now_hour": now.hour, "next": nxt, "peak": max(future, key=lambda c: c["p"]) if future else None, "calmest": min(future, key=lambda c: c["p"]) if future else None}
