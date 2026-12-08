"""Build the twelve Google-Colab notebooks in notebooks/ (one per algorithm) and optionally run them so the results are saved inside."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "notebooks"
CSV = OUT / "data" / "peersive_sample_data.csv"
TEXT = json.loads((Path(__file__).parent / "notebook_text.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(Path(__file__).parent))
if __name__ == "__main__":
    sys.modules["build_notebooks"] = sys.modules["__main__"]


def M(src: str):
    return nbf.v4.new_markdown_cell(textwrap.dedent(src).strip("\n"))


def C(src: str):
    return nbf.v4.new_code_cell(textwrap.dedent(src).strip("\n"))


def S(title: str, body: str = ""):
    """A step heading; numbered automatically."""
    return M(f"## Step {{n}} · {title}" + (f"\n{body}" if body else ""))


IMPORTS = '''import os, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
pd.set_option("display.width", 140); pd.set_option("display.max_columns", 30)
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False})

# How the app turns a score into words: better = at least 8% improvement over the baseline, worse = 5% or more behind it
def verdict(improvement, better=0.08, worse=-0.05):
    return "BETTER than the baseline" if improvement >= better else "WORSE than the baseline" if improvement <= worse else "about the SAME as the baseline"

CSV = "peersive_sample_data.csv"
if not os.path.exists(CSV):          # Colab: choose the file when asked (or drag it into the Files panel on the left first)
    from google.colab import files
    CSV = next(iter(files.upload()))
raw = pd.read_csv(CSV, keep_default_na=False)
print(f"{CSV}: {len(raw):,} rows")
raw["record_type"].value_counts().to_frame("rows").T'''

SHOW_RECORDS = '''# the rows this algorithm learns from ({types})
view = raw[raw["record_type"].isin({types})]
view = view.loc[:, (view != "").any()]            # hide columns that are empty for these rows
view.head(8)'''

USAGE_PREP = '''# Productivity class of each category (the app's defaults; everything else is "neutral")
PRODUCTIVE = {"Productivity", "Technology & Development", "Education", "Business", "Books & Reference", "Design & Creativity"}
DISTRACTING = {"Social Media", "Games", "Entertainment", "E-Commerce & Shopping", "News & Media", "Food & Delivery", "Sports"}
CLASSES = ["productive", "neutral", "distracting"]

u = raw[raw["record_type"] == "usage"].copy()
u["ts"] = pd.to_datetime(u["ts"]); u["sec"] = u["duration_sec"].astype(float)
u["day"] = u["ts"].dt.date; u["hour"] = u["ts"].dt.hour
u["cls"] = np.where(u["category"].isin(PRODUCTIVE), "productive", np.where(u["category"].isin(DISTRACTING), "distracting", "neutral"))

# hourly[day] = array (24 hours x 3 classes) of seconds
hourly = {}
for (d, h, c), s in u.groupby(["day", "hour", "cls"])["sec"].sum().items():
    hourly.setdefault(d, np.zeros((24, 3)))[h, CLASSES.index(c)] += s
days_all = sorted(hourly)
print(f"{len(u):,} usage rows -> {len(days_all)} days ({days_all[0]} to {days_all[-1]}); the last day is still in progress")
daily = pd.Series({d: hourly[d].sum() / 60 for d in days_all}, name="minutes")
ax = daily.plot(figsize=(10, 2.8), color="#6c5ce7"); ax.set_ylabel("screen time per day, minutes"); ax.set_title("Raw material: daily screen time"); plt.show()'''

BOOTSTRAP = '''# How sure are we? Resample the {unit} 1,000 times and recompute the improvement each time.
rng = np.random.default_rng(0)
imps = []
for _ in range(1000):
    pick = rng.integers(0, len(err_model), len(err_model))
    imps.append(1 - err_model[pick].mean() / err_base[pick].mean())
imps = np.array(imps)
lo, hi = np.percentile(imps, [5, 95])
print(f"improvement over the baseline: {np.mean(imps):+.1%}  (90% of resamples between {lo:+.1%} and {hi:+.1%})")
print(f"the model beat the baseline in {(imps > 0).mean():.0%} of resamples; reached 'better' (+8%) in {(imps >= 0.08).mean():.0%}")
plt.figure(figsize=(7, 2.6)); plt.hist(imps * 100, bins=30, color="#6c5ce7"); plt.axvline(0, color="k", lw=1); plt.axvline(8, color="#2ecc71", ls="--")
plt.xlabel("improvement over baseline, %"); plt.title("Stability: {unit} resampled"); plt.show()'''

SOURCES: dict = {}


def source(name):
    def deco(fn):
        SOURCES[name] = fn
        return fn
    return deco


def load_sources() -> None:
    import nbsrc_a, nbsrc_b, nbsrc_c  # noqa: F401  (importing registers the notebooks)


def build(name: str) -> nbf.NotebookNode:
    load_sources()
    t = TEXT[name]
    nb = nbf.v4.new_notebook()
    nb.metadata = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"},
                   "colab": {"provenance": [], "name": f"{t['num']:02d}_{t['slug']}.ipynb"}}
    body = SOURCES[name]()
    types = body.pop(0)
    cells = [
        M(f"""# {t['num']} · {t['head']}
