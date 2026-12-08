"""Peersive's on-device machine learning."""
from __future__ import annotations

import importlib
import threading
import time
from datetime import datetime

try:
    import numpy  # noqa: F401
    import sklearn  # noqa: F401
    AVAILABLE, WHY = True, ""
except Exception as e:  # pragma: no cover - depends on the install
    AVAILABLE, WHY = False, f"Install scikit-learn and numpy to turn this on: pip install scikit-learn numpy ({e.__class__.__name__})"

MODULES = ["sentiment", "forecast", "anomaly", "categorizer", "risk", "daytypes", "focusfit", "gateways", "limitfit", "hydrofit", "notes", "growth", "bandit"]
SOURCES = {
    "sentiment": ("hybrid", "25,662 public labelled sentences and posts (pretrained), then your own mood ratings"),
    "categorizer": ("hybrid", "11,734 labelled app and site names that ship with Peersive, plus your own corrections"),
    "notes": ("personal", "your notebook pages"),
    "forecast": ("personal", "your daily screen-time history"), "anomaly": ("personal", "your daily screen-time history"), "risk": ("personal", "your hour-by-hour history"),
    "daytypes": ("personal", "your daily screen-time history"), "focusfit": ("personal", "your focus sessions"), "gateways": ("personal", "the order in which you open apps"),
    "limitfit": ("personal", "your per-app daily totals"), "hydrofit": ("personal", "your water log"), "growth": ("personal", "your habits and forest progress"),
    "bandit": ("personal", "what you save or skip in Daily"),
}
_lock = threading.RLock()
_cache: dict[str, dict] = {}


def reset() -> None:
    """Forget every cached training result (the data underneath changed a lot, for example after sample data was cleared)."""
    with _lock:
        _cache.clear()


class Learning(Exception):
    """Not enough data yet. Carries how much there is and how much is needed."""
    def __init__(self, n: int, needed: int, unit: str = "days") -> None:
        super().__init__(f"{n}/{needed} {unit}")
        self.n, self.needed, self.unit = n, needed, unit


def _mod(name: str):
    return importlib.import_module(f"{__name__}.{name}")


def specs() -> list[dict]:
    out = []
    for m in MODULES:
        s = _mod(m).SPEC
        out.append({"name": s["name"], "tab": s["tab"], "title": s["title"], "algorithm": s["algorithm"], "needed": s["needed"], "unit": s["unit"], "question": s["question"],
                    "source": SOURCES[s["name"]][0], "trained_on": SOURCES[s["name"]][1]})
    return out


def _enabled() -> bool:
    from .. import db
    v = db.get_setting("ml_enabled")
    return True if v is None else bool(v)


def _verdict(metrics: dict) -> str:
    """better | similar | worse | n/a, judged from the backtest's improvement over the simple baseline."""
    imp = metrics.get("improvement")
    if imp is None:
        return "n/a"
    return "better" if imp >= 0.08 else "worse" if imp <= -0.05 else "similar"


def train(name: str, force: bool = False) -> dict:
    """Train (or reuse the cached training of) one model and return its status block."""
    from . import data
    mod = _mod(name)
    spec = mod.SPEC
    base = {"name": spec["name"], "tab": spec["tab"], "title": spec["title"], "algorithm": spec["algorithm"], "question": spec["question"], "needed": spec["needed"], "unit": spec["unit"],
            "source": SOURCES[name][0], "trained_on": SOURCES[name][1]}
    if not AVAILABLE:
        return {**base, "status": "unavailable", "n": 0, "note": WHY, "metrics": {}, "verdict": "n/a", "_state": None}
    sig = data.signature()
    with _lock:
        c = _cache.get(name)
        if c and not force and c["sig"] == sig and time.time() - c["at"] < 1800:
            return c["block"]
        t0 = time.time()
        try:
            state, metrics, n = mod.fit()
            block = {**base, "status": "ready", "n": n, "metrics": metrics, "verdict": _verdict(metrics), "trained_at": datetime.now().isoformat(timespec="seconds"),
                     "train_ms": int((time.time() - t0) * 1000), "note": metrics.pop("note", ""), "_state": state}
            if block["verdict"] == "worse":
                block["status"] = "weak"
        except Learning as L:
            block = {**base, "status": "learning", "n": L.n, "needed": L.needed, "unit": L.unit, "metrics": {}, "verdict": "n/a", "_state": None,
                     "note": f"Still learning: {L.n} of {L.needed} {L.unit} so far."}
        except Exception as e:
            block = {**base, "status": "error", "n": 0, "metrics": {}, "verdict": "n/a", "_state": None, "note": f"{e.__class__.__name__}: {e}"}
        _cache[name] = {"sig": sig, "block": block, "at": time.time()}
        return block


def run(name: str, **kw) -> dict:
    """Status block plus a fresh prediction for right now."""
    if not _enabled():
        s = next(x for x in specs() if x["name"] == name)
        return {**s, "status": "off", "n": 0, "metrics": {}, "verdict": "n/a", "note": "Predictions are switched off in Settings.", "data": None}
    block = train(name)
    out = {k: v for k, v in block.items() if k != "_state"}
    out["data"] = None
    if block["status"] in ("ready", "weak"):
        try:
            out["data"] = _mod(name).predict(block["_state"], **kw)
        except Exception as e:
            out["status"], out["note"] = "error", f"{e.__class__.__name__}: {e}"
    return out


def status() -> list[dict]:
    return [{k: v for k, v in train(m).items() if k != "_state"} for m in MODULES]


def retrain_all() -> list[dict]:
    from . import data
    data.clear()
    with _lock:
        _cache.clear()
    return [{k: v for k, v in train(m, force=True).items() if k != "_state"} for m in MODULES]
