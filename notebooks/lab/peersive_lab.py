"""Helpers for the Peersive model notebooks."""
from __future__ import annotations

import importlib
import inspect
import json
import os
import statistics as st
import sys
from pathlib import Path

HOME = Path(os.environ.get("PEERSIVE_LAB_HOME", "/content/peersive"))
DATA = Path(os.environ.get("PEERSIVE_LAB_DATA", "/content/peersive-data"))
_ready = False
TABLES = ["usage", "events", "focus_sessions", "water", "journal_entries", "wisdom_feedback", "limits", "goals", "idle_periods", "wellbeing_log", "blocklist", "custom_categories", "goal_wins"]


def start(home: str | Path | None = None) -> None:
    """Point Python at the app code and open an empty database."""
    global _ready, HOME
    if home:
        HOME = Path(home)
    DATA.mkdir(parents=True, exist_ok=True)
    os.environ["PEERSIVE_DATA"] = str(DATA)
    os.environ["PEERSIVE_SIMULATE"] = "1"
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    _ready = True
    reset()


def _s():
    from server import categories, config, db, demo, ml  # noqa: F401
    from server.ml import data  # noqa: F401
    return db, demo, ml, data, categories, config


def reset() -> None:
    """Throw the database away and start with an empty one."""
    db, _demo, ml, data, categories, config = _s()
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(config.DB_PATH) + suffix)
        if p.exists():
            p.unlink()
    db.set_key("00" * 32)
    db.init_db()
    categories.reload_custom()
    data.clear()
    ml._cache.clear()


def load_sample(days: int = 60, seed: int = 7, example_limits: bool = True) -> dict:
    """Fill the database with the app's sample data (the same generator behind the Demo option in Settings)."""
    reset()
    db, demo, *_ = _s()
    info = demo.seed_demo(days=days, seed=seed)
    if example_limits:
        add_example_limits()
    _refresh()
    return info


def add_example_limits() -> None:
    """The sample data has no limits or goals (so it never blocks anything); the limit model needs some to forecast, so add typical ones."""
    db, *_ = _s()
    now = db.now_iso()
    with db.conn() as c:
        c.execute("INSERT OR IGNORE INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('website','youtube.com','day',60,'soft',1,?)", (now,))
        c.execute("INSERT OR IGNORE INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('app','chrome','day',240,'soft',1,?)", (now,))
        if not c.execute("SELECT 1 FROM goals").fetchone():
            for t, m, d, tm in (("Stay under 8 hours", "screen_time", "max", 480), ("Distracting under 90 minutes", "distracting", "max", 90), ("Focus for an hour", "focus", "min", 60)):
                c.execute("INSERT INTO goals(period,title,metric,direction,target_minutes,created_at) VALUES('day',?,?,?,?,?)", (t, m, d, tm, now))


def load_backup(path_or_dict) -> dict:
    """Load a backup file made by Peersive (Settings -> Your data -> Download a backup)."""
    import re
    d = json.loads(Path(path_or_dict).read_text(encoding="utf-8")) if not isinstance(path_or_dict, dict) else path_or_dict
    if d.get("app") != "peersive" or "tables" not in d:
        raise ValueError("This does not look like a Peersive backup file.")
    reset()
    db, *_ = _s()
    n = {}
    with db.conn() as c:
        for t, rows in d["tables"].items():
            if not re.fullmatch(r"[a-z_]+", t):
                continue
            try:
                for r in rows:
                    cols = [k for k in r if re.fullmatch(r"[a-z_]+", k)]
                    c.execute(f"INSERT OR REPLACE INTO {t}({','.join(cols)}) VALUES({','.join('?' * len(cols))})", [r[k] for k in cols])
                n[t] = len(rows)
            except Exception:
                n[t] = "skipped"
    try:
        db.set_settings({k: v for k, v in (d.get("settings") or {}).items() if k not in ("bridge_token", "focus_state")})
    except Exception:
        pass
    _refresh()
    return n


CSV_COLUMNS = ["record_type", "ts", "end_ts", "day", "app_exe", "app_display", "website", "is_website", "category", "window_title", "duration_sec",
               "planned_min", "actual_sec", "completed", "blocks", "ml", "title", "body", "mood", "tags", "kind", "item_id", "theme", "reward",
               "name", "period", "limit_minutes", "direction", "metric", "target_minutes"]

CSV_MAP = {
    "usage": ("usage", {"ts": "ts", "end_ts": "end_ts", "app_exe": "app_exe", "app_display": "app_display", "website": "website", "is_website": "is_website", "category": "category", "window_title": "activity", "duration_sec": "duration_sec"}),
    "focus_session": ("focus_sessions", {"ts": "start_ts", "end_ts": "end_ts", "planned_min": "planned_min", "actual_sec": "actual_sec", "completed": "completed", "blocks": "blocks", "title": "label"}),
    "water": ("water", {"ts": "ts", "ml": "ml"}),
    "note": ("journal_entries", {"day": "day", "title": "title", "body": "body", "mood": "mood", "tags": "tags", "ts": "created_at"}),
    "reaction": ("wisdom_feedback", {"ts": "ts", "kind": "kind", "item_id": "item_id", "theme": "theme", "reward": "reward"}),
    "limit": ("limits", {"kind": "kind", "name": "name", "period": "period", "limit_minutes": "limit_minutes"}),
    "goal": ("goals", {"title": "title", "period": "period", "metric": "metric", "direction": "direction", "target_minutes": "target_minutes"}),
    "event": ("events", {"ts": "ts", "kind": "kind", "body": "payload"}),
}


