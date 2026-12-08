"""End-of-day forecasting: "given what I have done by this hour, how much will the whole day add up to?"

Trains a gradient-boosted regressor on every (past day, hour of the day) snapshot to predict the *rest of the day*, and backtests it on
the most recent days against two simple baselines. The better of the model and the best baseline is the one that is used.
"""
from __future__ import annotations

from datetime import date

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import Learning

HOURS = list(range(7, 22))
TEST_HOURS = (9, 12, 15, 18)
PRIOR_DAYS = 14


def _prior(days: list[date], i: int, arr: dict, h: int):
    """What the days before day i looked like at hour h (causal: only earlier days)."""
    prev = days[max(0, i - PRIOR_DAYS):i]
    cum = np.array([arr[d][:h].sum() for d in prev]); rem = np.array([arr[d][h:].sum() for d in prev]); tot = cum + rem
    wd = [arr[d].sum() for d in days[:i] if d.weekday() == days[i].weekday()][-4:]
    return float(cum.mean()), float(rem.mean()), float(tot.mean()), float(np.mean(wd)) if wd else float(tot.mean())


def _robust(days: list[date], i: int, arr: dict, h: int):
    """Median-based "typical" values. Days are skewed (a few huge ones), so the median is a much better guess for a normal day than the mean.
    Returns (typical rest of day, typical so-far) over the last 6 weeks of days of the same kind (weekday or weekend)."""
    kind = days[i].weekday() >= 5
    pool = [d for d in days[max(0, i - 42):i] if (d.weekday() >= 5) == kind] or days[max(0, i - 28):i]
    if not pool:
        return 0.0, 0.0
    return float(np.median([arr[d][h:].sum() for d in pool])), float(np.median([arr[d][:h].sum() for d in pool]))


def features(days: list[date], i: int, arr: dict, h: int, today: np.ndarray | None = None):
    d = days[i]
    a = arr[d] if today is None else today
    pc, pr_mean, pt, pw = _prior(days, i, arr, h)
    mr, mc = _robust(days, i, arr, h)
    pr = mr if mr > 0 else pr_mean
    cum = float(a[:h].sum()); last3 = float(a[max(0, h - 3):h].sum())
    ratio = cum / mc if mc > 0 else (cum / pc if pc > 0 else 1.0)
    row = [h, d.weekday() >= 5, cum, last3, pt, pw, pr_mean, min(3.0, ratio), mr] + [d.weekday() == k for k in range(7)]
    return np.array(row, dtype=float), pr, cum, ratio


BASE_NAMES = {"typical": "your typical rest of the day", "typical_mean": "your average rest of the day", "pace": "your pace so far", "pace_mean": "your pace so far (against the average)"}


def _baselines(pr: float, ratio: float, pr_mean: float | None = None):
    """Four simple guesses. The median-based ones are usually better because a few huge days drag a mean upwards."""
    pm = pr if pr_mean is None else pr_mean
    r = float(np.clip(ratio, 0.4, 2.0) ** 0.5)
    return {"typical": pr, "typical_mean": pm, "pace": pr * r, "pace_mean": pm * r}


def _rows(days, arr, idxs, hours):
    X, y, base = [], [], []
    for i in idxs:
        for h in hours:
            x, pr, cum, ratio = features(days, i, arr, h)
            X.append(x); y.append(float(arr[days[i]][h:].sum())); base.append(_baselines(pr, ratio, float(x[6])))
    return np.array(X), np.array(y), base


def _gbr():
    return GradientBoostingRegressor(n_estimators=140, max_depth=3, learning_rate=0.05, subsample=0.8, min_samples_leaf=6, random_state=7)


def _ridge():
    """A plain regularised linear model."""
    return make_pipeline(StandardScaler(), Ridge(alpha=30.0))


def _hgb():
    """Histogram gradient boosting: boosting with binned features and strong leaf-size / L2 limits."""
    return HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=120, min_samples_leaf=40, l2_regularization=5.0, random_state=7)


def _extra():
    """Extremely randomised trees average many very different trees, which smooths out the noise of a short history."""
    return ExtraTreesRegressor(n_estimators=150, min_samples_leaf=25, max_features=0.6, random_state=7, n_jobs=1)


class _Ensemble:
    """The average of several different tree models."""
    def __init__(self):
        self.parts = [_gbr(), _hgb(), _extra()]

    def fit(self, X, y):
        for m in self.parts:
            m.fit(X, y)
        return self

    def predict(self, X):
        return np.mean([m.predict(X) for m in self.parts], axis=0)


class _Shrunk:
    """Half the tree ensemble, half the "typical rest of the day" rule. A strong simple rule plus a model that can see more usually beats either on its own."""
    def __init__(self):
        self.m = _Ensemble()

    def fit(self, X, y):
        self.m.fit(X, y)
        return self

    def predict(self, X):
        return 0.5 * self.m.predict(X) + 0.5 * X[:, 8]


