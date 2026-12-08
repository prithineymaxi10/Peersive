"""Activity: spot days that do not look like your usual ones (Local Outlier Factor), and say what was odd about them."""
from __future__ import annotations

from datetime import date, datetime

import numpy as np
from sklearn.neighbors import LocalOutlierFactor

from . import Learning, data

SPEC = {"name": "anomaly", "tab": "activity", "title": "Unusual days", "algorithm": "Local Outlier Factor", "needed": 14, "unit": "days",
        "question": "Which days were out of character for you, and why?"}
FEATS = [("total", "total screen time"), ("distr", "distracting share"), ("prod", "productive share"), ("night", "late-night use"), ("morning", "morning use"),
         ("afternoon", "afternoon use"), ("evening", "evening use"), ("first", "start of the day"), ("last", "end of the day"), ("spread", "hours in use")]


FLOOR = np.array([10, 0.03, 0.03, 5, 5, 5, 5, 0.5, 0.5, 0.5])


def vec(a: np.ndarray) -> np.ndarray:
    tot = a.sum(axis=1); T = float(tot.sum()) or 1.0
    act = np.nonzero(tot > 60)[0]
    first, last = (act.min(), act.max()) if len(act) else (12, 12)
    return np.array([T / 60, a[:, 2].sum() / T, a[:, 0].sum() / T, tot[0:6].sum() / 60, tot[6:12].sum() / 60, tot[12:18].sum() / 60, tot[18:24].sum() / 60, first, last, len(act)], dtype=float)


def _inject(rng, X: np.ndarray, med: np.ndarray, kind: int) -> np.ndarray:
    x = X[rng.integers(len(X))].copy()
    if kind == 0: x[0] *= 2.6; x[4:7] *= 2.6
    elif kind == 1: x[3] += 200; x[0] += 200
    elif kind == 2: x[1] = min(0.95, x[1] + 0.45); x[2] = max(0.02, x[2] - 0.35)
    else: x[0] *= 0.12; x[4:7] *= 0.12
    return x


EXTREME_Z = 8.0


def _flags(m, Z: np.ndarray) -> np.ndarray:
    """A day is odd when it sits much further from its nearest neighbours than they sit from each other (Local Outlier Factor), or is extreme on one measure."""
    return (m.predict(Z) == -1) | (np.abs(Z).max(axis=1) >= EXTREME_Z)


def fit():
    h = data.hourly()
    days = [d for d in data.sorted_days(h) if d < date.today()]
    if len(days) < 14:
        raise Learning(len(days), 14)
    X = np.array([vec(h[d]) for d in days])
    med = np.median(X, axis=0); mad = np.maximum(np.median(np.abs(X - med), axis=0) * 1.4826, np.maximum(0.35 * X.std(axis=0), FLOOR)) + 1e-6
    Z = lambda M: (M - med) / mad
    m = LocalOutlierFactor(n_neighbors=int(min(10, max(5, len(days) // 5))), novelty=True, contamination=0.06).fit(Z(X))
    rng = np.random.default_rng(5)
    inj = np.array([_inject(rng, X, med, k % 4) for k in range(40)])
    caught = float(_flags(m, Z(inj)).mean())
    flagged_real = float(_flags(m, Z(X)).mean())
    zt = np.abs(Z(X)[:, 0])
    thr = float(np.quantile(zt, 1 - flagged_real)) if 0 < flagged_real < 1 else float("inf")
    base_caught = float((np.abs(Z(inj)[:, 0]) > thr).mean())
    improvement = 1 - (1 - caught) / max(1 - base_caught, 0.05)
    metrics = {"caught_injected": caught, "baseline_caught": base_caught, "false_alarm_rate": flagged_real, "baseline": "a total-screen-time-only check with the same false-alarm rate",
               "improvement": float(improvement), "days": len(days),
               "note": f"Self-test: it caught {round(caught * 100)}% of 40 deliberately odd days (a total-time check catches {round(base_caught * 100)}%), while flagging {round(flagged_real * 100)}% of your real ones."}
    return {"model": m, "med": med, "mad": mad, "days": days, "X": X}, metrics, len(days)


def _why(z: np.ndarray, n: int = 2) -> list[dict]:
    out = []
    for i in np.argsort(-np.abs(z))[:n]:
        if abs(z[i]) >= 1.8:
            out.append({"feature": FEATS[i][0], "label": FEATS[i][1], "z": round(float(z[i]), 1), "direction": "high" if z[i] > 0 else "low"})
    return out


def predict(state, limit: int = 12):
    m, med, mad, X, days = state["model"], state["med"], state["mad"], state["X"], state["days"]
    Z = (X - med) / mad
    score = -m.score_samples(Z)
    thr = float(np.percentile(score, 92))
    fl = _flags(m, Z)
    items = [{"day": d.isoformat(), "weekday": d.strftime("%a"), "score": round(float(s), 3), "total_min": round(float(x[0])), "flag": bool(f), "why": _why(z)}
             for d, s, x, z, f in zip(days, score, X, Z, fl)]
    recent = items[-30:]
    flagged = sorted([i for i in items if i["flag"] and i["why"]], key=lambda i: -i["score"])[:limit]
    now = datetime.now(); h = data.hourly(); a = h.get(now.date())
    today = None
    if a is not None and now.hour >= 8:
        cut = now.hour
        mine = float(a[:cut].sum() / 60)
        prev = np.array([float(h[d][:cut].sum() / 60) for d in days[-28:]])
        if len(prev) >= 7:
            mu = float(prev.mean()); sd = max(float(prev.std()), 0.25 * mu, 8.0)
            z = (mine - mu) / sd
            today = {"so_far_min": round(mine), "usual_min": round(mu), "z": round(z, 1), "level": "high" if z > 1.8 else "low" if z < -1.8 else "normal"}
    return {"recent": recent, "flagged": flagged, "today": today, "threshold": round(thr, 3), "n_days": len(days)}
