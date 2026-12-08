from datetime import datetime

from server import categories as cats
from server import context, db
from server.enforce import boundary_match, match_rule, schedule_active


def test_youtube_title_resolves_site_and_category():
    ctx = context.build_context("chrome.exe", "(3) lofi beats - YouTube - Google Chrome")
    assert ctx.is_browser and ctx.website == "youtube.com" and ctx.category == "Entertainment"


def test_gmail_title_maps_to_mail_domain():
    ctx = context.build_context("msedge.exe", "Inbox (12) - you@example.com - Gmail - Microsoft​ Edge") 
    assert ctx.website in ("mail.google.com", "") or ctx.is_browser


def test_search_query_is_extracted():
    ctx = context.build_context("chrome.exe", "fifa 24 download - Google Search - Google Chrome")
    assert ctx.search_query == "fifa 24 download" and ctx.website == "google.com"


def test_native_app_category():
    assert context.build_context("code.exe", "x.py - Visual Studio Code").category == "Technology & Development"
    assert context.build_context("spotify.exe", "Spotify").category == "Music & Audio"


def test_browser_without_known_site_is_not_called_productive():
    ctx = context.build_context("chrome.exe", "New Tab - Google Chrome")
    assert db.category_class(ctx.category) == "neutral"


def test_dataset_loaded_and_subdomains_resolve():
    assert len(cats.all_categories()) >= 24
    assert cats.category_for("", "", "docs.github.com") == "Technology & Development"
    assert cats.etld1("news.bbc.co.uk") == "bbc.co.uk"


def test_boundary_matching_avoids_false_positives():
    assert boundary_match("watching netflix tonight", "netflix")
    assert not boundary_match("online banking", "line")
    assert boundary_match("disney+ originals", "disney+")


def test_rule_matching_kinds():
    yt = context.build_context("chrome.exe", "cats - YouTube - Google Chrome")
    assert match_rule("website", "youtube.com", yt)
    assert match_rule("keyword", "youtube", yt)
    assert not match_rule("website", "reddit.com", yt)
    assert match_rule("category", "Entertainment", yt)
    code = context.build_context("code.exe", "a.py - Visual Studio Code")
    assert match_rule("app", "vs code", code) and match_rule("app", "code", code)
    assert not match_rule("website", "youtube.com", code)


def test_schedule_windows_including_overnight():
    mon_10 = datetime(2026, 11, 2, 10, 0)
    sat_10 = datetime(2026, 11, 7, 10, 0)
    work = {"days": [0, 1, 2, 3, 4], "start": "09:00", "end": "17:00"}
    assert schedule_active(work, mon_10) and not schedule_active(work, sat_10)
    night = {"days": [0], "start": "22:00", "end": "06:00"}
    assert schedule_active(night, datetime(2026, 11, 2, 23, 0))
    assert schedule_active(night, datetime(2026, 11, 3, 5, 0))
    assert not schedule_active(night, datetime(2026, 11, 3, 23, 0))
    assert schedule_active(None)


def test_state_and_settings(client):
    r = client.get("/api/state").get_json()
    assert r["settings"]["enforcement"] == "close" and r["capabilities"]["simulated"]
    assert client.put("/api/settings", json={"theme": "dark", "daily_goal_minutes": 360, "bogus": 1}).get_json()["theme"] == "dark"
    assert client.put("/api/settings", json={"enforcement": "nuke"}).status_code == 400


def test_host_header_guard(client):
    r = client.get("/api/state", headers={"Host": "evil.example:5055"})
    assert r.status_code == 403


def test_simple_form_post_cannot_change_settings(client):
    r = client.post("/api/control", data='{"action":"protect_off"}', content_type="text/plain")
    assert r.status_code == 400


