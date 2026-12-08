"""Notebook: related pages and tag suggestions from what you write (TF-IDF + nearest neighbours), and a guess..."""
from __future__ import annotations

from collections import Counter
from datetime import date

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from . import Learning, data

SPEC = {"name": "notes", "tab": "notebook", "title": "Writing assistant", "algorithm": "TF-IDF nearest neighbours + ridge regression", "needed": 8, "unit": "pages",
        "question": "What does this page relate to, how should I tag it, and how was I feeling?"}


def _text(e: dict) -> str:
    return f"{e['title']} {e['title']} {e['body']}"


def _day_feats(d: date) -> list[float]:
    a = data.hourly().get(d)
    if a is None or a.sum() == 0:
        return [0.0, 0.0, 0.0, 0.0]
    T = float(a.sum())
    fh = data.focus_hourly().get(d)
    return [T / 3600, float(a[:, 2].sum() / T), float(a[:, 0].sum() / T), float(fh.sum() / 3600) if fh is not None else 0.0]


def _vec() -> TfidfVectorizer:
    return TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=1, max_df=0.9)


def fit():
    ents = [e for e in data.journal() if len((e["title"] + " " + e["body"]).split()) >= 8]
    if len(ents) < 8:
        raise Learning(len(ents), 8, "pages")
    vec = _vec(); M = vec.fit_transform([_text(e) for e in ents])
    S = (M @ M.T).toarray(); np.fill_diagonal(S, 0)
    tagged = [i for i, e in enumerate(ents) if e["tags"]]
    hits = base = n = 0
    allt = Counter(t for e in ents for t in e["tags"])
    for i in tagged:
        votes = Counter()
        for j in np.argsort(-S[i])[:5]:
            for t in ents[j]["tags"]:
                votes[t] += S[i, j]
        if not votes:
            continue
        n += 1; top = votes.most_common(1)[0][0]
        hits += top in ents[i]["tags"]
        common = next((t for t, _ in allt.most_common() if not (allt[t] == 1 and False)), None)
        base += common in ents[i]["tags"]
    metrics = {"tag_precision": hits / n if n else None, "baseline_tag_precision": base / n if n else None, "baseline": "always suggesting your most-used tag", "tagged_pages": len(tagged)}
    metrics["improvement"] = (1 - (1 - hits / n) / max(1e-6, 1 - base / n)) if n >= 6 and base / n < 1 else None
    mood_i = [i for i, e in enumerate(ents) if e["mood"]]
    mood = None
    if len(mood_i) >= 12:
        y = np.array([ents[i]["mood"] for i in mood_i], dtype=float)
        F = np.array([_day_feats(date.fromisoformat(ents[i]["day"])) for i in mood_i]); sc = StandardScaler().fit(F)
        X = hstack([M[mood_i], csr_matrix(sc.transform(F))]).tocsr()
        errs, base_errs = [], []
        for k in range(len(y)):
            tr = [j for j in range(len(y)) if j != k]
            r = Ridge(alpha=1.5).fit(X[tr], y[tr]); errs.append(abs(float(np.clip(r.predict(X[k])[0], 1, 5)) - y[k])); base_errs.append(abs(y[tr].mean() - y[k]))
        mood = {"model": Ridge(alpha=1.5).fit(X, y), "sc": sc, "mae": float(np.mean(errs)), "base": float(np.mean(base_errs))}
        metrics.update({"mood_mae": mood["mae"], "mood_baseline_mae": mood["base"], "mood_improvement": (1 - mood["mae"] / mood["base"]) if mood["base"] > 1e-9 else None})
        if metrics["improvement"] is None:
            metrics["improvement"] = metrics["mood_improvement"]
        if mood["base"] <= 1e-9:
            mood = None
    return {"ents": ents, "vec": vec, "M": M, "mood": mood}, metrics, len(ents)


def predict(st, title: str = "", body: str = "", day: str = "", exclude_id: int | None = None):
    ents, vec, M = st["ents"], st["vec"], st["M"]
    q = f"{title} {title} {body}".strip()
    out = {"related": [], "tags": [], "mood": None, "words": len(q.split())}
    if len(q.split()) < 4:
        return out
    v = vec.transform([q]); sims = (M @ v.T).toarray().ravel()
    if exclude_id is not None:
        for i, e in enumerate(ents):
            if e["id"] == exclude_id:
                sims[i] = 0
    order = [i for i in np.argsort(-sims) if sims[i] > 0.05][:4]
    out["related"] = [{"id": ents[i]["id"], "title": ents[i]["title"] or "Untitled", "day": ents[i]["day"], "similarity": round(float(sims[i]), 2)} for i in order[:3]]
    votes = Counter(); tot = 0.0
    for i in order:
        for t in ents[i]["tags"]:
            votes[t] += sims[i]
        tot += sims[i]
    out["tags"] = [{"tag": t, "score": round(float(s / tot), 2)} for t, s in votes.most_common(4)] if tot else []
    mo = st["mood"]
    if mo and mo["mae"] < mo["base"]:
        d = date.fromisoformat(day) if day else date.today()
        X = hstack([vec.transform([q]), csr_matrix(mo["sc"].transform([_day_feats(d)]))]).tocsr()
        val = float(np.clip(mo["model"].predict(X)[0], 1, 5))
        out["mood"] = {"value": round(val, 1), "label": ["Rough", "Low", "Okay", "Good", "Great"][int(round(val)) - 1], "mae": round(mo["mae"], 2)}
    return out
