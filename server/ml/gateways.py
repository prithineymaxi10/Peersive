"""Blocklist: which apps lead you to distracting ones?"""
from __future__ import annotations

from collections import Counter, defaultdict

from .. import categories as cats
from .. import db
from . import Learning, data

SPEC = {"name": "gateways", "tab": "blocklist", "title": "Gateways and suggestions", "algorithm": "Markov chain with time-of-day back-off (next-app prediction)", "needed": 150, "unit": "app switches",
        "question": "What do I tend to open after this, and what should I block?"}


def _trans(seq):
    T = defaultdict(Counter)
    for a, b in zip(seq, seq[1:]):
        if a["day"] == b["day"]:
            T[a["item"]][b["item"]] += 1
    return T


def _bucket(t: str) -> int:
    """Time of day in four parts: night, morning, afternoon, evening."""
    try:
        h = int(t[11:13])
    except ValueError:
        return 0
    return 0 if h < 6 else 1 if h < 12 else 2 if h < 18 else 3


def _tables(seq):
    T = _trans(seq)
    H = defaultdict(Counter)
    for s in seq:
        H[_bucket(s["t"])][s["item"]] += 1
    glob = Counter(s["item"] for s in seq)
    return T, H, glob


def _top(T, H, glob, a: str, b: int, k: float, n: int = 3) -> list[str]:
    """Rank what comes next."""
    na = sum(T[a].values()) if a in T else 0
    hist = H[b] if sum(H[b].values()) >= 20 else glob
    tot = max(1, sum(hist.values()))
    cands = set(T[a]) | {i for i, _ in hist.most_common(8)} if a in T else {i for i, _ in hist.most_common(8)}
    sc = {i: (T[a][i] / (na + k) if na else 0.0) + (k / (na + k)) * (hist[i] / tot) for i in cands}
    return [i for i, _ in sorted(sc.items(), key=lambda kv: -kv[1])[:n]]


def _eval(seq, T, H, glob, k: float, start: int = 0):
    hit1 = hit3 = n = 0
    for a, b in zip(seq[start:], seq[start + 1:]):
        if a["day"] != b["day"]:
            continue
        pred = _top(T, H, glob, a["item"], _bucket(b["t"]), k)
        n += 1; hit1 += b["item"] == pred[0]; hit3 += b["item"] in pred
    return hit1, hit3, n


def _choose_k(seq) -> float:
    """Pick the smoothing strength on the training part only: learn from the first 70% of it, score on the rest."""
    cut = int(0.7 * len(seq))
    T, H, glob = _tables(seq[:cut])
    best = {}
    for k in (1.0, 4.0, 12.0, 40.0):
        _, h3, n = _eval(seq[:cut + (len(seq) - cut)], T, H, glob, k, start=cut)
        best[k] = h3 / max(n, 1)
    return max(best, key=lambda k: (best[k], -k))


def fit():
    seq = data.sequence()
    if len(seq) < 150:
        raise Learning(len(seq), 150, "app switches")
    cut = int(0.7 * len(seq))
    k = _choose_k(seq[:cut])
    T, H, glob = _tables(seq[:cut]); top_glob = [i for i, _ in glob.most_common(3)]
    hit1, hit3, n = _eval(seq, T, H, glob, k, start=cut)
    b1 = b3 = 0
    for a, b in zip(seq[cut:], seq[cut + 1:]):
        if a["day"] == b["day"]:
            b1 += b["item"] == top_glob[0]; b3 += b["item"] in top_glob
    if n < 30:
        raise Learning(len(seq), len(seq) + 100, "app switches")
    T = _trans(seq)
    metrics = {"top1": hit1 / n, "top3": hit3 / n, "baseline_top1": b1 / n, "baseline_top3": b3 / n, "baseline": "always guessing your most-used app",
               "improvement": float(1 - (1 - hit3 / n) / max(1e-6, 1 - b3 / n)), "test_switches": n, "smoothing": k}
    return {"T": T, "seq": seq}, metrics, len(seq)


def predict(state, limit: int = 8):
    T, seq = state["T"], state["seq"]
    cls = {s["item"]: s["cls"] for s in seq}; kind = {s["item"]: s["kind"] for s in seq}
    secs = Counter(); counts = Counter()
    for s in seq:
        secs[s["item"]] += s["sec"]; counts[s["item"]] += 1
    blocked = {cats.norm(r["value"]) for r in db.rows("SELECT value FROM blocklist WHERE enabled=1")}
    gates = []
    for a, nxt in T.items():
        tot = sum(nxt.values())
        if tot < 8 or cls.get(a) == 2:
            continue
        dist = {b: c for b, c in nxt.items() if cls.get(b) == 2}
        p = sum(dist.values()) / tot
        if p >= 0.25:
            to = sorted(dist.items(), key=lambda kv: -kv[1])[:3]
            gates.append({"item": a, "kind": kind.get(a, "app"), "p_distracting_next": round(p, 2), "times": tot, "leads_to": [{"item": b, "p": round(c / tot, 2), "kind": kind.get(b, "app")} for b, c in to]})
    gates.sort(key=lambda g: -g["p_distracting_next"] * g["times"] ** 0.5)
    arrivals = Counter()
    for a, nxt in T.items():
        for b, c in nxt.items():
            if cls.get(b) == 2:
                arrivals[b] += c
    sugg = []
    for item, s in secs.most_common():
        if cls.get(item) != 2 or cats.norm(item) in blocked or any(cats.norm(item).endswith("." + b) or b == cats.norm(item) for b in blocked):
            continue
        sugg.append({"item": item, "kind": kind[item], "hours": round(s / 3600, 1), "visits": counts[item], "reached_from": [a for a, _ in sorted(((a, T[a][item]) for a in T if T[a].get(item)), key=lambda t: -t[1])[:2]]})
        if len(sugg) >= limit:
            break
    return {"gateways": gates[:6], "suggestions": sugg, "blocked": len(blocked)}
