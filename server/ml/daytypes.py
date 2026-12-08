"""Insights: group your days into a few types (k-means) and predict which type tomorrow is likely to be."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from . import Learning, data
from .anomaly import vec

SPEC = {"name": "daytypes", "tab": "insights", "title": "Your day types", "algorithm": "K-means clustering + weekday frequencies", "needed": 14, "unit": "days",
        "question": "What kind of day do you usually have, and what is tomorrow likely to be?"}
NAMES = {2: ["Focused day", "Scattered day"], 3: ["Focused day", "Steady day", "Scattered day"], 4: ["Focused day", "Steady day", "Light day", "Scattered day"]}
BLURB = {"Focused day": "Lots of productive time, few detours.", "Steady day": "A balanced mix.", "Light day": "Much less screen time than usual.", "Scattered day": "Time drifted to distracting things."}


def fit():
    h = data.hourly(); fh = data.focus_hourly()
    days = [d for d in data.sorted_days(h) if d < date.today()]
    if len(days) < 14:
        raise Learning(len(days), 14)
    F = np.array([np.append(vec(h[d])[[0, 1, 2, 9, 7]], float(fh.get(d, np.zeros(24)).sum()) / 60) for d in days])
    Z = StandardScaler().fit_transform(F)
    best, bk, bs = None, 0, -1.0
    for k in (2, 3, 4):
        if len(days) < k * 5:
            continue
        km = KMeans(n_clusters=k, n_init=10, random_state=2).fit(Z)
        if len(set(km.labels_)) < 2:
            continue
        sc = silhouette_score(Z, km.labels_)
        if sc > bs:
            best, bk, bs = km, k, sc
    if best is None:
        raise Learning(len(days), max(15, len(days) + 5))
    labels = best.labels_
    score = {c: float(F[labels == c][:, 2].mean() - F[labels == c][:, 1].mean()) for c in range(bk)}
    order = sorted(score, key=score.get, reverse=True)
    names = list(NAMES[bk])
    if bk == 4:
        mid = order[1:3]; light = min(mid, key=lambda c: F[labels == c][:, 0].mean())
        name_of = {order[0]: names[0], light: "Light day", [c for c in mid if c != light][0]: "Steady day", order[3]: names[3]}
    else:
        name_of = {c: names[i] for i, c in enumerate(order)}
        if bk == 3 and F[labels == order[1]][:, 0].mean() < 0.6 * F[:, 0].mean():
            name_of[order[1]] = "Light day"
    kinds = [name_of[l] for l in labels]
    cut = int(0.7 * len(days)); acc = base = None
    if len(days) - cut >= 4:
        tr, te = kinds[:cut], kinds[cut:]
        common = Counter(tr).most_common(1)[0][0]
        wd = {w: Counter(k for d, k in zip(days[:cut], tr) if d.weekday() == w) for w in range(7)}
        pred = [(wd[d.weekday()].most_common(1)[0][0] if wd[d.weekday()] else common) for d in days[cut:]]
        acc = float(np.mean([p == t for p, t in zip(pred, te)])); base = float(np.mean([common == t for t in te]))
    metrics = {"silhouette": float(bs), "k": bk, "accuracy": acc, "baseline_accuracy": base, "baseline": "always guessing your commonest type",
               "improvement": None if acc is None or base is None else float(1 - (1 - acc) / (1 - base)) if base < 1 else 0.0}
    return {"days": days, "kinds": kinds, "F": F, "names": list(dict.fromkeys(name_of.values()))}, metrics, len(days)


def predict(state):
    days, kinds, F, names = state["days"], state["kinds"], state["F"], state["names"]
    clusters = []
    for n in names:
        idx = [i for i, k in enumerate(kinds) if k == n]
        if not idx:
            continue
        clusters.append({"name": n, "blurb": BLURB[n], "days": len(idx), "share": round(len(idx) / len(days), 2), "avg_total_min": round(float(F[idx, 0].mean())),
                         "avg_distracting": round(float(F[idx, 1].mean()), 2), "avg_productive": round(float(F[idx, 2].mean()), 2), "avg_focus_min": round(float(F[idx, 5].mean()))})
    tomorrow = date.today() + timedelta(days=1)
    same = Counter(k for d, k in zip(days, kinds) if d.weekday() == tomorrow.weekday())
    allc = Counter(kinds)
    probs = {n: (same.get(n, 0) + 1.0 * allc.get(n, 0) / len(days)) / (sum(same.values()) + 1.0) for n in names}
    tot = sum(probs.values()); probs = {n: round(p / tot, 2) for n, p in probs.items()}
    top = max(probs, key=probs.get)
    recent = [{"day": d.isoformat(), "weekday": d.strftime("%a"), "type": k, "total_min": round(float(f[0]))} for d, k, f in list(zip(days, kinds, F))[-14:]]
    return {"clusters": sorted(clusters, key=lambda c: names.index(c["name"])), "tomorrow": {"date": tomorrow.isoformat(), "weekday": tomorrow.strftime("%A"), "probs": probs, "top": top, "blurb": BLURB[top], "based_on": sum(same.values())},
            "recent": recent}