CANDIDATES = {"tree ensemble shrunk towards the typical day": _Shrunk, "tree ensemble (boosting + extra trees)": _Ensemble, "gradient boosting": _gbr, "histogram boosting": _hgb, "extra trees": _extra, "ridge regression": _ridge}


def _choose(days, arr, train_idx, hours) -> str:
    """Pick between the candidate models using only the training days: fit on the earlier part, score on the later part."""
    idx = list(train_idx)
    cut = int(0.75 * len(idx))
    if cut < 6 or len(idx) - cut < 3:
        return "tree ensemble shrunk towards the typical day"
    Xa, ya, _ = _rows(days, arr, idx[:cut], hours); Xb, yb, _ = _rows(days, arr, idx[cut:], hours)
    scores = {k: float(np.abs(np.maximum(0, mk().fit(Xa, ya).predict(Xb)) - yb).mean()) for k, mk in CANDIDATES.items()}
    return min(scores, key=scores.get)


def fit(arr: dict, min_days: int = 10, scale: float = 1.0):
    """arr: {day: array(24)} of the quantity per hour. Returns (state, metrics, n_days)."""
    days = sorted(d for d, a in arr.items() if float(a.sum()) > 0)
    if len(days) < min_days:
        raise Learning(len(days), min_days)
    n_test = max(4, int(0.3 * len(days)))
    split = len(days) - n_test
    if split < 6:
        raise Learning(len(days), min_days + 4)
    Xtr, ytr, btr = _rows(days, arr, range(5, split), HOURS)
    Xte, yte, bte = _rows(days, arr, range(split, len(days)), TEST_HOURS)
    kind = _choose(days, arr, range(5, split), HOURS)
    m = CANDIDATES[kind]().fit(Xtr, ytr)
    pred = np.maximum(0, m.predict(Xte))
    mae_m = float(np.abs(pred - yte).mean())
    mae = {k: float(np.abs(np.array([b[k] for b in bte]) - yte).mean()) for k in BASE_NAMES}
    best_k = min(BASE_NAMES, key=lambda k: float(np.abs(np.array([b[k] for b in btr]) - ytr).mean()))
    use_model = mae_m <= mae[best_k] * 0.97
    resid = (yte - pred) if use_model else (yte - np.array([b[best_k] for b in bte]))
    Xall, yall, _ = _rows(days, arr, range(5, len(days)), HOURS)
    final = CANDIDATES[kind]().fit(Xall, yall)
    metrics = {"mae": (mae_m if use_model else mae[best_k]) * scale, "baseline_mae": mae[best_k] * scale, "baseline": BASE_NAMES[best_k],
               "improvement": max(0.0, 1 - mae_m / mae[best_k]) if (use_model and mae[best_k] > 0) else 0.0, "model_mae": mae_m * scale, "test_days": n_test,
               "method": kind if use_model else BASE_NAMES[best_k],
               "model_kind": kind, "note": "" if use_model else "The model did not beat a simple average on days it had not seen, so the simple average is used. It will switch when the model earns it."}
    state = {"model": final, "use_model": use_model, "base": best_k, "resid": resid, "days": days, "arr": arr}
    return state, metrics, len(days)


def predict(state: dict, today: np.ndarray, now_hour: int, today_date: date, scale: float = 1.0) -> dict:
    """Projection for the end of today."""
    days = [d for d in state["days"] if d < today_date]
    arr = dict(state["arr"]); arr[today_date] = today
    allday = days + [today_date]
    h = int(min(max(now_hour, 6), 23))
    x, pr, cum, ratio = features(allday, len(allday) - 1, arr, h, today=today)
    if state["use_model"]:
        rem = float(max(0.0, state["model"].predict(x.reshape(1, -1))[0]))
    else:
        rem = _baselines(pr, ratio, float(x[6]))[state["base"]]
    res = state["resid"] if len(state["resid"]) >= 8 else np.array([0.0])
    samples = np.maximum(0, rem + res)
    total = lambda r: (cum + r) * scale
    usual = float(np.mean([arr[d].sum() for d in days[-PRIOR_DAYS:]])) * scale if days else 0.0
    return {"so_far": cum * scale, "rest": rem * scale, "projected": total(rem), "p10": total(float(np.percentile(samples, 10))), "p90": total(float(np.percentile(samples, 90))),
            "usual": usual, "hour": h, "samples": [float(total(s)) for s in samples], "method": "model" if state["use_model"] else "baseline"}


def chance_over(samples: list[float], target: float) -> float:
    s = np.asarray(samples)
    return float((s > target).mean()) if len(s) else 0.0
