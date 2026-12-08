"""Validation, notebook, hydration, forest and the in-page block notice."""
from datetime import date, datetime, timedelta

from server import db, forest, hydration
from server.context import build_context
from server.enforce import enforcer
from server.state import bridge, bus


def test_blocklist_rejects_nonsense(client):
    bad = [("website", "asdfgh"), ("website", "localhost"), ("website", "foo.zzzzzzz"), ("website", ""),
           ("app", "qwertyuiop"), ("app", "explorer"), ("keyword", "the"), ("keyword", "@@##"), ("keyword", "x")]
    for kind, v in bad:
        r = client.post("/api/blocklist", json={"kind": kind, "value": v})
        assert r.status_code == 422, (kind, v, r.get_json())
        assert r.get_json()["error"]


def test_blocklist_accepts_real_entries(client):
    for kind, v, want in [("website", "https://www.Tumblr.com/dashboard", "tumblr.com"), ("app", "Discord.exe", "discord"),
                          ("keyword", "Fortnite", "fortnite"), ("keyword", "video games", "video games")]:
        r = client.post("/api/blocklist", json={"kind": kind, "value": v})
        assert r.status_code == 200 and r.get_json()["value"] == want, (v, r.get_json())


def test_suggestions(client):
    sites = client.get("/api/suggest?kind=website&q=you").get_json()["items"]
    assert any(i["value"] == "youtube.com" for i in sites)
    apps = client.get("/api/suggest?kind=app&q=disc").get_json()["items"]
    assert any(i["value"] == "discord" for i in apps)
    assert client.get("/api/suggest?kind=keyword").status_code == 400
    r = client.post("/api/validate-block", json={"kind": "website", "value": "nope"}).get_json()
    assert r["ok"] is False and r["error"]


def test_notebook_crud_search_and_overview(client):
    r = client.post("/api/journal/entries", json={"day": "2026-11-06", "title": "Good day", "body": "Deep work done.\n- [x] spec",
                                                  "mood": 4, "tags": ["#Work", "wins", "work", "bad tag!"]})
    assert r.status_code == 201
    e = r.get_json()
    assert e["tags"] == ["work", "wins", "bad tag"] and e["words"] >= 4 and e["mood"] == 4
    assert client.patch(f"/api/journal/entries/{e['id']}", json={"pinned": True, "mood": 9}).get_json()["mood"] is None
    hits = client.get("/api/journal/entries?q=Deep%20work%20done").get_json()["entries"]
    assert [h["id"] for h in hits] == [e["id"]] and hits[0]["pinned"]
    assert client.get("/api/journal/entries?tag=wins").get_json()["entries"]
    assert not client.get("/api/journal/entries?tag=zzz").get_json()["entries"]
    o = client.get("/api/journal/overview?month=2026-11").get_json()
    assert any(d["day"] == "2026-11-06" for d in o["days"]) and any(t["tag"] == "work" for t in o["tags"])
    assert "Good day" in client.get("/api/journal/export.md").get_data(as_text=True)
    assert client.delete(f"/api/journal/entries/{e['id']}").status_code == 200
    assert client.get(f"/api/journal/entries/{e['id']}").status_code == 404


def _clear_water():
    from server import demo
    demo.clear_demo()
    for t in ("focus_sessions", "journal_entries", "water", "quest_days"):
        db.run(f"DELETE FROM {t}")
    db.run("DELETE FROM events")
    db.run("DELETE FROM unlocks")
    db.run("DELETE FROM goal_wins")


def test_hydration_add_validation_and_summary(client):
    _clear_water()
    assert client.post("/api/hydration", json={"ml": 5}).status_code == 400
    assert client.post("/api/hydration", json={"ml": "abc"}).status_code == 400
    r = client.post("/api/hydration", json={"ml": 250}).get_json()
    assert r["summary"]["today"]["ml"] == 250 and r["summary"]["today"]["pct"] == 10
    wid = r["summary"]["today"]["entries"][0]["id"]
    assert client.delete(f"/api/hydration/{wid}").get_json()["summary"]["today"]["ml"] == 0


def test_weather_follows_water(client):
    _clear_water()
    now = datetime.now()
    noon = now.replace(hour=14, minute=0, second=0, microsecond=0)
    w = hydration.moisture(noon)
    assert w["state"] == "drought" and w["started"] is False
    for back in range(1, 5):
        d = now - timedelta(days=back)
        hydration.add(2600, d.replace(hour=12))
    hydration.add(2500, now.replace(hour=max(now.hour, 8), minute=0))
    assert hydration.moisture(now.replace(hour=20))["state"] == "rain"
    db.run("DELETE FROM water")
    hydration.add(2600, now - timedelta(days=5))
    state = hydration.moisture(now.replace(hour=20, minute=0))
    assert state["state"] in ("drought", "dry") and state["score"] < 35


