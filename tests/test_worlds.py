"""The multi-world forest: worlds, treasure chests, residents, the sky that follows today's screen time, and the badges that go with them."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from server import db, forest

ROOT = Path(__file__).resolve().parent.parent


def _wipe():
    for t in ("usage", "focus_sessions", "journal_entries", "water", "quest_days", "goal_wins", "unlocks"):
        db.run(f"DELETE FROM {t}")


def _usage(category: str, seconds: int, hour: int = 10):
    ts = datetime.now().replace(hour=hour, minute=0, second=0, microsecond=0).strftime(db.ISO)
    db.run("INSERT INTO usage(ts,end_ts,app_exe,app_display,category,duration_sec,source) VALUES(?,?,?,?,?,?,'manual')", (ts, ts, "x.exe", "X", category, seconds))


def test_world_tables_are_consistent():
    keys = [w[0] for w in forest.WORLDS]
    assert len(keys) == len(set(keys)) == 7
    needs = [w[2] for w in forest.WORLDS]
    assert needs[0] == 0 and needs == sorted(needs) and len(set(needs)) == len(needs)
    assert set(forest.HOME_WORLD.values()) <= set(keys)
    assert {r[5] for r in forest.RESIDENTS} <= set(keys)
    assert len(forest.RESIDENTS) == 18
    animal_keys = {a[0] for a in forest.ANIMALS}
    assert not animal_keys & {r[0] for r in forest.RESIDENTS}


def test_every_world_has_three_chests_with_known_stats():
    st = forest.stats()
    assert len(forest.CHESTS) == 21 and len({c[1] for c in forest.CHESTS}) == 21
    for w in forest.WORLDS:
        assert sum(1 for c in forest.CHESTS if c[0] == w[0]) == 3
    for _w, _k, _n, stat, target in forest.CHESTS:
        assert stat in forest.STAT_NAMES and target > 0
        assert stat in st or stat == "hydration_streak_best"
    assert all(r[2] in st for r in forest.RESIDENTS)


def test_frontend_world_order_matches_backend():
    js = (ROOT / "web-src" / "src" / "forest" / "pixel" / "maps.js").read_text(encoding="utf-8")
    m = re.search(r"WORLD_ORDER\s*=\s*\[([^\]]+)\]", js)
    assert m
    assert re.findall(r'"([a-z]+)"', m.group(1)) == [w[0] for w in forest.WORLDS]


def test_worlds_view_opens_worlds_and_chests():
    st = {k: 0 for k in forest.stats()}
    st.update(goal_wins=1, hydration_days=3)
    view = forest.worlds_view(st, 100, {}, {"state": "normal"})
    assert [w["key"] for w in view][:2] == ["meadow", "woods"]
    meadow = view[0]
    assert meadow["open"] and view[1]["open"] and not view[2]["open"]
    assert view[2]["points_to_go"] == 100
    opened = {c["key"] for c in meadow["chests"] if c["open"]}
    assert opened == {"seed_pouch", "dew_jar"}
    assert all(0 <= c["progress"] <= c["target"] for w in view for c in w["chests"])


def test_hiding_residents_in_a_drought():
    st = {k: 0 for k in forest.stats()}
    view = forest.worlds_view(st, 0, {"pony": "2026-01-01"}, {"state": "drought"})
    pony = next(r for r in view[0]["residents"] if r["key"] == "pony")
    assert pony["unlocked"] and pony["hiding"]


def test_chests_add_points():
    base = {k: 0 for k in forest.stats()}
    opened = {**base, "goal_wins": 1}
    assert forest._points(opened) == forest._points(base) + 25 + forest.CHEST_BONUS


def test_sky_follows_screen_time():
    _wipe()
    assert forest.sky_mood()["state"] == "fresh"
    _usage("Productivity", 3 * 3600)
    assert forest.sky_mood()["state"] == "bright"
    _usage("Games", 3 * 3600, hour=14)
    assert forest.sky_mood()["state"] == "gloomy"
    _wipe()


def test_calm_days_and_resident_unlock(client):
    _wipe()
    assert forest.calm_days() == 0
    _usage("Productivity", 3600)
    assert forest.calm_days() == 1
    snap = client.get("/api/forest").get_json()
    assert snap["residents_total"] == 18 and snap["residents_met"] == 0
    assert len(snap["worlds"]) == 7 and snap["worlds"][0]["open"] and snap["sky"]["state"] in {"fresh", "bright", "ok", "gloomy"}
    assert snap["total_animals"] == 23 and set(snap["home_world"]) == {a[0] for a in forest.ANIMALS}
    keys = {b["key"] for b in snap["achievements"]}
    assert {"treasure", "explorer", "calm_month"} <= keys
    _wipe()


def test_residents_move_in_when_their_target_is_reached(monkeypatch):
    _wipe()
    real = forest.stats()
    monkeypatch.setattr(forest, "stats", lambda: {**real, "goal_wins": 6, "calm_days": 30})
    fresh = {f["key"] for f in forest.sync(announce=False)}
    assert {"pony", "firefly"} <= fresh and "badger" not in fresh
    assert not forest.sync(announce=False)
    snap = forest.snapshot()
    assert snap["residents_met"] >= 2 and snap["unlocked_count"] <= snap["total_animals"]
    _wipe()
