"""Merge scripts/catalog_extra.py into data/categories.csv (idempotent: names already present are left alone)."""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))
from catalog_extra import CATALOG  # noqa: E402

path = ROOT / "data" / "categories.csv"
with open(path, newline="", encoding="utf-8", errors="ignore") as fh:
    rows = list(csv.DictReader(fh))
have = {(r["Name"] or "").strip().lower() for r in rows}
cats = {r["Category"] for r in rows}
added = 0
with open(path, "a", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    for cat, blob in CATALOG.items():
        assert cat in cats, f"unknown category {cat}"
        for raw in blob.split():
            if "/" in raw:
                continue
            for name in {raw.lower(), raw.lower().replace("_", " ")}:
                if name in have or len(name) < 2:
                    continue
                have.add(name)
                w.writerow([name, "Website" if "." in name and " " not in name else "App", cat])
                added += 1
print("added", added, "names; total", len(have))