def export_csv(path) -> int:
    """Write everything the models learn from into ONE csv file: a `record_type` column says what each row is..."""
    import csv
    db, *_ = _s()
    n = 0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        for rtype, (table, cols) in CSV_MAP.items():
            order = "ts" if "ts" in cols.values() or table in ("events", "usage", "water", "wisdom_feedback") else "id"
            order = {"focus_sessions": "start_ts", "journal_entries": "day, id", "limits": "id", "goals": "id"}.get(table, order)
            for r in db.rows(f"SELECT * FROM {table} ORDER BY {order}"):
                row = {"record_type": rtype}
                for csv_col, tcol in cols.items():
                    v = r.get(tcol)
                    row[csv_col] = "" if v is None else v
                w.writerow(row)
                n += 1
        names = HOME / "data" / "categories.csv"
        if names.exists():
            import csv as _csv
            with open(names, encoding="utf-8") as g:
                for r in _csv.DictReader(g):
                    w.writerow({"record_type": "name_label", "name": r["Name"], "category": r["Category"]})
                    n += 1
    return n


def load_csv(path) -> dict:
    """Load a csv in the format of `export_csv` (the sample file, or one you made) into the throw-away database."""
    import pandas as pd
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    if "record_type" not in df.columns:
        raise ValueError("Not a Peersive csv: there is no record_type column. Use peersive_sample_data.csv as the pattern.")
    reset()
    db, *_ = _s()
    nullable = {"end_ts", "app_exe", "app_display", "mood"}
    counts = {}
    with db.conn() as c:
        for rtype, (table, cols) in CSV_MAP.items():
            part = df[df["record_type"] == rtype]
            counts[rtype] = len(part)
            for _, r in part.iterrows():
                have = {tcol: (r[col] if r[col] != "" else (None if tcol in nullable else "")) for col, tcol in cols.items() if col in r}
                have = {k: v for k, v in have.items() if not (v == "" and k in ("ml", "duration_sec", "item_id", "reward", "planned_min", "limit_minutes", "target_minutes", "is_website", "completed", "actual_sec", "blocks"))}
                if table in ("limits", "goals"):
                    have["created_at"] = db.now_iso()
                if table == "journal_entries":
                    have["updated_at"] = have.get("created_at") or ""
                c.execute(f"INSERT INTO {table}({','.join(have)}) VALUES({','.join('?' * len(have))})", list(have.values()))
    _refresh()
    return counts


def ensure_csv(path: str, days: int = 120, seed: int = 7) -> str:
    """Use the csv if it is there; otherwise (e.g."""
    import os
    if not os.path.exists(path):
        load_sample(days=days, seed=seed)
        n = export_csv(path)
        print(f"{path} was not found, so the standard sample file was created ({n} rows).")
    return path


def _refresh() -> None:
    db, _demo, ml, data, categories, _c = _s()
    categories.reload_custom()
    data.clear()
    ml._cache.clear()


def overview():
    """How much data is in the database: one row per table."""
    import pandas as pd
    db, *_ = _s()
    rows = []
    for t in TABLES:
        try:
            r = db.one(f"SELECT COUNT(*) n FROM {t}")
            rows.append({"table": t, "rows": r["n"]})
        except Exception:
            pass
    u = db.one("SELECT MIN(substr(ts,1,10)) a, MAX(substr(ts,1,10)) b, COUNT(DISTINCT substr(ts,1,10)) d FROM usage")
    df = pd.DataFrame(rows).set_index("table")
    return df, (u or {})


def module(name: str):
    return importlib.import_module(f"server.ml.{name}")


def show_source(name: str) -> None:
    print(inspect.getsource(module(name)))


def train(name: str):
    """Train and backtest one model with the app's own code. Returns the status block (metrics, verdict, note)."""
    _db, _demo, ml, *_ = _s()
    return ml.train(name, force=True)


def run(name: str):
    _db, _demo, ml, *_ = _s()
    return ml.run(name)


def state(name: str):
    return train(name)["_state"]


def metrics_table(block: dict):
    import pandas as pd
    rows = []
    for k, v in block.get("metrics", {}).items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            rows.append({"metric": k, "value": round(float(v), 4)})
        elif isinstance(v, str) and k in ("baseline", "method"):
            rows.append({"metric": k, "value": v})
    return pd.DataFrame(rows).set_index("metric")