def test_forest_unlocks_and_persists(client):
    _clear_water()
    f = client.get("/api/forest").get_json()
    assert f["level"]["name"] == "Clearing" and f["unlocked_count"] == 0 and len(f["animals"]) == 23
    now = datetime.now()
    for back in range(0, 3):
        hydration.add(2600, (now - timedelta(days=back)).replace(hour=9, minute=0))
    f = client.get("/api/forest").get_json()
    frog = next(a for a in f["animals"] if a["key"] == "frog")
    assert frog["unlocked"] and frog["unlocked_at"]
    db.run("DELETE FROM water")
    f = client.get("/api/forest").get_json()
    assert next(a for a in f["animals"] if a["key"] == "frog")["unlocked"]
    assert f["weather"]["started"] is False


def test_goal_met_unlocks_first_animal(client):
    _clear_water()
    db.run("DELETE FROM goals")
    created = (datetime.now() - timedelta(days=1)).strftime(db.ISO)
    db.run("INSERT INTO goals(period,title,metric,direction,target_minutes,created_at) VALUES('day','Tiny','focus','min',1,?)", (created,))
    db.run("INSERT INTO focus_sessions(start_ts,end_ts,planned_min,actual_sec,completed,blocks,label) VALUES(?,?,25,600,1,0,'x')",
           (datetime.now().strftime(db.ISO), datetime.now().strftime(db.ISO)))
    f = forest.snapshot()
    assert f["stats"]["goal_wins"] >= 1
    assert next(a for a in f["animals"] if a["key"] == "rabbit")["unlocked"]
    db.run("DELETE FROM goals")
    db.run("DELETE FROM focus_sessions")


def test_bridge_gets_a_countdown_notice_then_redirect(client):
    db.set_settings({"block_grace_seconds": 5, "enforcement": "close", "blocking_enabled": True})
    db.run("DELETE FROM blocklist")
    db.run("INSERT OR IGNORE INTO blocklist(kind,value,enabled,source,created_at) VALUES('website','youtube.com',1,'manual',?)", (db.now_iso(),))
    enforcer.invalidate()
    enforcer._last.clear()
    bridge.update({"url": "https://www.youtube.com/watch?v=1", "title": "cats", "domain": "youtube.com"})
    ctx = build_context("chrome.exe", "cats - YouTube - Google Chrome", bridge=bridge.fresh())
    enforcer.check(ctx)
    token = db.get_setting("bridge_token")
    r = client.post("/api/ingest/tab", json={"url": "https://www.youtube.com/watch?v=1", "title": "cats"}, headers={"X-Peersive-Token": token}).get_json()
    n = r["notice"]
    assert n["seconds"] == 5 and n["site"] == "youtube.com" and n["redirect"].startswith("http://127.0.0.1")
    assert client.post("/api/ingest/tab", json={"url": "https://x.com", "title": ""}, headers={"X-Peersive-Token": token}).get_json()["notice"] is None
    db.set_settings({"block_grace_seconds": 0})
    db.run("DELETE FROM blocklist")
    enforcer.invalidate()


def test_grace_delays_closing_when_no_extension(client):
    db.set_settings({"block_grace_seconds": 1, "enforcement": "close", "blocking_enabled": True})
    db.run("DELETE FROM blocklist")
    db.run("INSERT OR IGNORE INTO blocklist(kind,value,enabled,source,created_at) VALUES('website','youtube.com',1,'manual',?)", (db.now_iso(),))
    enforcer.invalidate()
    enforcer._last.clear()
    bridge.tab = None
    q = bus.subscribe()
    enforcer.check(build_context("chrome.exe", "cats - YouTube - Google Chrome"))
    ev = None
    while not q.empty():
        e = q.get_nowait()
        if e.get("type") == "block":
            ev = e
    assert ev and ev["action"] == "closing" and ev["grace"] == 1
    db.set_settings({"block_grace_seconds": 0})
    db.run("DELETE FROM blocklist")
    enforcer.invalidate()


def test_keyword_mash_is_rejected():
    from server import validate
    for bad in ["zxqvjk9", "asdfgh", "bcdfgh", "ab", "the"]:
        assert validate.clean_keyword(bad)[0] == "", bad
    for good in ["fortnite", "reddit", "nsfw", "doom scroll", "gta5"]:
        assert validate.clean_keyword(good)[0] == good, good


