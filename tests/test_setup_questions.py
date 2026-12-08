"""The first-run questions: name, waking day, what you are here for."""
from datetime import datetime

import pytest

from server import breaks, db


@pytest.fixture(autouse=True)
def restore():
    keep = {k: db.get_setting(k) for k in ("display_name", "day_start_hour", "day_end_hour", "focus_areas", "smart_breaks")}
    yield
    db.set_settings(keep)


def put(client, **kw):
    return client.put("/api/settings", json=kw)


def test_defaults_exist(client):
    s = client.get("/api/settings").get_json()
    assert s["display_name"] == "" and s["day_start_hour"] == 6 and s["day_end_hour"] == 23 and s["focus_areas"] == []


def test_name_is_trimmed_and_capped(client):
    s = put(client, display_name="   Priya   ").get_json()
    assert s["display_name"] == "Priya"
    assert len(put(client, display_name="x" * 500).get_json()["display_name"]) == 40


def test_focus_areas_keep_only_known_values_once_each(client):
    s = put(client, focus_areas=["focus", "focus", "block", "<script>", 7, "health"]).get_json()
    assert s["focus_areas"] == ["focus", "block", "health"]
    assert put(client, focus_areas="focus").status_code == 400
    assert client.get("/api/settings").get_json()["focus_areas"] == ["focus", "block", "health"]


def _day(client):
    j = client.get("/api/settings").get_json()
    return j["day_start_hour"], j["day_end_hour"]


def test_waking_day_is_clamped_and_must_be_at_least_four_hours(client):
    assert put(client, day_start_hour=7, day_end_hour=22).status_code == 200 and _day(client) == (7, 22)
    assert put(client, day_start_hour=20, day_end_hour=21).status_code == 400
    assert _day(client) == (7, 22)
    assert put(client, day_start_hour=-5, day_end_hour=99).status_code == 200
    assert _day(client) == (0, 24)
    assert put(client, day_start_hour="soon").status_code == 400
    assert _day(client) == (0, 24)


def test_only_one_end_given_is_checked_against_the_stored_start(client):
    put(client, day_start_hour=10, day_end_hour=20)
    assert put(client, day_end_hour=12).status_code == 400
    assert _day(client) == (10, 20)


class _Clock:
    hour = 20

    @classmethod
    def now(cls):
        return datetime(2026, 11, 19, cls.hour, 30)


def test_break_nudges_follow_the_waking_day_you_chose(monkeypatch):
    called = []
    monkeypatch.setattr(breaks, "datetime", _Clock)
    monkeypatch.setattr(breaks, "status", lambda *a, **k: called.append(1) or {"state": "idle", "suggestions": []})
    db.set_settings({"smart_breaks": True, "day_start_hour": 9, "day_end_hour": 17})
    _Clock.hour = 20
    breaks.maybe_nudge()
    assert called == []
    _Clock.hour = 10
    breaks.maybe_nudge()
    assert called == [1]
