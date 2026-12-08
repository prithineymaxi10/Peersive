import time
from datetime import datetime

import pytest

from server import context, db
from server.enforce import enforcer
from server.focus import focus
from server.state import bridge, bus


@pytest.fixture(autouse=True)
def clean():
    for t in ("blocklist", "limits", "events", "usage", "focus_sessions"):
        db.run(f"DELETE FROM {t}")
    db.set_settings({"enforcement": "close", "blocking_enabled": True, "focus_state": None})
    enforcer.invalidate()
    enforcer._last.clear()
    enforcer._sessions.clear()
    enforcer.hard_blocked.clear()
    enforcer._limits = []
    enforcer._warned.clear()
    bridge.tab, bridge.pending_redirect = None, None
    if focus.active:
        focus.stop(force=True)
    yield
    if focus.active:
        focus.stop(force=True)


def blocks():
    return db.rows("SELECT payload FROM events WHERE kind='block'")


def yt():
    return context.build_context("chrome.exe", "cats - YouTube - Google Chrome")


def test_blocklist_hit_logs_event_publishes_and_debounces():
    db.run("INSERT INTO blocklist(kind,value,enabled,source,created_at) VALUES('website','youtube.com',1,'manual',?)", (db.now_iso(),))
    enforcer.invalidate()
    q = bus.subscribe()
    enforcer.check(yt())
    enforcer.check(yt())
    assert len(blocks()) == 1
    ev = q.get_nowait()
    assert ev["type"] == "block" and ev["name"] == "youtube.com" and ev["action"] in ("closed_tab", "skipped")
    bus.unsubscribe(q)


def test_notify_mode_takes_no_action():
    db.set_settings({"enforcement": "notify"})
    db.run("INSERT INTO blocklist(kind,value,enabled,source,created_at) VALUES('keyword','youtube',1,'pack:video',?)", (db.now_iso(),))
    enforcer.invalidate()
    enforcer.check(yt())
    import json
    assert json.loads(blocks()[0]["payload"])["action"] == "notified"


def test_bridge_redirects_instead_of_closing_tab():
    bridge.update({"url": "https://www.youtube.com/watch?v=1", "title": "cats", "domain": "youtube.com"})
    db.run("INSERT INTO blocklist(kind,value,enabled,source,created_at) VALUES('website','youtube.com',1,'manual',?)", (db.now_iso(),))
    enforcer.invalidate()
    enforcer.check(yt())
    url = bridge.take_redirect()
    assert url and "/blocked?site=youtube.com" in url


def test_master_switch_disables_everything():
    db.run("INSERT INTO blocklist(kind,value,enabled,source,created_at) VALUES('website','youtube.com',1,'manual',?)", (db.now_iso(),))
    enforcer.invalidate()
    db.set_settings({"blocking_enabled": False})
    enforcer.check(yt())
    assert not blocks()


def test_never_touches_peersive_itself_or_protected_processes():
    db.run("INSERT INTO blocklist(kind,value,enabled,source,created_at) VALUES('keyword','peersive',1,'manual',?)", (db.now_iso(),))
    db.run("INSERT INTO blocklist(kind,value,enabled,source,created_at) VALUES('app','explorer',1,'manual',?)", (db.now_iso(),))
    enforcer.invalidate()
    enforcer.check(context.build_context("chrome.exe", "Peersive - Overview - Google Chrome"))
    enforcer.check(context.build_context("explorer.exe", "Downloads"))
    assert not blocks()


def test_scheduled_rule_only_blocks_inside_window():
    from server.enforce import schedule_active
    now = datetime.now()
    inside = {"days": [now.weekday()], "start": "00:00", "end": "23:59"}
    outside = {"days": [(now.weekday() + 1) % 7], "start": "00:00", "end": "23:59"}
    assert schedule_active(inside) and not schedule_active(outside)
    import json
    db.run("INSERT INTO blocklist(kind,value,enabled,schedule,source,created_at) VALUES('website','youtube.com',1,?, 'manual',?)", (json.dumps(outside), db.now_iso()))
    enforcer.invalidate()
    enforcer.check(yt())
    assert not blocks()


def test_focus_session_blocks_distracting_categories_and_strict_cannot_end_early():
    focus.start(25, "Deep work", strict=True, block_distracting=True, use_blocklist=False)
    enforcer.check(yt())
    assert len(blocks()) == 1 and focus.blocks == 1
    enforcer.check(context.build_context("code.exe", "a.py - Visual Studio Code"))
    assert len(blocks()) == 1
    with pytest.raises(PermissionError):
        focus.stop()
    focus.stop(force=True)
    assert not focus.active


def test_focus_custom_items_and_completion_and_persistence():
    focus.start(1, "x", block_distracting=False, use_blocklist=False, items=[{"kind": "app", "value": "slack"}])
    enforcer.check(context.build_context("slack.exe", "Slack | #general"))
    assert len(blocks()) == 1
    saved = db.get_setting("focus_state")
    assert saved and saved["blocks"] == 1
    focus.ends = datetime.now()
    assert focus.tick() is not None and not focus.active
    row = db.one("SELECT completed FROM focus_sessions ORDER BY id DESC LIMIT 1")
    assert row["completed"] == 1


