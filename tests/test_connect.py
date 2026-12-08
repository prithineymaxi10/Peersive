"""Other devices, scripts and plugins: tokens, the events endpoint, phone open/close, the inbox folder and Python plugins."""
import json
import time
from datetime import datetime, timedelta

import pytest

from server import db


@pytest.fixture(autouse=True)
def _tidy(client):
    """These tests add usage rows from other sources; take them out again so tests in other files see only their own data."""
    yield
    db.run("DELETE FROM usage WHERE source LIKE 'api:%' OR source LIKE 'inbox:%' OR source LIKE 'plugin:%'")
    db.set_settings({"device_open": {}, "plugins_enabled": False})


@pytest.fixture()
def token(client):
    r = client.post("/api/connections/tokens", json={"name": "Pixel test"})
    t = r.get_json()
    yield t["token"]
    client.delete(f"/api/connections/tokens/{t['id']}")


def post(anon, token, payload):
    return anon.post("/api/ingest/events", json=payload, headers={"Authorization": f"Bearer {token}"})


def usage(where, params=()):
    return db.rows(f"SELECT * FROM usage WHERE {where} ORDER BY id", params)


def test_token_is_shown_once_and_stored_hashed(client, token):
    listed = client.get("/api/connections").get_json()["tokens"]
    row = next(t for t in listed if t["name"] == "Pixel test")
    assert "token" not in row and row["prefix"] == token[:7]
    raw = db.one("SELECT token_hash FROM api_tokens WHERE id=?", (row["id"],))["token_hash"]
    assert token not in raw and len(raw) == 64


def test_events_need_a_valid_token(anon, token):
    assert anon.post("/api/ingest/events", json={"app": "X", "duration_sec": 5}).status_code == 401
    assert post(anon, "pv_nope", {"app": "X", "duration_sec": 5}).status_code == 401
    assert post(anon, token, {"app": "Chess.com", "duration_sec": 5}).status_code == 200
    assert anon.post("/api/ingest/events", json={"app": "X", "duration_sec": 5}, headers={"X-Peersive-Token": token}).status_code == 200


def test_phone_events_become_usage_rows_with_a_device_and_category(anon, token):
    start = (datetime.now() - timedelta(minutes=20)).isoformat(timespec="seconds")
    r = post(anon, token, {"device": "Pixel 8", "events": [
        {"app": "Instagram", "duration_sec": 600, "ts": start},
        {"app": "Duolingo", "duration_sec": 300, "ts": start, "id": "d1"},
        {"app": "", "duration_sec": 30},
        {"app": "Nothing", "duration_sec": 0},
    ]}).get_json()
    assert r["added"] >= 2 and r["rejected_count"] == 2
    rows = usage("device='Pixel 8'")
    cat = {x["app_display"]: x["category"] for x in rows}
    assert cat["Instagram"] == "Social Media" and cat["Duolingo"] == "Education"
    assert all(x["source"] == "api:Pixel test" for x in rows)
    assert sum(x["duration_sec"] for x in rows if x["app_display"] == "Instagram") == 600


def test_a_repeated_id_is_stored_once_and_long_events_are_cut_at_the_hour(anon, token):
    ev = {"app": "Reddit", "duration_sec": 5400, "ts": (datetime.now() - timedelta(hours=3)).isoformat(timespec="seconds"), "id": "same-1", "device": "Tab S9"}
    first = post(anon, token, ev).get_json()
    again = post(anon, token, ev).get_json()
    assert first["added"] >= 2 and again["added"] == 0 and again["rejected"][0]["duplicate"]
    rows = usage("device='Tab S9'")
    assert sum(r["duration_sec"] for r in rows) == 5400 and all(r["ts"][:13] == r["end_ts"][:13] or r["end_ts"][14:16] == "00" for r in rows)


