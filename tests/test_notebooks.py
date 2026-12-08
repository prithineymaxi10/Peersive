"""The Colab notebooks: plain visible code (no hidden bundle), valid, and the csv they load is complete."""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
FORBIDDEN = ("BUNDLE", "peersive_lab", "base64", "zipfile", "from server", "import server")
RECORD_TYPES = ("usage", "focus_session", "water", "note", "reaction", "limit", "goal", "event", "name_label")


def test_all_notebooks_build_and_are_valid():
    import build_notebooks as bn
    from server import ml
    assert len(ml.MODULES) == 13
    for name in ml.MODULES:
        nb = bn.build(name)
        nbformat.validate(nb)
        code = [c.source for c in nb.cells if c.cell_type == "code"]
        for src in code:
            ast.parse("\n".join(ln for ln in src.splitlines() if not ln.lstrip().startswith(("%", "!"))))
        joined = "\n".join(code)
        assert not any(w in joined for w in FORBIDDEN), (name, "notebooks must be plain visible code")
        assert "peersive_sample_data.csv" in joined and "pd.read_csv" in joined
        titles = [c.source.splitlines()[0] for c in nb.cells if c.cell_type == "markdown" and c.source.startswith("## Step")]
        text = " ".join(titles).lower()
        for part in ("load", "preprocess", "predict", "model accuracy", "benchmark"):
            assert part in text, (name, part)
        assert max(len(c.source) for c in nb.cells) < 12000, "no giant embedded blob"


def test_committed_notebooks_exist_and_have_no_errors():
    files = sorted((ROOT / "notebooks").glob("*.ipynb"))
    assert len(files) == 13 and files[0].name.startswith("01_") and files[-1].name.startswith("13_")
    assert (ROOT / "notebooks" / "data" / "peersive_sample_data.csv").exists()
    for f in files:
        raw = f.read_text(encoding="utf-8")
        assert "BUNDLE" not in raw and "peersive_lab" not in raw, f.name
        nb = nbformat.read(f, 4)
        outputs = 0
        for c in nb.cells:
            if c.cell_type == "code":
                assert not any(o.output_type == "error" for o in c.get("outputs", [])), f.name
                outputs += len(c.get("outputs", []))
        assert outputs > 5, f"{f.name} has no saved results"


def test_csv_has_every_record_type_and_models_run_from_it(tmp_path):
    import pandas as pd
    df = pd.read_csv(ROOT / "notebooks" / "data" / "peersive_sample_data.csv", keep_default_na=False)
    counts = df["record_type"].value_counts().to_dict()
    assert all(counts.get(k, 0) > 0 for k in RECORD_TYPES), counts
    code = (
        "import sys; sys.path.insert(0, %r)\nimport peersive_lab as lab\nlab.start(%r)\ncounts = lab.load_csv(%r)\nassert all(counts[k] > 0 for k in ('usage', 'focus_session', 'water', 'note', 'reaction', 'limit', 'goal')), counts\n"
        "for n in ('gateways', 'daytypes'):\n    b = lab.train(n); assert b['status'] in ('ready', 'weak'), b['status']; print(n, b['verdict'])\n"
    ) % (str(ROOT / "notebooks" / "lab"), str(ROOT), str(ROOT / "notebooks" / "data" / "peersive_sample_data.csv"))
    env = dict(os.environ, PEERSIVE_LAB_DATA=str(tmp_path / "d"))
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, cwd=tmp_path)
    assert r.returncode == 0, r.stderr[-1500:]


def test_notebook_text_covers_every_model():
    from server import ml
    text = json.loads((ROOT / "scripts" / "notebook_text.json").read_text(encoding="utf-8"))
    assert sorted(text) == sorted(ml.MODULES)
