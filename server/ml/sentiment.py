"""Notebook mood reader: is this page positive or negative, and which quote or story fits it?"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import Ridge

from . import data
from .sentiment_text import clean, stack_feats

SPEC = {"name": "sentiment", "tab": "notebook", "title": "Mood reader", "algorithm": "Pretrained TF-IDF logistic regression + VADER lexicon (stacked), personal ridge calibration", "needed": 0, "unit": "labelled texts",
        "question": "Does this page sound positive or negative, and which quote or story fits it?"}
MODEL_PATH = Path(__file__).with_name("models") / "sentiment.npz"
META_PATH = Path(__file__).with_name("models") / "sentiment_meta.json"
_M: dict | None = None
_VADER = None


def _load() -> dict:
    global _M
    if _M is None:
        z = np.load(MODEL_PATH, allow_pickle=False)
        vocab = [str(w) for w in z["vocab"]]
        cv = CountVectorizer(preprocessor=clean, ngram_range=(1, 2), vocabulary={w: i for i, w in enumerate(vocab)}, token_pattern=r"(?u)\b[\w']+\b")
        _M = {"cv": cv, "idf": z["idf"].astype(np.float64), "coef": z["coef"].astype(np.float64), "b": float(z["intercept"]), "sw": z["stack_w"].astype(np.float64), "sb": z["stack_b"].astype(np.float64)}
    return _M


def _vader(text: str) -> float:
    global _VADER
    if _VADER is None:
        try:
            from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
            _VADER = SentimentIntensityAnalyzer()
        except Exception:
            _VADER = False
    return float(_VADER.polarity_scores(text)["compound"]) if _VADER else 0.0


def probabilities(texts: list[str]) -> np.ndarray:
    """P(negative), P(neutral), P(positive) for each text: an (n, 3) array."""
    m = _load()
    C = m["cv"].transform(texts).astype(np.float64)
    C.data = 1.0 + np.log(C.data)
    C = C.multiply(m["idf"]).tocsr()
    norm = np.sqrt(C.multiply(C).sum(axis=1)).A1
    norm[norm == 0] = 1.0
    d = (C @ m["coef"]) / norm + m["b"]
    v = np.array([_vader(t) for t in texts])
    z = stack_feats(d, v) @ m["sw"].T + m["sb"]
    z -= z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def tone_of(p: np.ndarray) -> dict:
    """p = [negative, neutral, positive]."""
    k = int(np.argmax(p))
    return {"label": ("negative", "neutral", "positive")[k], "score": round(float(p[2] - p[0]), 2), "confidence": round(float(p[k]), 2),
            "probabilities": {"negative": round(float(p[0]), 2), "neutral": round(float(p[1]), 2), "positive": round(float(p[2]), 2)}}


def read(text: str) -> dict | None:
    """Tone of one piece of writing, or None when it is too short to judge."""
    if len(re.findall(r"[A-Za-z']+", text)) < 4:
        return None
    return tone_of(probabilities([text])[0])


TOPICS = [
    ("focus", r"\b(scroll\w*|phone|video\w*|feed\w*|social|distract\w*|procrastinat\w*|wast\w+|tabs?|notifications?|netflix|youtube|instagram|reddit|focus\w*|concentrat\w+)\b"),
    ("rest", r"\b(tired|exhaust\w*|sleep\w*|slept|insomnia|drain\w*|worn|burn\w*|rest\w*|nap)\b"),
    ("health", r"\b(headache|water|drink|hydrat\w*|sick|ill|pain|ache\w*|run|gym|workout|exercise|walk\w*|stretch\w*|health\w*)\b"),
    ("calm", r"\b(anxi\w+|stress\w*|worr\w+|overwhelm\w*|panic\w*|nervous|deadline|pressure|scared|fear\w*|restless)\b"),
    ("nature", r"\b(sun\w*|park|garden\w*|outside|forest|trees?|walk\w*|rain|river|lake|mountain\w*|dog|birds?|sky|weather)\b"),
    ("time", r"\b(late|deadline|behind|schedule|plan\w*|week|month|routine|hours?)\b"),
]


def theme_for(text: str, label: str, day: date | None = None) -> str:
    """The Daily theme that suits how the page sounds."""
    t = text.lower()
    hits = [k for k, rx in TOPICS if re.search(rx, t)]
    seed = (day or date.today()).toordinal()
    if label == "negative":
        for k in ("calm", "rest", "focus", "health"):
            if k in hits:
                return k
        return ("resilience", "calm", "rest")[seed % 3]
    if label == "positive":
        for k in ("nature", "focus", "time", "health"):
            if k in hits:
                return {"time": "growth"}.get(k, k)
        return ("growth", "focus", "nature")[seed % 3]
    return ("growth", "time", "focus", "nature")[seed % 4]


def suggestion(text: str, tone: dict, day: date | None = None) -> dict:
    """A quote and a story chosen by the tone of the page (and what it mentions), stable for the same page."""
    from .. import wisdom
    th = theme_for(text, tone["label"], day)
    rng_day = day or date.today()
    q, s = wisdom._pick("quote", rng_day, th), wisdom._pick("story", rng_day, th)
    why = {"negative": "Something steady to carry with you, for the rest of today.",
           "positive": "Something to keep that good momentum going.",
           "neutral": "A little something to take into the rest of your day."}[tone["label"]]
    return {"theme": th, "theme_name": wisdom.THEMES[th], "why": why, "quote": wisdom._quote(q), "story": wisdom._story(s)}


def fit():
    _load()
    ents = [e for e in data.journal() if len((e["title"] + " " + e["body"]).split()) >= 6]
    rated = [e for e in ents if e["mood"]]
    meta = json.loads(META_PATH.read_text()) if META_PATH.exists() else {}
    base3 = meta.get("diary_check", {}).get("vader_only_3class")
    acc3 = meta.get("diary_check", {}).get("accuracy_3class")
    metrics: dict = {"pretrained_holdout_accuracy": meta.get("holdout", {}).get("pos_vs_neg_accuracy"), "pretrained_diary_accuracy": meta.get("diary_check", {}).get("accuracy_3class"),
                     "trained_on": sum(meta.get("data", {}).get(k, 0) for k in ("tweets", "sentences", "neutral")), "rated_pages": len(rated),
                     "baseline": "the word list alone, on 110 held-out diary lines",
                     "improvement": (1 - (1 - acc3) / max(1 - base3, 0.02)) if acc3 is not None and base3 is not None else None}
    calib = None
    if len(rated) >= 10:
        P = probabilities([f"{e['title']}. {e['body']}" for e in rated])
        y = np.array([e["mood"] for e in rated], dtype=float)
        X = (P[:, 2] - P[:, 0]).reshape(-1, 1)
        errs, base = [], []
        for k in range(len(y)):
            tr = [j for j in range(len(y)) if j != k]
            r = Ridge(alpha=1.0).fit(X[tr], y[tr])
            errs.append(abs(float(np.clip(r.predict(X[k:k + 1])[0], 1, 5)) - y[k])); base.append(abs(y[tr].mean() - y[k]))
        mae, bmae = float(np.mean(errs)), float(np.mean(base))
        corr = float(np.corrcoef(X[:, 0], y)[0, 1]) if np.std(X[:, 0]) > 1e-9 and np.std(y) > 1e-9 else 0.0
        metrics.update({"mood_mae": mae, "mood_baseline_mae": bmae, "mood_correlation": corr, "mood_improvement": (1 - mae / bmae) if bmae > 1e-9 else None})
        if bmae > 1e-9 and mae < bmae:
            calib = Ridge(alpha=1.0).fit(X, y)
    else:
        metrics["note"] = f"Works from the first page. Rate the mood on {10 - len(rated)} more page(s) and it also learns how you rate your own days."
    return {"calib": calib, "n_rated": len(rated)}, metrics, int(metrics["trained_on"])


def predict(st, title: str = "", body: str = "", day: str = "", exclude_id: int | None = None):
    text = f"{title}. {body}".strip(". ")
    tone = read(text)
    out = {"tone": None, "mood": None, "suggestion": None, "words": len(text.split())}
    if not tone:
        return out
    out["tone"] = tone
    if st.get("calib") is not None:
        v = float(np.clip(st["calib"].predict(np.array([[tone["score"]]]))[0], 1, 5))
        out["mood"] = {"value": round(v, 1), "label": ["Rough", "Low", "Okay", "Good", "Great"][int(round(v)) - 1]}
    try:
        d = date.fromisoformat(day) if day else date.today()
    except ValueError:
        d = date.today()
    out["suggestion"] = suggestion(text, tone, d)
    return out