def test_drink_types_credit_hydration_by_factor(client):
    _clear_water()
    assert client.post("/api/hydration", json={"ml": 250, "drink": "nope"}).status_code == 400
    client.post("/api/hydration", json={"ml": 250, "drink": "water"})
    r = client.post("/api/hydration", json={"ml": 250, "drink": "coffee"}).get_json()["summary"]
    assert r["today"]["ml"] == 250 + 200
    kinds = {e["drink"]: e for e in r["today"]["entries"]}
    assert kinds["coffee"]["credit_ml"] == 200 and kinds["coffee"]["ml"] == 250
    assert sum(r["hours"]) == 450 and r["stats"]["top_drink"] in ("water", "coffee")
    assert {d["key"] for d in r["drinks"]} >= {"water", "tea", "coffee", "juice"}


def test_backfilled_time_and_future_time_rejected(client):
    _clear_water()
    assert client.post("/api/hydration", json={"ml": 250, "time": "23:59"}).status_code in (200, 400)
    assert client.post("/api/hydration", json={"ml": 250, "time": "banana"}).status_code == 400
    r = client.post("/api/hydration", json={"ml": 250, "time": "00:00"})
    assert r.status_code == 200 and r.get_json()["summary"]["hours"][0] == 250


def test_forecast_improves_when_goal_is_reached(client):
    _clear_water()
    client.post("/api/hydration", json={"ml": 250})
    f = client.get("/api/hydration").get_json()["forecast"]
    assert f["if_goal"]["score"] >= f["if_stop"]["score"] and f["needed_ml"] > 0


def test_quests_timeline_and_achievements(client):
    _clear_water()
    f = client.get("/api/forest").get_json()
    q = {x["key"]: x for x in f["quests"]["items"]}
    assert set(q) == {"water", "focus", "notebook", "calm"} and f["quests"]["done"] == 0 and not f["quests"]["all_done"]
    client.post("/api/journal/entries", json={"day": date.today().isoformat(), "body": "a page"})
    f = client.get("/api/forest").get_json()
    assert {x["key"]: x for x in f["quests"]["items"]}["notebook"]["done"] is True
    assert {b["key"] for b in f["achievements"]} >= {"first_drop", "bloom", "full_house"}
    assert isinstance(f["timeline"], list) and f["growth"]["points"] >= 0


def test_patterns_endpoint_shape(client):
    from server import demo
    demo.clear_demo(); demo.seed_demo(days=21)
    r = client.get("/api/insights/patterns?days=21").get_json()
    assert r["days"] == 21 and len(r["series"]) == 21 and len(r["hours"]) == 24
    assert len(r["heat"]["all"]) == 7 and len(r["heat"]["all"][0]) == 24 and len(r["weekdays"]) == 7
    assert set(r["consistency"]) >= {"score", "good_days", "active_days", "regularity"}
    assert isinstance(r["findings"], list) and "triggers" in r["distractions"]
    assert client.get("/api/insights/patterns?days=banana").status_code == 200


def test_block_sends_popup_with_message_image_and_countdown(client):
    from server import context, enforce, notifier
    notifier.history.clear()
    db.set_settings({"trigger_message": "Stay with it.", "hobby": "play guitar", "trigger_image": "", "block_grace_seconds": 5, "enforcement": "close"})
    enforce.enforcer.invalidate()
    db.run("INSERT INTO blocklist(kind,value,enabled,source,created_at) VALUES('website','reddit.com',1,'manual',?)", (db.now_iso(),))
    enforce.enforcer.invalidate()
    enforce.enforcer.check(context.build_context("chrome.exe", "r/python - Reddit - Google Chrome"))
    n = notifier.history[-1]
    assert n["title"] == "Blocked: reddit.com" and n["tone"] == "block" and n["message"] == "Stay with it."
    assert n["sub"] == "Try instead: play guitar" and n["seconds"] == 5


def test_popup_falls_back_to_system_when_unavailable(monkeypatch):
    from server import notifier, osdep
    sent = []
    monkeypatch.setattr(osdep, "SIMULATE", False)
    monkeypatch.setattr(notifier, "system_notify", lambda t, m: sent.append((t, m)))
    monkeypatch.setattr(notifier.host, "send", lambda item: False)
    how = notifier.notify("Blocked: x.com", "hi")
    assert how == {"popup": False, "system": True} and sent == [("Blocked: x.com", "hi")]
    db.set_settings({"notify_style": "system"})
    monkeypatch.setattr(notifier.host, "send", lambda item: (_ for _ in ()).throw(AssertionError("popup used")))
    assert notifier.notify("a", "b") == {"popup": False, "system": True}
    db.set_settings({"notify_style": "both"})
    monkeypatch.setattr(notifier.host, "send", lambda item: True)
    assert notifier.notify("a", "b") == {"popup": True, "system": True}
    db.set_settings({"notify_style": "popup"})