def test_hard_limit_blocks_after_cumulative_usage():
    now = datetime.now().replace(microsecond=0)
    db.run("INSERT INTO usage(ts,end_ts,app_exe,app_display,activity,website,category,is_website,duration_sec) VALUES(?,?,?,?,?,?,?,1,?)",
           (now.strftime(db.ISO), now.strftime(db.ISO), "chrome.exe", "Chrome", "", "reddit.com", "Social Media", 3700))
    db.run("INSERT INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('website','reddit.com','day',60,'hard',1,?)", (db.now_iso(),))
    enforcer.refresh_limits()
    assert enforcer.hard_blocked
    enforcer.check(context.build_context("chrome.exe", "r/all - Reddit - Google Chrome"))
    import json
    p = json.loads(blocks()[0]["payload"])
    assert p["source"] == "limit" and p["name"] == "reddit.com"
    st = enforcer.limit_status()[0]
    assert st["blocked"] and st["pct"] > 100


def test_soft_limit_closes_after_continuous_session():
    db.run("INSERT INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('website','youtube.com','day',20,'soft',1,?)", (db.now_iso(),))
    enforcer.refresh_limits()
    enforcer.check(yt())
    assert not blocks()
    lid = enforcer._limits[0]["id"]
    enforcer._sessions[lid]["start"] = time.time() - 21 * 60
    enforcer.check(yt())
    assert len(blocks()) == 1


def test_soft_limit_session_resets_after_leaving():
    db.run("INSERT INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('website','youtube.com','day',20,'soft',1,?)", (db.now_iso(),))
    enforcer.refresh_limits()
    enforcer.check(yt())
    lid = enforcer._limits[0]["id"]
    enforcer._sessions[lid]["seen"] = time.time() - 60
    enforcer.check(context.build_context("code.exe", "a.py - Visual Studio Code"))
    assert lid not in enforcer._sessions


def _record(exe, seconds):
    ctx = context.build_context(exe, "WhatsApp")
    db.run("INSERT INTO usage(ts,end_ts,app_exe,app_display,activity,website,category,is_website,duration_sec) VALUES(?,?,?,?,?,?,?,0,?)",
           (db.now_iso(), db.now_iso(), ctx.app_exe, ctx.app_display, "WhatsApp", "", ctx.category, seconds))


def test_app_key_and_display_are_canonical():
    from server import appnames
    for raw in ("WhatsApp.Root.exe", "whatsapp.root", "WhatsApp.exe", "whatsapp", "WhatsApp"):
        assert appnames.app_key(raw) == "whatsapp"
    assert appnames.pretty("WhatsApp.Root.exe") == "WhatsApp"
    assert appnames.app_key("Microsoft.Photos.exe") == "photos"
    assert appnames.app_key("python3.11") == "python3.11"
    assert appnames.same_app("whatsapp", "Whatsapp.root.exe")
    assert not appnames.same_app("whatsapp", "telegram")
    assert context.build_context("WhatsApp.Root.exe", "WhatsApp").app_display == "WhatsApp"


def test_limit_counts_usage_recorded_under_the_raw_process_name():
    db.run("INSERT INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('app','whatsapp','day',1,'hard',1,?)", (db.now_iso(),))
    _record("WhatsApp.Root.exe", 75)
    db.run("INSERT INTO usage(ts,end_ts,app_exe,app_display,activity,website,category,is_website,duration_sec) VALUES(?,?,?,?,?,?,?,0,?)",
           (db.now_iso(), db.now_iso(), "WhatsApp.Root.exe", "Whatsapp.root", "", "", "Social", 10))
    enforcer.refresh_limits()
    st = enforcer.limit_status()[0]
    assert st["used_sec"] == 85 and st["blocked"] is True


def test_hard_limit_closes_whatsapp_root_once_exceeded():
    db.run("INSERT INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('app','whatsapp','day',1,'hard',1,?)", (db.now_iso(),))
    _record("WhatsApp.Root.exe", 90)
    enforcer.refresh_limits()
    enforcer.check(context.build_context("WhatsApp.Root.exe", "WhatsApp"))
    ev = blocks()
    assert len(ev) == 1 and '"source": "limit"' in ev[0]["payload"]


def test_blocklist_rule_matches_packaged_app_name():
    db.run("INSERT INTO blocklist(kind,value,enabled,source,created_at) VALUES('app','whatsapp',1,'manual',?)", (db.now_iso(),))
    enforcer.invalidate()
    enforcer.check(context.build_context("WhatsApp.Root.exe", "WhatsApp"))
    assert len(blocks()) == 1


def test_migration_relabels_old_history_and_rules():
    _record("WhatsApp.Root.exe", 5)
    db.run("UPDATE usage SET app_display='Whatsapp.root'")
    db.run("INSERT INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES('app','whatsapp.root','day',5,'soft',1,?)", (db.now_iso(),))
    with db.conn() as c:
        db._normalise_app_names(c)
    assert db.one("SELECT app_display d FROM usage")["d"] == "WhatsApp"
    assert db.one("SELECT name n FROM limits")["n"] == "whatsapp"