def test_bad_events_are_refused_not_stored(anon, token):
    before = len(usage("1=1"))
    now = datetime.now()
    bad = [{"app": "A", "duration_sec": 60, "ts": (now + timedelta(days=2)).isoformat()},
           {"app": "A", "duration_sec": 60, "ts": (now - timedelta(days=900)).isoformat()},
           {"app": "A"}, {"duration_sec": 5}, "text", {"app": "A", "duration_sec": "abc"}]
    r = post(anon, token, {"events": bad}).get_json()
    assert r["added"] == 0 and r["rejected_count"] == len(bad) and len(usage("1=1")) == before
    huge = post(anon, token, {"app": "Huge", "duration_sec": 10 ** 7, "device": "Hugo"}).get_json()
    assert huge["seconds"] == 12 * 3600


def test_open_and_close_events_turn_into_durations(anon, token, monkeypatch):
    from server import connect
    real = connect.datetime

    class Fake(real):
        t = real.now()

        @classmethod
        def now(cls, tz=None):
            return cls.t
    monkeypatch.setattr(connect, "datetime", Fake)
    Fake.t = real.now() - timedelta(minutes=30)
    post(anon, token, {"event": "open", "app": "YouTube", "device": "Phone9"})
    Fake.t += timedelta(minutes=12)
    post(anon, token, {"event": "open", "app": "Maps", "device": "Phone9"})
    Fake.t += timedelta(minutes=4)
    post(anon, token, {"event": "screen_off", "device": "Phone9"})
    rows = {}
    for r in usage("device='Phone9'"):
        rows[r["app_display"]] = rows.get(r["app_display"], 0) + r["duration_sec"]
    assert rows == {"YouTube": 720, "Maps": 240}
    stored = len(usage("device='Phone9'"))
    Fake.t += timedelta(minutes=5)
    post(anon, token, {"event": "close", "device": "Phone9"})
    assert len(usage("device='Phone9'")) == stored


def test_forgotten_open_is_capped(anon, token, monkeypatch):
    from server import connect
    real = connect.datetime

    class Fake(real):
        t = real.now()

        @classmethod
        def now(cls, tz=None):
            return cls.t
    monkeypatch.setattr(connect, "datetime", Fake)
    Fake.t = real.now() - timedelta(hours=10)
    post(anon, token, {"event": "open", "app": "Netflix", "device": "Phone10"})
    Fake.t += timedelta(hours=9)
    post(anon, token, {"event": "close", "device": "Phone10"})
    assert sum(r["duration_sec"] for r in usage("device='Phone10'")) == 3 * 3600


def test_other_devices_show_up_in_screen_time_and_connections(client, anon, token):
    post(anon, token, {"app": "Spotify", "duration_sec": 120, "device": "Pixel 8"})
    d = client.get("/api/connections").get_json()
    assert any(x["device"] == "Pixel 8" for x in d["devices"]) and d["plugins"]["enabled"] in (True, False)
    rows = client.get("/api/usage?q=spotify&limit=50").get_json()["rows"]
    assert any(r["device"] == "Pixel 8" for r in rows)


def test_revoked_token_stops_working(client, anon):
    t = client.post("/api/connections/tokens", json={"name": "temp"}).get_json()
    assert post(anon, t["token"], {"app": "A", "duration_sec": 5}).status_code == 200
    client.delete(f"/api/connections/tokens/{t['id']}")
    assert post(anon, t["token"], {"app": "A", "duration_sec": 5}).status_code == 401


def test_inbox_folder_imports_lines_and_moves_the_file(client):
    from server import connect
    f = connect.inbox_dir() / "gitlog.jsonl"
    lines = [json.dumps({"app": "Terminal", "title": "git commit", "duration_sec": 90, "device": "Work PC", "id": "c1"}),
             "not json", json.dumps({"app": "", "duration_sec": 4}), json.dumps([1])]
    f.write_text("\n".join(lines), encoding="utf-8")
    old = time.time() - 10
    import os
    os.utime(f, (old, old))
    res = connect.import_inbox()
    assert res["files"] == 1 and res["added"] == 1 and res["rejected"] == 3
    assert not f.exists() and list((connect.inbox_dir() / "done").glob("gitlog-*.jsonl"))
    assert usage("device='Work PC' AND source='inbox:gitlog'")