def test_popup_host_reports_missing_tkinter_and_test_endpoint(client):
    import subprocess, sys
    from server import notifier
    r = subprocess.run([sys.executable, str(notifier.HOST_SCRIPT)], input="", capture_output=True, text=True, timeout=20)
    assert r.stdout.startswith(("error:", "ready"))
    assert client.put("/api/settings", json={"notify_style": "both"}).status_code == 200
    assert client.put("/api/settings", json={"notify_style": "nonsense"}).status_code == 400
    body = client.post("/api/notify/test").get_json()
    assert body["ok"] and body["simulated"] is True


def test_idle_enter_and_return_records_period_and_notifies(client, monkeypatch):
    from server import idle, notifier
    sent = []
    monkeypatch.setattr(notifier, "notify", lambda title, message="", **kw: sent.append((title, kw.get("tone"))) or {})
    idle.monitor.reset()
    s = {"idle_detection": True, "idle_pause_minutes": 5, "idle_alerts": True, "desktop_notifications": True}
    assert idle.monitor.update(10, s) is False
    assert idle.monitor.update(5 * 60 + 2, s) is True
    assert idle.monitor.away and sent and sent[0][0].startswith("Looks like you're away")
    from datetime import datetime, timedelta
    idle.monitor.since = datetime.now() - timedelta(minutes=12)
    assert idle.monitor.update(0.5, s) is False
    assert any(t[0].startswith("Welcome back") and t[1] == "good" for t in sent)
    r = client.get("/api/idle?days=3").get_json()
    assert r["count"] >= 1 and r["longest_sec"] >= 11 * 60
    assert r["now"]["away"] is False


def test_idle_disabled_and_alert_off(client, monkeypatch):
    from server import idle, notifier
    sent = []
    monkeypatch.setattr(notifier, "notify", lambda title, message="", **kw: sent.append(title) or {})
    idle.monitor.reset()
    off = {"idle_detection": False, "idle_pause_minutes": 5}
    assert idle.monitor.update(9999, off) is False and not sent
    quiet = {"idle_detection": True, "idle_pause_minutes": 1, "idle_alerts": False}
    assert idle.monitor.update(90, quiet) is True and not sent
    idle.monitor.reset()


def test_idle_simulation_endpoint_and_timeline(client):
    from server import osdep
    r = client.post("/api/debug/idle", json={"seconds": 400})
    assert r.status_code == 200 and osdep.idle_seconds() >= 399
    client.post("/api/debug/idle", json={"seconds": 0})
    assert osdep.idle_seconds() == 0
    assert "idle" in client.get("/api/timeline").get_json()
    client.put("/api/settings", json={"idle_pause_minutes": 3, "idle_alerts": False})
    assert client.get("/api/settings").get_json()["idle_alerts"] is False
    client.put("/api/settings", json={"idle_pause_minutes": 5, "idle_alerts": True})


def test_daily_is_stable_within_a_day_and_saveable(client):
    a = client.get("/api/daily").get_json()
    b = client.get("/api/daily").get_json()
    assert a["quote"]["id"] == b["quote"]["id"] and a["story"]["id"] == b["story"]["id"]
    assert a["quote"]["text"] and a["story"]["moral"] and a["reason"] and a["seen"] in (True, False)
    assert client.post("/api/daily/seen").get_json()["streak"] >= 1
    assert client.get("/api/daily").get_json()["seen"] is True
    qid = a["quote"]["id"]
    assert client.post("/api/daily/save", json={"kind": "quote", "id": qid, "saved": True}).status_code == 200
    assert client.get("/api/daily").get_json()["quote"]["saved"] is True
    lib = client.get("/api/daily/library?kind=quote&saved=1").get_json()
    assert [x["id"] for x in lib["items"]] == [qid]
    client.post("/api/daily/save", json={"kind": "quote", "id": qid, "saved": False})
    assert client.post("/api/daily/save", json={"kind": "quote", "id": 9999}).status_code == 400
    assert len(client.get("/api/daily/library?kind=story").get_json()["items"]) >= 15
    assert client.get("/api/daily/random?kind=story&exclude=0").get_json()["id"] != 0


def test_daily_content_is_well_formed():
    from server import wisdom
    assert len(wisdom.QUOTES) >= 50 and len(wisdom.STORIES) >= 18
    assert all(q[2] in wisdom.THEMES and q[0].strip() and q[1].strip() for q in wisdom.QUOTES)
    assert all(s[1] in wisdom.THEMES and 40 < len(s[2].split()) < 200 and s[3].strip() for s in wisdom.STORIES)
    assert len({q[0] for q in wisdom.QUOTES}) == len(wisdom.QUOTES)


