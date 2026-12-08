"""A data source: read screen time from a file another program keeps up to date."""
import csv
from pathlib import Path

LOG = Path.home() / "screentime-log.csv"


def poll():
    if not LOG.exists():
        return []
    events = []
    with LOG.open(newline="", encoding="utf-8") as f:
        for n, row in enumerate(csv.reader(f)):
            if len(row) >= 3:
                events.append({"id": f"csv-{n}", "ts": row[0], "app": row[1], "duration_sec": int(row[2]), "device": "E-reader"})
    return events


def register(api):
    api.set_title("E-reader log")
    api.add_source(poll, every=300)