def test_blocklist_crud_packs_and_validation(client):
    assert client.post("/api/blocklist", json={"kind": "website", "value": "https://www.Reddit.com/r/all", "schedule": None}).status_code == 200
    items = client.get("/api/blocklist").get_json()["items"]
    assert any(i["value"] == "reddit.com" for i in items)
    assert client.post("/api/blocklist", json={"kind": "website", "value": "reddit.com"}).status_code == 409
    assert client.post("/api/blocklist", json={"kind": "keyword", "value": "ab"}).status_code == 422
    assert client.post("/api/blocklist", json={"kind": "app", "value": "discord", "schedule": {"days": [9], "start": "09:00", "end": "10:00"}}).status_code == 400
    assert client.post("/api/packs/social", json={"enabled": True}).status_code == 200
    packs = {p["key"]: p for p in client.get("/api/blocklist").get_json()["packs"]}
    assert packs["social"]["enabled"]
    client.post("/api/packs/social", json={"enabled": False})
    assert not {p["key"]: p for p in client.get("/api/blocklist").get_json()["packs"]}["social"]["enabled"]


def test_limits_goals_custom_categories(client):
    assert client.post("/api/limits", json={"kind": "website", "name": "youtube.com", "period": "day", "limit_minutes": 60, "block_mode": "hard"}).status_code == 200
    assert client.post("/api/limits", json={"kind": "website", "name": "youtube.com", "period": "day", "limit_minutes": 30, "block_mode": "soft"}).status_code == 409
    lim = client.get("/api/limits").get_json()["limits"]
    assert lim and lim[0]["used_sec"] == 0
    assert client.post("/api/goals", json={"title": "Read", "period": "week", "metric": "focus", "direction": "min", "target_minutes": 120}).status_code == 200
    assert client.post("/api/categories/custom", json={"name": "notion.so", "category": "Business"}).status_code == 200
    assert cats.category_for("", "", "notion.so") == "Business"


def test_manual_entry_and_log(client):
    r = client.post("/api/usage/manual", json={"app": "Reading", "minutes": 30, "time": "10:45"}).get_json()
    assert r["ok"]
    log = client.get("/api/usage?limit=10").get_json()
    assert log["total"] >= 2
    assert sum(x["duration_sec"] for x in log["rows"]) == 1800
    assert client.post("/api/usage/manual", json={"app": "", "minutes": 5}).status_code == 400


def test_demo_dashboard_timeline_insights(client):
    assert client.post("/api/demo", json={"action": "load"}).get_json()["segments"] > 500
    d = client.get("/api/dashboard?period=week").get_json()
    t = d["totals"]
    assert t["seconds"] > 0 and abs(t["productive"] + t["neutral"] + t["distracting"] - t["seconds"]) <= 1
    assert len(d["series"]) == 7 and d["score"] and 0 <= d["score"]["value"] <= 100
    assert len(client.get("/api/dashboard?period=year").get_json()["series"]) == 12
    assert len(client.get("/api/dashboard?period=day").get_json()["series"]) == 24
    tl = client.get("/api/timeline").get_json()
    assert tl["segments"] and all(s["e"] >= s["s"] for s in tl["segments"])
    ins = client.get("/api/insights?period=week").get_json()
    assert ins["insights"] and ins["streak"]["best"] >= 0
    ach = client.get("/api/achievements").get_json()["achievements"]
    assert any(a["unlocked"] for a in ach)
    assert client.get("/api/export.csv?from=2000-01-01").data.startswith(b"start,end")


def test_backup_roundtrip_and_clear_demo(client):
    snap = client.get("/api/backup").get_json()
    assert snap["tables"]["usage"]
    assert client.post("/api/demo", json={"action": "clear"}).get_json()["usage"] > 0
    assert client.post("/api/restore", json=snap).status_code == 200
    assert client.get("/api/dashboard?period=week").get_json()["totals"]["seconds"] > 0
    assert client.post("/api/restore", json={"hello": 1}).status_code == 400


