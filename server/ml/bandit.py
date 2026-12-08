"""Daily: which themes of quote and story do you actually like?"""
from __future__ import annotations

from datetime import date, datetime

import numpy as np

from .. import db, wisdom
from . import Learning

SPEC = {"name": "bandit", "tab": "daily", "title": "Daily taste", "algorithm": "Thompson-sampling bandit (Beta-Bernoulli)", "needed": 15, "unit": "reactions",
        "question": "Which kinds of quotes and stories do I tend to keep?"}
HALF_LIFE = 30.0
PRIOR = 3.0
PRIORS = (3.0, 10.0, 30.0, 100.0)


def _events(before: datetime | None = None) -> list[dict]:
    """One reaction per item (the latest one): reward 1 saved, 0 skipped, 0.25 shown and ignored."""
    last: dict[tuple[str, int], dict] = {}
    for r in db.rows("SELECT ts, kind, item_id, theme, reward FROM wisdom_feedback ORDER BY ts, id"):
        try:
            t = datetime.fromisoformat(r["ts"])
        except ValueError:
            continue
        if before and t >= before:
            continue
        if r["theme"] not in wisdom.THEMES:
            continue
        last[(r["kind"], int(r["item_id"]))] = {"t": t, "theme": r["theme"], "r": float(r["reward"])}
    return sorted(last.values(), key=lambda e: e["t"])


def _posterior(events: list[dict], now: datetime, prior: float = PRIOR) -> dict[str, dict]:
    ths = list(wisdom.THEMES)
    w = [0.5 ** (max((now - e["t"]).total_seconds(), 0) / 86400 / HALF_LIFE) for e in events]
    tot_w = sum(w)
    g = sum(wi * e["r"] for wi, e in zip(w, events)) / tot_w if tot_w else 0.4
    g = float(min(max(g, 0.05), 0.95))
    out = {}
    for th in ths:
        a, b = prior * g, prior * (1 - g)
        n = 0
        for wi, e in zip(w, events):
            if e["theme"] == th:
                a += wi * e["r"]; b += wi * (1 - e["r"]); n += 1
        out[th] = {"a": a, "b": b, "n": n}
    return out


def _walk(ev: list[dict], prior: float, start: int) -> tuple[list[float], list[float]]:
    """Before each reaction from `start` on, predict its reward from the earlier ones only."""
    se_m, se_b = [], []
    for i in range(start, len(ev)):
        past = ev[:i]
        p = _posterior(past, ev[i]["t"], prior)[ev[i]["theme"]]
        se_m.append((p["a"] / (p["a"] + p["b"]) - ev[i]["r"]) ** 2)
        se_b.append((float(np.mean([e["r"] for e in past])) - ev[i]["r"]) ** 2)
    return se_m, se_b


def choose_prior(ev: list[dict]) -> float:
    """How strongly to pull each theme towards the overall rate."""
    n = len(ev)
    start = max(10, n // 3)
    if n - start < 8:
        return PRIOR
    mid = start + (n - start) // 2
    best, best_e = PRIOR, None
    for pr in PRIORS:
        e = float(np.mean(_walk(ev[:mid], pr, start)[0])) if mid > start else 1e9
        if best_e is None or e < best_e:
            best, best_e = pr, e
    return best


def theme_for(day: date) -> tuple[str, str] | None:
    """The theme to suggest on `day`, by Thompson sampling on what was known before that day began."""
    try:
        ev = _events(datetime.combine(day, datetime.min.time()))
        if len(ev) < SPEC["needed"]:
            return None
        post = _posterior(ev, datetime.combine(day, datetime.min.time()), choose_prior(ev))
        rng = np.random.default_rng(day.toordinal())
        draw = {th: float(rng.beta(p["a"], p["b"])) for th, p in post.items()}
        th = max(draw, key=draw.get)
        return th, f"Picked from what you tend to save: {wisdom.THEMES[th].lower()} has been a good fit lately."
    except Exception:
        return None


def fit():
    ev = _events()
    n = len(ev)
    if n < SPEC["needed"]:
        raise Learning(n, SPEC["needed"], "reactions")
    start = max(10, n // 3)
    prior = choose_prior(ev)
    mid = start + (n - start) // 2 if n - start >= 8 else start
    se_m, se_b = _walk(ev, prior, mid)
    mse, mse_b = float(np.mean(se_m)), float(np.mean(se_b))
    imp = 1 - mse / mse_b if mse_b > 1e-9 else 0.0
    metrics = {"mae": mse, "baseline_mae": mse_b, "baseline": "the overall save rate for any theme", "improvement": float(imp), "test_days": len(se_m), "prior_strength": prior,
               "note": "Error is the squared difference between the predicted and actual reaction, checked on later reactions only."}
    return {"events": ev, "prior": prior}, metrics, n


def predict(st, **_kw):
    ev = st["events"]
    now = datetime.now()
    post = _posterior(ev, now, st.get("prior", PRIOR))
    rng = np.random.default_rng(5)
    draws = {th: rng.beta(p["a"], p["b"], 2000) for th, p in post.items()}
    mat = np.array([draws[t] for t in post])
    best = np.bincount(mat.argmax(axis=0), minlength=len(post)) / mat.shape[1]
    rows = []
    for i, (th, p) in enumerate(post.items()):
        d = draws[th]
        rows.append({"theme": th, "name": wisdom.THEMES[th], "mean": round(float(p["a"] / (p["a"] + p["b"])), 3), "low": round(float(np.percentile(d, 5)), 3),
                     "high": round(float(np.percentile(d, 95)), 3), "reactions": p["n"], "p_best": round(float(best[i]), 3)})
    rows.sort(key=lambda r: -r["mean"])
    saves = sum(1 for e in ev if e["r"] >= 1)
    return {"themes": rows, "favourite": rows[0] if rows else None, "reactions": len(ev), "saved": saves,
            "note": "Themes with few reactions stay close to your average until you react to more of them."}
