"""Turns the database into arrays the models can learn from. Everything is local and read-only."""
from __future__ import annotations

import json
import time
from datetime import date, datetime

import numpy as np

from .. import db

CLS = {"productive": 0, "neutral": 1, "distracting": 2}
_memo: dict = {}
TTL = 20.0


def _get(key: str, build):
    hit = _memo.get(key)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    val = build()
    _memo[key] = (time.time(), val)
    return val


def clear() -> None:
    _memo.clear()


def signature() -> tuple:
    """Changes when something the models *learn from* changes slowly (a new day, a new note, a changed blocklist...)."""
    q = lambda sql: (db.one(sql) or {}).get("v")
    return (date.today().toordinal(), q("SELECT COUNT(*) v FROM focus_sessions"), q("SELECT MAX(updated_at) v FROM journal_entries"), q("SELECT COUNT(*) v FROM wisdom_saved"),
            q("SELECT COUNT(*) v FROM blocklist"), q("SELECT COUNT(*) v FROM custom_categories"), q("SELECT COUNT(*) v FROM goal_wins"), q("SELECT COUNT(*) v FROM wisdom_feedback"),
            q("SELECT COUNT(*) v FROM limits"), q("SELECT COUNT(*) v FROM goals"), q("SELECT MIN(ts) v FROM usage"), q("SELECT COUNT(*) v FROM water") // 20)


def _cls(cat: str) -> int:
    return CLS[db.category_class(cat or "")]


def hourly() -> dict[date, np.ndarray]:
    """{day: array (24, 3)} seconds of screen time by hour and class (productive, neutral, distracting)."""
    return _get("hourly", _build_hourly)


def _build_hourly() -> dict[date, np.ndarray]:
    out: dict[date, np.ndarray] = {}
    cache: dict[str, int] = {}
    for r in db.rows("SELECT substr(ts,1,10) d, CAST(substr(ts,12,2) AS INTEGER) h, category c, SUM(duration_sec) s FROM usage GROUP BY d, h, c"):
        c = r["c"] or ""
        if c not in cache:
            cache[c] = _cls(c)
        d = date.fromisoformat(r["d"])
        out.setdefault(d, np.zeros((24, 3)))[int(r["h"]), cache[c]] += float(r["s"] or 0)
    return out


def water_hourly() -> dict[date, np.ndarray]:
    return _get("water", _build_water)


def _build_water() -> dict[date, np.ndarray]:
    from .. import hydration
    out: dict[date, np.ndarray] = {}
    for r in db.rows(f"SELECT substr(ts,1,10) d, CAST(substr(ts,12,2) AS INTEGER) h, SUM({hydration._CREDIT}) t FROM water GROUP BY d, h"):
        out.setdefault(date.fromisoformat(r["d"]), np.zeros(24))[int(r["h"])] += float(r["t"] or 0)
    return out


def focus_rows() -> list[dict]:
    return _get("focus", _build_focus)


def _build_focus() -> list[dict]:
    rows = []
    for r in db.rows("SELECT start_ts, planned_min, actual_sec, completed, blocks FROM focus_sessions WHERE end_ts IS NOT NULL ORDER BY start_ts"):
        try:
            t = datetime.fromisoformat(r["start_ts"])
        except ValueError:
            continue
        rows.append({"t": t, "day": t.date(), "hour": t.hour + t.minute / 60, "planned": int(r["planned_min"]), "actual": int(r["actual_sec"]), "done": int(r["completed"]), "blocks": int(r["blocks"] or 0)})
    return rows


def focus_hourly() -> dict[date, np.ndarray]:
    out: dict[date, np.ndarray] = {}
    for r in focus_rows():
        out.setdefault(r["day"], np.zeros(24))[int(r["hour"])] += r["actual"]
    return out


def sequence() -> list[dict]:
    """Chronological list of what you were on: {t, item, kind, cls}, consecutive repeats merged, blips under 5 s dropped."""
    return _get("seq", _build_seq)


def _build_seq() -> list[dict]:
    seq, last = [], None
    cache: dict[str, int] = {}
    for r in db.rows("SELECT ts, app_display a, website w, is_website iw, category c, duration_sec s FROM usage WHERE duration_sec>=5 ORDER BY ts"):
        item = (r["w"] if r["iw"] and r["w"] else r["a"]) or ""
        item = item.strip().lower()
        if not item:
            continue
        c = r["c"] or ""
        if c not in cache:
            cache[c] = _cls(c)
        if last and last["item"] == item and last["day"] == r["ts"][:10]:
            last["sec"] += r["s"]
            continue
        last = {"t": r["ts"], "day": r["ts"][:10], "item": item, "kind": "website" if r["iw"] else "app", "cls": cache[c], "cat": c, "sec": r["s"]}
        seq.append(last)
    return seq


def journal() -> list[dict]:
    out = []
    for r in db.rows("SELECT id, day, title, body, mood, tags, updated_at FROM journal_entries ORDER BY day, id"):
        try:
            tags = json.loads(r["tags"] or "[]")
        except ValueError:
            tags = []
        out.append({**r, "tags": [str(t).lower() for t in tags]})
    return out


def sorted_days(h: dict) -> list[date]:
    return sorted(d for d, a in h.items() if float(a.sum()) > 0)


def day_totals(h: dict, days: list[date]) -> np.ndarray:
    return np.array([float(h[d].sum()) for d in days])