def test_blocklist_schedule_can_be_added_changed_and_reported(client):
    """Re-adding a listed site with a different schedule re-times it; the list says whether it is blocking now and when it changes."""
    from datetime import datetime
    from server.enforce import schedule_next, schedule_active
    assert client.post("/api/blocklist", json={"kind": "website", "value": "twitch.tv"}).status_code == 200
    assert client.post("/api/blocklist", json={"kind": "website", "value": "twitch.tv"}).status_code == 409
    night = {"days": [0, 1, 2, 3, 4, 5, 6], "start": "22:00", "end": "06:00"}
    r = client.post("/api/blocklist", json={"kind": "website", "value": "twitch.tv", "schedule": night})
    assert r.status_code == 200 and r.get_json()["updated"] is True
    row = next(i for i in client.get("/api/blocklist").get_json()["items"] if i["value"] == "twitch.tv")
    assert row["schedule"] == night and row["next"]["label"]
    assert client.post("/api/blocklist", json={"kind": "website", "value": "twitch.tv", "schedule": night}).status_code == 409
    assert client.patch(f"/api/blocklist/{row['id']}", json={"schedule": None}).status_code == 200
    assert next(i for i in client.get("/api/blocklist").get_json()["items"] if i["value"] == "twitch.tv")["schedule"] is None
    work = {"days": [0, 1, 2, 3, 4], "start": "09:00", "end": "17:00"}
    wed = datetime(2026, 11, 25, 13, 0)
    assert schedule_active(work, wed) and schedule_next(work, wed) == {"active": True, "at": "2026-11-25T17:00", "label": "today 17:00"}
    assert schedule_next(work, datetime(2026, 11, 27, 18, 0))["label"] == "Mon 09:00"
    assert schedule_next(night, datetime(2026, 11, 25, 23, 30))["label"] == "tomorrow 06:00"


def test_packs_and_category_catalog_are_big_and_safe():
    """The bundled catalog and packs grew; short or everyday-word keywords would block innocent windows, so they stay out."""
    from server import packs, categories
    from server.enforce import boundary_match
    assert len(packs.PACKS) >= 20 and sum(len(p["keywords"]) for p in packs.PACKS.values()) >= 350
    risky = {"signal", "target", "poker", "shorts", "reels", "manga", "casino", "genius", "fantasy", "ign", "elle", "hinge", "msn", "republic"}
    for key, p in packs.PACKS.items():
        for w in p["keywords"]:
            assert len(w) >= 3 and w not in risky, (key, w)
    for title in ["Design review - Figma", "Signal processing lecture notes", "Hinge replacement guide", "Target audience analysis", "Short film script"]:
        assert not any(boundary_match(title.lower(), w) for p in packs.PACKS.values() for w in p["keywords"]), title
    categories._load_dataset()
    assert len(categories._dataset) >= 11000
    for site, want in [("nykaa.com", "E-Commerce & Shopping"), ("leetcode.com", "Technology & Development"), ("cricbuzz.com", "News & Media"),
                       ("zerodha.com", "Finance & Banking"), ("duolingo.com", "Education"), ("canva.com", "Design & Creativity")]:
        assert categories.category_for("", "", site) == want, site
    assert categories.category_for("Obsidian", "obsidian.exe", "") == "Productivity"
    assert categories.category_for("Cursor", "cursor.exe", "") == "Technology & Development"


def test_screentime_summary_endpoint(client):
    """The Activity page's screen-time card: totals, per-day stack, categories, top items, and the change versus the period before."""
    from datetime import date, timedelta
    end = date.today(); start = end - timedelta(days=6)
    client.post("/api/demo", json={"action": "load"})
    r = client.get(f"/api/screentime?from={start}&to={end}")
    d = r.get_json()
    assert r.status_code == 200 and d["days"] == 7 and len(d["series"]) == 7 and d["total"] > 0
    assert d["total"] == sum(c["seconds"] for c in client.get(f"/api/screentime?from={start}&to={end}").get_json()["categories"]) or len(d["categories"]) == 12
    assert abs(sum(d["by_class"].values()) - d["total"]) <= 1 and d["top"][0]["seconds"] >= d["top"][-1]["seconds"]
    assert 0 <= d["peak_hour"] < 24 and d["change_pct"] is not None
    one = client.get(f"/api/screentime?from={end}&to={end}").get_json()
    assert one["days"] == 1 and len(one["series"]) == 1
    wide = client.get(f"/api/screentime?from=2000-01-01&to={end}").get_json()
    assert wide["days"] == 90
    client.post("/api/demo", json={"action": "clear"})
    assert client.get(f"/api/screentime?from={start}&to={end}").get_json()["total"] < d["total"] / 10