| | |
|---|---|
| **Algorithm** | {t['head']}: {t['algorithm']} |
| **Used in Peersive for** | {t['use']} |
| **Question it answers** | {t['question']} |
| **Baseline it must beat** | {t['baseline']} |
| **Minimum data** | {t['needs']} |
| **How it is judged** | {t['judged']} |

**Pipeline:** load the csv → preprocess → train → predict → accuracy → benchmark against the baseline → stability → conclusion.
Everything is plain, visible code (pandas + scikit-learn); nothing is hidden or imported from the app.

**Run on Google Colab:** *File → Upload notebook*, then *Runtime → Run all*. Step 1 asks for **`peersive_sample_data.csv`** (the same file for every notebook). Or run the cells one by one."""),
        S("Load the CSV", "One csv holds every kind of record; the `record_type` column says what each row is. The sample is **made up** (the app's own sample-data generator, 120 days) with a few habits planted on purpose: distraction comes in streaks, you open the same app after another, evenings and weekends drift more, you drink at habitual times, long or late focus sessions fail more often. So a model that finds them shows it *can* learn such patterns, not that it will predict you."),
        C(IMPORTS), C(SHOW_RECORDS.replace("{types}", repr(types))),
        S("How the algorithm works", t["how"]),
    ] + body
    n = 0
    for c in cells:
        if c.cell_type == "markdown" and "## Step {n}" in c.source:
            n += 1
            c.source = c.source.replace("{n}", str(n), 1)
    nb.cells = cells
    return nb


def run_one(path: Path):
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(path, tmp); shutil.copy(CSV, tmp)
        r = subprocess.run([sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace", "--ExecutePreprocessor.timeout=900", str(Path(tmp) / path.name)],
                           capture_output=True, text=True, cwd=tmp)
        if r.returncode == 0:
            shutil.copy(Path(tmp) / path.name, path)
    return path.name, r.returncode == 0, (r.stderr or "")[-1800:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("-j", type=int, default=3)
    ap.add_argument("--only", nargs="+")
    a = ap.parse_args()
    load_sources()
    paths = []
    for name, t in TEXT.items():
        if a.only and name not in a.only:
            continue
        p = OUT / f"{t['num']:02d}_{t['slug']}.ipynb"
        if name not in SOURCES:
            print("no source yet for", name); continue
        for old in OUT.glob(f"{t['num']:02d}_*.ipynb"):
            old.unlink()
        nbf.write(build(name), p)
        paths.append(p)
    print(f"wrote {len(paths)} notebooks to {OUT}")
    if a.run:
        with ThreadPoolExecutor(a.j) as ex:
            for name, ok, tail in ex.map(run_one, paths):
                print(("OK   " if ok else "FAIL ") + name)
                if not ok:
                    print(tail)


if __name__ == "__main__":
    main()
