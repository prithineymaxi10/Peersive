"""Validate every on-device model on sample data: train, backtest against the baseline, and sanity-check what it predicts."""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics as st
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def one(seed: int, days: int, only: list[str] | None = None) -> list[dict]:
    """Runs inside a child process (the server reads its data folder once, at import)."""
    os.environ["PEERSIVE_DATA"] = tempfile.mkdtemp(prefix="peersive-validate-")
    os.environ["PEERSIVE_SIMULATE"] = "1"
    sys.path.insert(0, str(ROOT))
    from server import auth, categories, db, demo
    from server import ml
    auth.create_account("validator", "correct horse battery")
    db.init_db()
    categories.reload_custom()
    demo.seed_demo(days=days, seed=seed)
    now = db.now_iso()
    with db.conn() as c:
        c.execute("INSERT INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('website','youtube.com','day',60,'soft',1,?)", (now,))
        c.execute("INSERT INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('app','chrome','day',240,'soft',1,?)", (now,))
        for t, m, d, tm in (("Stay under 8 hours", "screen_time", "max", 480), ("Distracting under 90 minutes", "distracting", "max", 90), ("Focus for an hour", "focus", "min", 60)):
            c.execute("INSERT INTO goals(period,title,metric,direction,target_minutes,created_at) VALUES('day',?,?,?,?,?)", (t, m, d, tm, now))
    out = []
    for name in (only or ml.MODULES):
        b = ml.train(name, force=True)
        row = {k: b.get(k) for k in ("name", "tab", "title", "status", "n", "verdict", "note")}
        row["metrics"] = {k: v for k, v in b.get("metrics", {}).items() if isinstance(v, (int, float, str, bool)) or v is None}
        problems = []
        if b["status"] in ("ready", "weak"):
            try:
                pred = ml._mod(name).predict(b["_state"])
                problems = check_prediction(pred)
            except Exception as e:
                problems = [f"predict() raised {e.__class__.__name__}: {e}"]
        row["problems"] = problems
        out.append(row)
    return out


def check_prediction(obj, path="data") -> list[str]:
    """A prediction must be JSON-serialisable and contain no NaN/inf, no negative probabilities and no impossible percentages."""
    bad = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            bad += check_prediction(v, f"{path}.{k}")
            if isinstance(v, (int, float)) and not isinstance(v, bool) and any(w in k for w in ("prob", "chance", "rate", "share", "pct")) and not (-1e-9 <= v <= 100 + 1e-9):
                bad.append(f"{path}.{k} = {v} is outside 0-100")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj[:200]):
            bad += check_prediction(v, f"{path}[{i}]")
    elif isinstance(obj, float) and not math.isfinite(obj):
        bad.append(f"{path} is {obj}")
    return bad


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--json")
    ap.add_argument("--only", nargs="+", help="check only these models, e.g. --only focusfit risk")
    ap.add_argument("--child", action="store_true")
    a = ap.parse_args()
    if a.child:
        print("@@" + json.dumps(one(a.seeds[0], a.days, a.only), default=str))
        return
    runs = []
    for s in a.seeds:
        r = subprocess.run([sys.executable, __file__, "--child", "--seeds", str(s), "--days", str(a.days)] + (["--only", *a.only] if a.only else []), capture_output=True, text=True, timeout=900)
        line = next((ln for ln in r.stdout.splitlines() if ln.startswith("@@")), None)
        if not line:
            print(f"seed {s} failed:\n{r.stdout[-800:]}\n{r.stderr[-1500:]}")
            continue
        runs.append(json.loads(line[2:]))
    if a.json:
        Path(a.json).write_text(json.dumps(runs, indent=1))
    names = [x["name"] for x in runs[0]]
    print(f"\n{len(runs)} sample histories of {a.days} days\n")
    print(f"{'model':<14}{'tab':<11}{'ready':>6}{'better':>8}{'similar':>9}{'worse':>7}{'  improvement vs baseline (mean ± sd)':<42}problems")
    for i, n in enumerate(names):
        rows = [r[i] for r in runs]
        imps = [r["metrics"].get("improvement") for r in rows if isinstance(r["metrics"].get("improvement"), (int, float))]
        v = [r["verdict"] for r in rows]
        probs = sorted({p for r in rows for p in r["problems"]})
        imp = f"{st.mean(imps) * 100:+6.1f}% ± {st.pstdev(imps) * 100:4.1f}" if imps else "n/a"
        ready = sum(r["status"] in ("ready", "weak") for r in rows)
        print(f"{n:<14}{rows[0]['tab']:<11}{ready:>4}/{len(rows)}{v.count('better'):>8}{v.count('similar'):>9}{v.count('worse'):>7}  {imp:<40}{'; '.join(probs)[:70]}")


if __name__ == "__main__":
    main()