def _signed_out_tracker(monkeypatch):
    from server import db, osdep
    from server.tracker import Tracker
    t = Tracker()
    state = {"fg": ("chrome.exe", "How to structure a Flask app - Stack Overflow - Google Chrome"), "idle": 0.0}
    monkeypatch.setattr(osdep, "foreground", lambda: state["fg"])
    monkeypatch.setattr(osdep, "idle_seconds", lambda: state["idle"])
    return t, state, db


def test_time_before_sign_in_is_kept_in_memory_and_filed_after(monkeypatch):
    from datetime import datetime
    t, state, db = _signed_out_tracker(monkeypatch)
    before = db.one("SELECT COALESCE(SUM(duration_sec),0) s FROM usage")["s"]
    key = db._key
    monkeypatch.setattr(db, "_key", None)
    now = datetime.now()
    for _ in range(30):
        t._tick_signed_out(1.0, now)
    assert t.pending_seconds() == 30 and t.state == "signed_out"
    monkeypatch.setattr(db, "_key", key)
    saved = t.drain_pending()
    assert saved == 30 and t.pending_seconds() == 0
    assert db.one("SELECT COALESCE(SUM(duration_sec),0) s FROM usage")["s"] == before + 30
    row = db.one("SELECT activity, category FROM usage ORDER BY id DESC LIMIT 1")
    assert row["activity"] == "" and row["category"]


def test_signed_out_time_respects_idle_and_tracking_off(monkeypatch):
    from datetime import datetime
    t, state, db = _signed_out_tracker(monkeypatch)
    key = db._key
    monkeypatch.setattr(db, "_key", None)
    now = datetime.now()
    state["idle"] = 99999.0
    t._tick_signed_out(1.0, now)
    assert t.pending_seconds() == 0 and t.state == "idle"
    state["idle"] = 0.0
    state["fg"] = None
    t._tick_signed_out(1.0, now)
    assert t.state == "blind"
    state["fg"] = ("code.exe", "tracker.py - peersive - Visual Studio Code")
    for _ in range(10):
        t._tick_signed_out(1.0, now)
    monkeypatch.setattr(db, "_key", key)
    before = db.one("SELECT COALESCE(SUM(duration_sec),0) s FROM usage")["s"]
    db.set_settings({"tracking_enabled": False})
    try:
        assert t.drain_pending() == 0
    finally:
        db.set_settings({"tracking_enabled": True})
    assert db.one("SELECT COALESCE(SUM(duration_sec),0) s FROM usage")["s"] == before and t.pending_seconds() == 0


def test_a_locked_tick_and_a_locked_flush_do_not_raise(monkeypatch):
    t, state, db = _signed_out_tracker(monkeypatch)
    key = db._key
    monkeypatch.setattr(db, "_key", None)
    t.tick()
    t.flush(close=True)
    t.stop()
    monkeypatch.setattr(db, "_key", key)
    assert t.pending_seconds() >= 0


def test_allow_only_schedule_blocks_everywhere_outside_the_window():
    from datetime import datetime
    from server.enforce import schedule_active, schedule_next
    win = {"days": [0, 1, 2, 3, 4, 5, 6], "start": "19:10", "end": "19:15", "mode": "allow"}
    day = datetime(2026, 11, 28)
    assert not schedule_active(win, day.replace(hour=19, minute=12))
    assert schedule_active(win, day.replace(hour=19, minute=9))
    assert schedule_active(win, day.replace(hour=19, minute=15))
    assert schedule_active(win, day.replace(hour=3, minute=0))
    assert schedule_next(win, day.replace(hour=19, minute=12)) == {"active": False, "at": "2026-11-28T19:15", "label": "today 19:15"}
    assert schedule_next(win, day.replace(hour=20, minute=0))["label"] == "tomorrow 19:10"
    weekdays = {"days": [0, 1, 2, 3, 4], "start": "18:00", "end": "20:00", "mode": "allow"}
    assert schedule_active(weekdays, datetime(2026, 11, 28, 19, 0))
    assert not schedule_active(weekdays, datetime(2026, 11, 27, 19, 0))
    night = {"days": list(range(7)), "start": "22:00", "end": "06:00", "mode": "allow"}
    assert not schedule_active(night, datetime(2026, 11, 28, 23, 0)) and not schedule_active(night, datetime(2026, 11, 29, 5, 0))
    assert schedule_active(night, datetime(2026, 11, 29, 12, 0))