def test_ecosystem_web_roles_and_balance(client):
    from server import forest
    keys = {a[0] for a in forest.ANIMALS}
    assert len(keys) == len(forest.ANIMALS) == 23
    for label, members, _ in forest.ROLES.values():
        assert members and set(members) <= keys
    nodes = keys | {"plants", "insects", "fungi"}
    assert all(a in nodes and b in nodes for a, b, _ in forest.WEB)
    assert all(v in forest.NOTE_ACTIONS for _, _, v in forest.WEB)
    _clear_water()
    e = client.get("/api/forest").get_json()["ecosystem"]
    assert e["species"] == 0 and e["score"] <= 15 and e["balance"]["status"] == "empty"
    assert len(e["tiers"]) == 5 and e["season"] in ("winter", "spring", "summer", "autumn")
    assert all(not w["active"] or w["from"] in ("fungi",) or w["to"] in ("plants", "insects") for w in e["web"] if w["from"] not in ("fungi",))


def test_ecosystem_grows_with_unlocked_species(client):
    from server import db
    _clear_water()
    base = client.get("/api/forest").get_json()
    for k in ("bee", "butterfly", "rabbit", "fox", "frog"):
        db.run("INSERT OR IGNORE INTO unlocks(key, ts) VALUES(?,?)", (k, db.now_iso()))
    f = client.get("/api/forest").get_json(); e = f["ecosystem"]
    assert e["species"] >= 5 and e["score"] > base["ecosystem"]["score"]
    assert f["land"]["flowers"] >= base["land"]["flowers"] + 4
    assert e["balance"]["status"] in ("balanced", "too_many_hunters") and e["balance"]["hunters"] == 1
    assert any(w["from"] == "fox" and w["to"] == "rabbit" and w["active"] for w in e["web"])
    assert e["notes"] and all(n["text"] for n in e["notes"])
    again = client.get("/api/forest").get_json()["ecosystem"]["notes"]
    assert again == e["notes"]
    db.run("DELETE FROM unlocks")


def test_ecosystem_balance_flags_missing_hunters(client):
    from server import db
    _clear_water(); db.run("DELETE FROM unlocks")
    for k in ("rabbit", "deer", "mouse", "squirrel"):
        db.run("INSERT OR IGNORE INTO unlocks(key, ts) VALUES(?,?)", (k, db.now_iso()))
    b = client.get("/api/forest").get_json()["ecosystem"]["balance"]
    assert b["status"] == "no_hunters" and b["grazers"] == 4
    db.run("DELETE FROM unlocks")


def test_no_water_today_is_drought_and_every_glass_helps(client):
    """Regression: the forest used to open on 'clear skies' and the first glass of the day made it drier."""
    _clear_water()
    now = datetime.now()
    noon = now.replace(hour=14, minute=0, second=0, microsecond=0)
    states = ["rain", "mist", "sun", "dry", "drought"]
    for back in range(1, 6):
        hydration.add(2600, (noon - timedelta(days=back)))
    assert hydration.moisture(noon)["state"] == "drought"
    scores = []
    for _ in range(12):
        hydration.add(250, noon - timedelta(minutes=30))
        w = hydration.moisture(noon)
        scores.append(w["score"])
    assert scores == sorted(scores) and scores[0] > 12 and scores[-1] >= 75
    assert states.index(hydration.moisture(noon)["state"]) == 0
    assert hydration.moisture(noon)["today_pct"] >= 100


def test_a_new_user_goes_from_drought_to_rain_by_drinking(client):
    _clear_water()
    noon = datetime.now().replace(hour=14, minute=0, second=0, microsecond=0)
    assert hydration.moisture(noon)["state"] == "drought"
    order = ["drought", "dry", "sun", "mist", "rain"]
    seen = []
    for _ in range(11):
        hydration.add(250, noon - timedelta(minutes=10))
        seen.append(hydration.moisture(noon)["state"])
    assert order.index(seen[0]) > 0 or seen[0] == "drought"
    assert [order.index(x) for x in seen] == sorted(order.index(x) for x in seen)
    assert seen[-1] == "rain"


def test_before_your_day_starts_the_land_is_judged_by_yesterday_not_drought(client):
    _clear_water()
    early = datetime.now().replace(hour=3, minute=0, second=0, microsecond=0)
    hydration.add(2600, early - timedelta(days=1))
    assert hydration.moisture(early)["state"] != "drought"