PLUGIN = '''
import pathlib
def poll():
    return [{"app": "PluginApp", "duration_sec": 45, "device": "Rig"}]
def register(api):
    api.set_title("Test plugin")
    api.add_category_rules({"intranet.example": "Business", "Zorbl": "Games"})
    api.add_pack("crunch", "Crunch time", ["jira", "confluence"], "Stuff for crunch")
    api.on("block", lambda e: pathlib.Path(__file__).with_name("seen.txt").write_text(e.get("name", "?")))
    api.add_source(poll, every=30)
'''


def test_plugins_are_off_by_default_then_load_and_react(client, tmp_path):
    from server import categories as cats, packs, plugin_host
    (plugin_host.plugin_dir() / "t_demo.py").write_text(PLUGIN, encoding="utf-8")
    (plugin_host.plugin_dir() / "t_broken.py").write_text("def register(api):\n    raise RuntimeError('boom')\n", encoding="utf-8")
    (plugin_host.plugin_dir() / "t_none.py").write_text("x = 1\n", encoding="utf-8")
    try:
        client.post("/api/plugins/enable", json={"enabled": False})
        assert plugin_host.load_all() == [] and "x_crunch" not in packs.PACKS
        r = client.post("/api/plugins/enable", json={"enabled": True}).get_json()
        by = {p["name"]: p for p in r["loaded"]}
        assert by["t_demo"]["error"] == "" and by["t_demo"]["rules"] == 2 and by["t_demo"]["packs"] == 1 and by["t_demo"]["sources"] == ["poll"]
        assert "boom" in by["t_broken"]["error"] and "register" in by["t_none"]["error"]
        assert cats.category_for("", "", "intranet.example") == "Business" and cats.category_for("Zorbl") == "Games"
        assert any(p["key"] == "x_crunch" for p in client.get("/api/blocklist").get_json()["packs"])
        db.log_event("block", {"name": "reddit.com"})
        assert (plugin_host.plugin_dir() / "seen.txt").read_text() == "reddit.com"
        from server import connect
        connect.record_events(plugin_host._plugins["t_demo"].sources[0]["fn"](), "plugin:t_demo")
        assert usage("device='Rig' AND source='plugin:t_demo'")
        assert client.post("/api/plugins/enable", json={"enabled": False}).get_json()["loaded"] == []
        assert cats.category_for("", "", "intranet.example") != "Business" and "x_crunch" not in packs.PACKS
    finally:
        client.post("/api/plugins/enable", json={"enabled": False})
        for n in ("t_demo", "t_broken", "t_none"):
            (plugin_host.plugin_dir() / f"{n}.py").unlink(missing_ok=True)
        (plugin_host.plugin_dir() / "seen.txt").unlink(missing_ok=True)


def test_a_failing_hook_never_breaks_logging(client):
    from server import plugin_host
    (plugin_host.plugin_dir() / "t_hook.py").write_text('def register(api):\n    api.on("focus_end", lambda e: 1/0)\n', encoding="utf-8")
    try:
        client.post("/api/plugins/enable", json={"enabled": True})
        eid = db.log_event("focus_end", {"minutes": 25})
        assert eid and plugin_host.status()["loaded"][0]["error"]
    finally:
        client.post("/api/plugins/enable", json={"enabled": False})
        (plugin_host.plugin_dir() / "t_hook.py").unlink(missing_ok=True)


def test_pwa_files_are_served(client_signed_in=None):
    """The web app manifest and service worker must be reachable (and the worker must never cache the API)."""
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / "web"
    for name in ("manifest.webmanifest", "sw.js", "icon-192.png", "icon-512.png"):
        assert (root / name).exists(), name
    assert "/api" in (root / "sw.js").read_text()
    import json
    m = json.loads((root / "manifest.webmanifest").read_text())
    assert m["display"] == "standalone" and any(i["sizes"] == "512x512" for i in m["icons"])
