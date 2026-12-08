"""Activity: guess the category of apps and sites that were never categorised, from their names (character n-gram TF-IDF + linear SVM)."""
from __future__ import annotations

import csv
import re
from collections import Counter

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.svm import LinearSVC

from .. import config, db
from . import Learning

SPEC = {"name": "categorizer", "tab": "activity", "title": "Smart categories", "algorithm": "TF-IDF character n-grams + linear SVM", "needed": 200, "unit": "labelled names",
        "question": "What category is this app or site?"}


def clean(name: str) -> str:
    s = (name or "").lower().strip()
    s = re.sub(r"\.(exe|app|com|net|org|io|co|in|tv|me|us|uk|app)$", "", s)
    return re.sub(r"[\W_]+", " ", s).strip()


def _dataset() -> tuple[list[str], list[str]]:
    X, y, seen = [], [], set()
    path = config.BASE_DIR / "data" / "categories.csv" if hasattr(config, "BASE_DIR") else None
    if path is None or not path.exists():
        from pathlib import Path
        path = Path(__file__).resolve().parents[2] / "data" / "categories.csv"
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            k = clean(r["Name"])
            if k and k not in seen:
                seen.add(k); X.append(k); y.append(r["Category"])
    for r in db.rows("SELECT name, category FROM custom_categories"):
        k = clean(r["name"])
        X.append(k); y.append(r["category"])
        X.append(k); y.append(r["category"])
    return X, y


def fit():
    X, y = _dataset()
    if len(X) < 200:
        raise Learning(len(X), 200, "labelled names")
    cnt = Counter(y)
    keep = [i for i, c in enumerate(y) if cnt[c] >= 5]
    X, y = [X[i] for i in keep], [y[i] for i in keep]
    Xa, Xb, ya, yb = train_test_split(X, y, test_size=0.2, random_state=1)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2)
    clf = LinearSVC(C=0.6).fit(vec.fit_transform(Xa), ya)
    D = clf.decision_function(vec.transform(Xb))
    cls = clf.classes_
    acc = float(np.mean(cls[D.argmax(1)] == np.array(yb)))
    top3 = float(np.mean([yb[i] in cls[np.argsort(-D[i])[:3]] for i in range(len(yb))]))
    base = Counter(ya).most_common(1)[0][1] / len(ya)
    vec2 = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2)
    final = LinearSVC(C=0.6).fit(vec2.fit_transform(X), y)
    metrics = {"accuracy": acc, "top3": top3, "baseline_accuracy": base, "baseline": "always guessing the most common category", "improvement": 1 - (1 - acc) / (1 - base), "classes": len(cls)}
    return {"vec": vec2, "clf": final}, metrics, len(X)


def guess(state, names: list[str], k: int = 3) -> list[list[dict]]:
    vec, clf = state["vec"], state["clf"]
    D = clf.decision_function(vec.transform([clean(n) for n in names]))
    if D.ndim == 1:
        D = np.stack([-D, D], axis=1)
    P = np.exp(4 * (D - D.max(1, keepdims=True))); P /= P.sum(1, keepdims=True)
    out = []
    for p in P:
        idx = np.argsort(-p)[:k]
        out.append([{"category": str(clf.classes_[i]), "confidence": round(float(p[i]), 2)} for i in idx])
    return out


def predict(state, text: str = "", limit: int = 12):
    if text.strip():
        return {"name": text, "guesses": guess(state, [text])[0]}
    rows = db.rows("SELECT CASE WHEN is_website=1 AND website<>'' THEN website ELSE app_display END n, is_website w, COUNT(*) c, SUM(duration_sec) s FROM usage "
                   "WHERE category='Uncategorized' AND n IS NOT NULL GROUP BY n, w ORDER BY s DESC LIMIT 40")
    names = [r["n"] for r in rows]
    gs = guess(state, names) if names else []
    items = []
    for r, g in zip(rows, gs):
        items.append({"name": r["n"], "kind": "website" if r["w"] else "app", "minutes": round((r["s"] or 0) / 60, 1), "visits": r["c"], "guesses": g, "category": g[0]["category"], "confidence": g[0]["confidence"],
                      "class": db.category_class(g[0]["category"])})
    return {"items": items[:limit], "pending": len(rows)}
