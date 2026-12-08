"""Train the Notebook's sentiment model and save it where the app loads it from."""
from __future__ import annotations

import csv
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, train_test_split
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from sklearn.naive_bayes import ComplementNB
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from server.ml.sentiment_text import clean, stack_feats  # noqa: E402

CACHE = ROOT / "scripts" / ".cache"
BASE = "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/"
OUT = ROOT / "server" / "ml" / "models" / "sentiment.npz"


def fetch(name: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    z = CACHE / f"{name}.zip"
    if not z.exists():
        print("downloading", name)
        urllib.request.urlretrieve(BASE + name + ".zip", z)
    d = CACHE / name
    if not d.exists():
        zipfile.ZipFile(z).extractall(CACHE)
    return d


def load_tweets() -> tuple[list[str], list[int]]:
    d = fetch("twitter_samples")
    X, y = [], []
    for fn, lab in (("positive_tweets.json", 1), ("negative_tweets.json", 0)):
        for line in (d / fn).read_text(encoding="utf8").splitlines():
            if line.strip():
                X.append(json.loads(line)["text"]); y.append(lab)
    return X, y


def load_sentences() -> tuple[list[str], list[int]]:
    d = fetch("sentence_polarity")
    X, y = [], []
    for fn, lab in (("rt-polarity.pos", 1), ("rt-polarity.neg", 0)):
        for line in (d / fn).read_text(encoding="latin-1").splitlines():
            if line.strip():
                X.append(line.strip()); y.append(lab)
    return X, y


def load_neutral() -> list[str]:
    """Pang & Lee subjectivity v1.0, the 5,000 OBJECTIVE sentences (plot summaries): plain statements of fact, used as the neutral class."""
    d = fetch("subjectivity")
    return [l.strip() for l in (d / "plot.tok.gt9.5000").read_text(encoding="latin-1").splitlines() if l.strip()]


LABELS = ["negative", "neutral", "positive"]


def load_diary() -> tuple[list[str], list[int]]:
    X, y = [], []
    with open(ROOT / "data" / "diary_check.csv", encoding="utf8") as f:
        for r in csv.DictReader(f):
            X.append(r["text"]); y.append(LABELS.index(r["label"]))
    return X, y


def vec() -> TfidfVectorizer:
    return TfidfVectorizer(preprocessor=clean, ngram_range=(1, 2), min_df=2, max_df=0.6, sublinear_tf=True, max_features=60000, token_pattern=r"(?u)\b[\w']+\b")


def oof_cross(X, y, src, rows):
    """Out-of-fold TF-IDF scores that mimic meeting a NEW kind of text: posts are scored by a model that never saw posts, sentences by one that never saw sentences."""
    out = np.zeros(len(X))
    for g in (0, 1):
        te = rows[src[rows] == g]; tr = rows[src[rows] == 1 - g]
        v = vec(); clf = LogisticRegression(C=4, max_iter=3000).fit(v.fit_transform([X[i] for i in tr]), y[tr])
        out[te] = clf.decision_function(v.transform([X[i] for i in te]))
    return out


def fit_stack(d, v, y3, n_polar):
    """3-class stacker."""
    n_ne = len(d) - n_polar
    w = np.r_[np.ones(n_polar), np.full(n_ne, n_polar / n_ne * 0.5)]
    return LogisticRegression(C=1, max_iter=3000).fit(stack_feats(d, v), y3, sample_weight=w)


def stack_proba(st, d, v):
    return st.predict_proba(stack_feats(d, v))


def main() -> None:
    t0 = time.time()
    tw, tw_y = load_tweets(); se, se_y = load_sentences(); ne = load_neutral(); di, di_y = load_diary()
    X = tw + se
    y = np.array(tw_y + se_y)
    src = np.array([0] * len(tw) + [1] * len(se))
    di_y = np.array(di_y)
    print(f"{len(tw)} posts + {len(se)} sentences for polarity, {len(ne)} neutral sentences for the neutral band, {len(di)} diary lines for the final check")
    rep = {"data": {"tweets": len(tw), "sentences": len(se), "neutral": len(ne), "diary": len(di)}}
    an = SentimentIntensityAnalyzer()
    vd = lambda L: np.array([an.polarity_scores(t)["compound"] for t in L])
    V, Vn, Vd = vd(X), vd(ne), vd(di)

    cands = {
        "Logistic regression (C=4)": lambda: LogisticRegression(C=4, max_iter=3000),
        "Logistic regression (C=1)": lambda: LogisticRegression(C=1, max_iter=3000),
        "Linear SVM": lambda: LinearSVC(C=0.4),
        "Complement naive Bayes": lambda: ComplementNB(alpha=0.5),
    }
    cv = StratifiedKFold(5, shuffle=True, random_state=7)
    table = []
    for name, mk in cands.items():
        accs, f1s = [], []
        for tr, te in cv.split(X, y):
            v = vec(); A = v.fit_transform([X[i] for i in tr]); clf = mk().fit(A, y[tr]); p = clf.predict(v.transform([X[i] for i in te]))
            accs.append(accuracy_score(y[te], p)); f1s.append(f1_score(y[te], p))
        table.append({"model": name, "accuracy": float(np.mean(accs)), "f1": float(np.mean(f1s)), "std": float(np.std(accs))})
        print(f"  {name:32s} acc {np.mean(accs):.3f} ± {np.std(accs):.3f}  f1 {np.mean(f1s):.3f}")
    rep["cv"] = table

    cross = {}
    for a, b, nm in ((0, 1, "posts -> sentences"), (1, 0, "sentences -> posts")):
        v = vec(); ia, ib = np.where(src == a)[0], np.where(src == b)[0]
        clf = LogisticRegression(C=4, max_iter=3000).fit(v.fit_transform([X[i] for i in ia]), y[ia])
        cross[nm] = float(accuracy_score(y[ib], clf.predict(v.transform([X[i] for i in ib]))))
        print("  cross-domain", nm, f"{cross[nm]:.3f}")
    rep["cross_domain"] = cross
    rep["vader_alone"] = {"posts": float(accuracy_score(y[src == 0], V[src == 0] > 0)), "sentences": float(accuracy_score(y[src == 1], V[src == 1] > 0))}

    idx = np.arange(len(X)); tr, te = train_test_split(idx, test_size=0.15, stratify=y, random_state=3)
    v = vec(); A = v.fit_transform([X[i] for i in tr]); lr = LogisticRegression(C=4, max_iter=3000)
    oof = oof_cross(X, y, src, tr); lr.fit(A, y[tr])
    st = fit_stack(np.r_[oof[tr], lr.decision_function(v.transform(ne))], np.r_[V[tr], Vn], np.r_[np.where(y[tr] == 1, 2, 0), np.ones(len(ne), int)], len(tr))
    P_te = stack_proba(st, lr.decision_function(v.transform([X[i] for i in te])), V[te])
    rep["holdout"] = {"n": len(te), "pos_vs_neg_accuracy": float(accuracy_score(y[te], P_te[:, 2] > P_te[:, 0])), "pos_vs_neg_auc": float(roc_auc_score(y[te], P_te[:, 2] - P_te[:, 0])),
                      "tfidf_only_accuracy": float(accuracy_score(y[te], lr.predict(v.transform([X[i] for i in te]))))}
    P_di = stack_proba(st, lr.decision_function(v.transform(di)), Vd); pred = P_di.argmax(1); pn = di_y != 1
    rep["diary_check"] = {"n": len(di), "accuracy_3class": float(accuracy_score(di_y, pred)), "macro_f1": float(f1_score(di_y, pred, average="macro")),
                          "pos_vs_neg_accuracy": float(accuracy_score(di_y[pn] == 2, P_di[pn, 2] > P_di[pn, 0])), "pos_vs_neg_auc": float(roc_auc_score(di_y[pn] == 2, (P_di[:, 2] - P_di[:, 0])[pn])),
                          "neutral_recall": float((pred[~pn] == 1).mean()),
                          "tfidf_only_pos_vs_neg": float(accuracy_score(di_y[pn] == 2, lr.predict(v.transform([t for t, k in zip(di, pn) if k])))),
                          "vader_only_3class": float(accuracy_score(di_y, np.where(Vd > 0.25, 2, np.where(Vd < -0.25, 0, 1))))}
    print("  holdout", rep["holdout"]); print("  diary", rep["diary_check"])

    v = vec(); A = v.fit_transform(X); clf = LogisticRegression(C=4, max_iter=3000)
    oof = oof_cross(X, y, src, np.arange(len(X))); clf.fit(A, y)
    st = fit_stack(np.r_[oof, clf.decision_function(v.transform(ne))], np.r_[V, Vn], np.r_[np.where(y == 1, 2, 0), np.ones(len(ne), int)], len(X))
    vocab = sorted(v.vocabulary_, key=v.vocabulary_.get)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT, idf=v.idf_.astype(np.float32), coef=clf.coef_[0].astype(np.float32), intercept=np.float32(clf.intercept_[0]), vocab=np.array(vocab),
                        stack_w=st.coef_.astype(np.float32), stack_b=st.intercept_.astype(np.float32), version=np.array("3"))
    rep["model"] = {"features": len(vocab), "bytes": OUT.stat().st_size, "seconds": round(time.time() - t0, 1)}
    rep["top_negative"] = [vocab[i] for i in np.argsort(clf.coef_[0])[:12]]; rep["top_positive"] = [vocab[i] for i in np.argsort(clf.coef_[0])[::-1][:12]]
    (CACHE / "sentiment_report.json").write_text(json.dumps(rep, indent=1))
    (OUT.parent / "sentiment_meta.json").write_text(json.dumps({k: rep[k] for k in ("data", "holdout", "diary_check", "cross_domain", "vader_alone", "model", "cv")}, indent=1))
    print("saved", OUT, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