def verdict_line(block: dict) -> str:
    m = block.get("metrics", {})
    imp = m.get("improvement")
    if block.get("status") == "learning":
        return f"Not enough data yet: {block['n']} of {block['needed']} {block['unit']}."
    if imp is None:
        return f"Status: {block['status']}. {block.get('note', '')}"
    word = {"better": "BETTER than", "similar": "about the SAME as", "worse": "WORSE than"}[block["verdict"]]
    return f"Verdict: {word} its baseline ({m.get('baseline', 'a simple baseline')}); improvement {imp * 100:+.1f}%.  [better ≥ +8%, worse ≤ -5%]"


def bar_compare(ax, labels, model_vals, base_vals, ylabel, title, lower_is_better=True):
    import numpy as np
    x = np.arange(len(labels)); w = 0.38
    ax.bar(x - w / 2, base_vals, w, label="baseline", color="#b9b4d9")
    ax.bar(x + w / 2, model_vals, w, label="model", color="#6c5ce7")
    ax.set_xticks(x); ax.set_xticklabels(labels); ax.set_ylabel(ylabel); ax.set_title(title + ("  (lower is better)" if lower_is_better else "  (higher is better)"))
    ax.legend(); ax.spines[["top", "right"]].set_visible(False)


def stability(name: str, seeds=range(1, 7), days: int = 60):
    """Train the same model on several different sample histories (different random seeds) to see how stable the result is."""
    import pandas as pd
    rows = []
    for s in seeds:
        load_sample(days=days, seed=int(s))
        b = train(name)
        m = b.get("metrics", {})
        rows.append({"seed": s, "status": b["status"], "verdict": b["verdict"], "improvement_%": None if m.get("improvement") is None else round(m["improvement"] * 100, 1)})
    df = pd.DataFrame(rows).set_index("seed")
    vals = [r["improvement_%"] for r in rows if r["improvement_%"] is not None]
    summary = f"{len(vals)} histories: mean {st.mean(vals):+.1f}%, sd {st.pstdev(vals):.1f}, better in {sum(r['verdict'] == 'better' for r in rows)}, similar in {sum(r['verdict'] == 'similar' for r in rows)}, worse in {sum(r['verdict'] == 'worse' for r in rows)}" if vals else "no result"
    return df, summary


def learning_curve(name: str, days_list=(30, 60, 120), seeds=(1, 2, 3)):
    """Does the model get better with more history?"""
    import pandas as pd
    out = []
    for d in days_list:
        vals = []
        for s in seeds:
            load_sample(days=d, seed=int(s))
            m = train(name).get("metrics", {})
            if isinstance(m.get("improvement"), (int, float)):
                vals.append(m["improvement"] * 100)
        out.append({"days of history": d, "histories": len(vals), "mean improvement %": round(st.mean(vals), 1) if vals else None, "sd": round(st.pstdev(vals), 1) if len(vals) > 1 else None})
    return pd.DataFrame(out).set_index("days of history")


def plot_stability(df, title):
    import matplotlib.pyplot as plt
    v = df["improvement_%"].dropna()
    fig, ax = plt.subplots(figsize=(7, 3))
    colors = ["#2ecc71" if x >= 8 else "#e74c3c" if x <= -5 else "#f1c40f" for x in v]
    ax.bar([str(i) for i in v.index], v.values, color=colors)
    ax.axhline(0, color="#444", lw=1); ax.axhline(8, color="#2ecc71", ls="--", lw=1); ax.axhline(-5, color="#e74c3c", ls="--", lw=1)
    ax.set_xlabel("sample history (random seed)"); ax.set_ylabel("improvement over baseline, %"); ax.set_title(title)
    ax.spines[["top", "right"]].set_visible(False)
    plt.show()


def dayend_rolling(arr: dict, scale: float = 1.0, hours=(9, 12, 15, 18), folds: int = 4):
    """An independent check of the 'rest of the day' forecasters: rolling-origin evaluation."""
    import numpy as np
    import pandas as pd
    from datetime import date
    from server.ml import dayend
    days = sorted(d for d, a in arr.items() if float(a.sum()) > 0 and d < date.today())
    n = len(days)
    if n < 14:
        raise ValueError(f"Only {n} days of data; need at least 14 for a rolling check.")
    edges = np.linspace(max(10, int(0.5 * n)), n, folds + 1).astype(int)
    out = []
    for f, (lo, hi) in enumerate(zip(edges[:-1], edges[1:])):
        if hi <= lo:
            continue
        Xtr, ytr, _ = dayend._rows(days, arr, range(5, lo), dayend.HOURS)
        Xte, yte, bte = dayend._rows(days, arr, range(lo, hi), hours)
        df = pd.DataFrame({"fold": f, "hour": Xte[:, 0].astype(int), "actual": yte * scale,
                           "typical rest of day": [b["typical"] * scale for b in bte], "pace so far": [b["pace"] * scale for b in bte]})
        for name, mk in dayend.CANDIDATES.items():
            df[name] = np.maximum(0, mk().fit(Xtr, ytr).predict(Xte)) * scale
        out.append(df)
    return pd.concat(out, ignore_index=True)