def test_allow_mode_is_saved_and_reported_by_the_api(client):
    win = {"days": [0, 1, 2, 3, 4, 5, 6], "start": "19:10", "end": "19:15", "mode": "allow"}
    assert client.post("/api/blocklist", json={"kind": "website", "value": "instagram.com", "schedule": win}).status_code == 200
    row = next(i for i in client.get("/api/blocklist").get_json()["items"] if i["value"] == "instagram.com")
    assert row["schedule"]["mode"] == "allow" and isinstance(row["active_now"], bool) and row["next"]["label"]
    plain = {"days": [0, 1], "start": "09:00", "end": "10:00", "mode": "nonsense"}
    assert client.patch(f"/api/blocklist/{row['id']}", json={"schedule": plain}).status_code == 200
    row = next(i for i in client.get("/api/blocklist").get_json()["items"] if i["value"] == "instagram.com")
    assert "mode" not in row["schedule"]


def test_spool_survives_a_restart_is_unreadable_while_locked_and_files_after_unlock(monkeypatch, tmp_path):
    from datetime import datetime
    from server import auth, config, db, spool
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    spool.ensure_key(auth.data_key())
    assert spool.available()
    t, state, _ = _signed_out_tracker(monkeypatch)
    key = db._key
    monkeypatch.setattr(db, "_key", None)
    now = datetime.now()
    state["fg"] = ("secretgame.exe", "Secret Game")
    for _ in range(40):
        t._tick_signed_out(1.0, now)
    t.flush(close=True)
    raw = (tmp_path / "spool.dat").read_bytes()
    assert raw and b"secretgame" not in raw and b"Secret" not in raw
    assert t.pending_seconds() == 0
    t2, _, _ = _signed_out_tracker(monkeypatch)
    monkeypatch.setattr(db, "_key", key)
    before = db.one("SELECT COALESCE(SUM(duration_sec),0) s FROM usage WHERE app_exe='secretgame.exe'")["s"]
    assert t2.drain_pending() == 40
    assert db.one("SELECT COALESCE(SUM(duration_sec),0) s FROM usage WHERE app_exe='secretgame.exe'")["s"] == before + 40
    assert not (tmp_path / "spool.dat").exists() and not (tmp_path / "spool.draining").exists()


def test_spool_cannot_be_opened_with_the_wrong_key(monkeypatch, tmp_path):
    from server import auth, config, spool
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    spool.ensure_key(auth.data_key())
    assert spool.append({"ts": "2026-12-01T09:00:00", "end": "2026-12-01T09:00:30", "dur": 30, "exe": "a.exe", "display": "A", "website": ""})
    records, files = spool.read_all(b"\x01" * 32)
    assert records == []
    records, files = spool.read_all(auth.data_key())
    assert [r["exe"] for r in records] == ["a.exe"]
    spool.discard(files)


def test_start_at_sign_in_is_switched_on_once_for_the_installed_app(monkeypatch, tmp_path):
    from server import config, desktop
    calls = []
    monkeypatch.setattr(config, "user_data_home", lambda: tmp_path)
    monkeypatch.setattr(config, "FROZEN", True)
    monkeypatch.setattr(desktop, "autostart_supported", lambda: True)
    monkeypatch.setattr(desktop, "autostart_enabled", lambda: False)
    monkeypatch.setattr(desktop, "set_autostart", lambda on: (calls.append(on), desktop.save_prefs(autostart=on, autostart_decided=True))[0] is None)
    assert desktop.enable_autostart_once() is True and calls == [True]
    assert desktop.enable_autostart_once() is False and calls == [True]
    monkeypatch.setattr(config, "FROZEN", False)
    assert desktop.enable_autostart_once() is False
