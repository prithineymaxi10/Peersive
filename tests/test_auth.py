"""Sign-in and encryption at rest: nothing readable without the password, nothing sensitive in the files, and every way in is guarded."""
import json
import os
import sqlite3
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from conftest import TEST_PASSWORD, TEST_USER

ROOT = Path(__file__).resolve().parent.parent


def raw(data_dir, code: str):
    """Run code in a fresh Python with its own, empty data folder (no account, nothing unlocked)."""
    env = {**os.environ, "PEERSIVE_DATA": str(data_dir), "PEERSIVE_SIMULATE": "1", "PYTHONWARNINGS": "ignore"}
    pre = f"import sys, json; sys.path.insert(0, {str(ROOT)!r})\nfrom server import auth, db, config\n"
    r = subprocess.run([sys.executable, "-c", pre + textwrap.dedent(code)], env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_nothing_is_served_without_signing_in(anon):
    for path in ("/api/state", "/api/usage/summary", "/api/blocklist", "/api/limits", "/api/backup", "/api/export/csv", "/api/ml/status", "/api/events", "/api/stream", "/api/forest", "/api/hydration"):
        r = anon.get(path)
        assert r.status_code == 401, (path, r.status_code)
        assert "error" in r.get_json()
    assert anon.put("/api/settings", json={"theme": "dark"}).status_code == 401
    assert anon.post("/api/focus/start", json={"minutes": 25}).status_code == 401


def test_public_endpoints_leak_nothing_private(anon):
    st = anon.get("/api/auth/status").get_json()
    assert st["configured"] is True and st["signed_in"] is False and st["username"] is None
    assert anon.get("/api/health").get_json()["ok"] is True
    info = anon.get("/api/block-info").get_json()
    assert set(info) == {"message", "image", "hobby", "theme", "accent"}
    assert anon.get("/").status_code == 200


def test_wrong_credentials_get_the_same_vague_answer(anon):
    from server import auth
    a = anon.post("/api/auth/login", json={"username": TEST_USER, "password": "wrong password!"})
    b = anon.post("/api/auth/login", json={"username": "someone-else", "password": TEST_PASSWORD})
    auth._ok()
    assert a.status_code == b.status_code == 401
    assert a.get_json()["error"] == b.get_json()["error"]
    assert "Set-Cookie" not in a.headers


def test_session_cookie_is_httponly_samesite_strict_and_sign_out_ends_it(anon):
    r = anon.post("/api/auth/login", json={"username": TEST_USER, "password": TEST_PASSWORD})
    assert r.status_code == 200 and r.get_json()["username"] == TEST_USER
    cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie
    assert anon.get("/api/state").status_code == 200
    assert anon.post("/api/auth/logout").status_code == 200
    assert anon.get("/api/state").status_code == 401


def test_username_is_matched_ignoring_case_and_spaces(anon):
    r = anon.post("/api/auth/login", json={"username": f"  {TEST_USER.upper()} ", "password": TEST_PASSWORD})
    assert r.status_code == 200


def test_a_page_on_another_site_cannot_act_for_you(client):
    r = client.put("/api/settings", json={"theme": "dark"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    ok = client.put("/api/settings", json={"theme": "auto"}, headers={"Origin": "http://localhost"})
    assert ok.status_code == 200


def test_other_host_names_are_refused(client):
    assert client.get("/api/state", headers={"Host": "evil.example"}).status_code == 403


def test_browser_extension_needs_its_token(anon):
    assert anon.post("/api/ingest/tab", json={"url": "https://x.com"}).status_code == 401
    assert anon.post("/api/ingest/tab", json={"url": "https://x.com"}, headers={"X-Peersive-Token": "nope"}).status_code == 401


def test_repeated_failures_slow_guessing_down(anon):
    from server import auth
    try:
        codes = [anon.post("/api/auth/login", json={"username": TEST_USER, "password": f"bad guess {i}"}).status_code for i in range(7)]
        assert codes[:5] == [401] * 5 and codes[5] == 429
        r = anon.post("/api/auth/login", json={"username": TEST_USER, "password": TEST_PASSWORD})
        assert r.status_code == 429 and r.get_json()["retry_after"] >= 1 and "Retry-After" in r.headers
    finally:
        auth._ok()
    assert anon.post("/api/auth/login", json={"username": TEST_USER, "password": TEST_PASSWORD}).status_code == 200


def test_idle_sessions_expire_but_background_polling_does_not_keep_them_alive(anon):
    from server import auth
    anon.post("/api/auth/login", json={"username": TEST_USER, "password": TEST_PASSWORD})
    tok = anon.get_cookie(auth.COOKIE).value
    saved = dict(auth._idle_cache)
    try:
        auth._idle_cache.update(at=time.time() + 1000, minutes=10)
        auth._sessions[tok]["active"] = time.time() - 11 * 60
        assert anon.get("/api/state").status_code == 401
        anon.post("/api/auth/login", json={"username": TEST_USER, "password": TEST_PASSWORD})
        tok = anon.get_cookie(auth.COOKIE).value
        auth._sessions[tok]["active"] = time.time() - 9 * 60
        assert anon.post("/api/auth/ping").status_code == 200
        assert time.time() - auth._sessions[tok]["active"] < 5
        auth._idle_cache.update(minutes=0)
        auth._sessions[tok]["active"] = time.time() - 99999
        assert anon.get("/api/state").status_code == 200
    finally:
        auth._idle_cache.update(saved)


def test_changing_the_password(client, anon):
    from server import auth
    assert client.post("/api/auth/password", json={"current": "not it", "new": "a brand new passphrase"}).status_code == 401
    auth._ok()
    assert client.post("/api/auth/password", json={"current": TEST_PASSWORD, "new": "short"}).status_code == 400
    assert client.post("/api/auth/password", json={"current": TEST_PASSWORD, "new": "a brand new passphrase"}).status_code == 200
    try:
        assert anon.post("/api/auth/login", json={"username": TEST_USER, "password": TEST_PASSWORD}).status_code == 401
        auth._ok()
        assert anon.post("/api/auth/login", json={"username": TEST_USER, "password": "a brand new passphrase"}).status_code == 200
    finally:
        assert client.post("/api/auth/password", json={"current": "a brand new passphrase", "new": TEST_PASSWORD}).status_code == 200


@pytest.mark.parametrize("pw,ok", [("short", False), ("password", False), ("aaaaaaaaaa", False), ("12345678", False), ("tester123", True), ("correct horse battery", True), ("x" * 300, False)])
def test_password_rules(pw, ok):
    from server import auth
    if ok:
        auth.check_password(pw, "someone")
    else:
        with pytest.raises(auth.AuthError):
            auth.check_password(pw, "someone")


@pytest.mark.parametrize("name,ok", [("ab", False), ("anna", True), ("Anna Lee", True), ("a.b-c_d@e", True), ("  ", False), ("x" * 40, False), ("<script>", False)])
def test_username_rules(name, ok):
    from server import auth
    if ok:
        auth.check_username(name)
    else:
        with pytest.raises(auth.AuthError):
            auth.check_username(name)


def test_strength_meter_goes_up_with_better_passwords():
    from server import auth
    s = [auth.strength(p) for p in ("abc", "abcdefgh", "Abcdefgh12", "Abcdefgh12!xyz", "Tr0ub4dor&3-correct-horse")]
    assert s == sorted(s) and s[0] == 0 and s[-1] == 4


def test_the_account_cannot_be_created_twice(client):
    r = client.post("/api/auth/setup", json={"username": "intruder", "password": "another good passphrase"})
    assert r.status_code == 409


def test_database_file_is_unreadable_and_holds_no_plain_text(client):
    from server import config, db
    secret = "TOPSECRET-journal-line-7f3a9c"
    client.post("/api/notebook", json={"title": "x", "body": secret, "day": time.strftime("%Y-%m-%d"), "mood": 3, "tags": []})
    with db.conn() as c:
        c.execute("INSERT INTO events(ts,kind,payload) VALUES(?,?,?)", (db.now_iso(), "info", secret))
    c = db._connect()
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    c.close()
    path = Path(config.DB_PATH)
    head = path.read_bytes()[:16]
    assert head != b"SQLite format 3\x00" and db.file_kind() == "encrypted"
    for f in config.DATA_DIR.glob("peersive.db*"):
        assert secret.encode() not in f.read_bytes(), f.name
    with pytest.raises(sqlite3.DatabaseError):
        sqlite3.connect(str(path)).execute("select * from usage").fetchall()


def test_wrong_key_cannot_open_the_database(client):
    from sqlcipher3 import dbapi2 as sq
    from server import config
    c = sq.connect(str(config.DB_PATH))
    c.execute("PRAGMA key=\"x'%s'\"" % ("ab" * 32))
    with pytest.raises(sq.DatabaseError):
        c.execute("select count(*) from sqlite_master").fetchone()


def test_auth_file_never_contains_the_password_or_the_key(client):
    from server import auth, config, db
    text = (config.DATA_DIR / "auth.json").read_text()
    assert TEST_PASSWORD not in text and db._key not in text and auth.data_key().hex() not in text
    data = json.loads(text)
    assert set(data) == {"v", "username", "created", "kdf", "password", "recovery"} and data["kdf"]["alg"] == "scrypt"


def test_uploaded_pictures_are_stored_encrypted(client):
    from server import config
    png = b"\x89PNG\r\n\x1a\n" + b"UNIQUE-PIXELS-1234567890" * 10
    r = client.post("/api/trigger-image", data={"image": (__import__("io").BytesIO(png), "me.png")}, content_type="multipart/form-data")
    assert r.status_code == 200
    url = r.get_json()["image"]
    files = list(config.UPLOAD_DIR.iterdir())
    assert files and all(f.name.endswith(".enc") for f in files)
    assert all(b"UNIQUE-PIXELS" not in f.read_bytes() for f in files)
    assert client.get(url).data == png and client.get(url).mimetype == "image/png"
    assert client.delete("/api/trigger-image").status_code == 200
    assert not list(config.UPLOAD_DIR.iterdir())


def test_a_tampered_picture_is_rejected(client):
    from server import auth, config
    auth.save_upload("t.png", b"hello")
    f = config.UPLOAD_DIR / "t.png.enc"
    blob = bytearray(f.read_bytes()); blob[-1] ^= 1; f.write_bytes(bytes(blob))
    assert auth.read_upload("t.png") is None
    f.unlink()


def test_first_run_restart_and_recovery(tmp_path):
    out = raw(tmp_path, """
        from server.app import create_app
        c = create_app().test_client()
        st0 = c.get('/api/auth/status').get_json()
        r = c.post('/api/auth/setup', json={'username': 'Anna', 'password': 'my first passphrase'}).get_json()
        db.init_db()
        code = r['recovery_code']
        c.put('/api/settings', json={'daily_goal_minutes': 321})
        print(json.dumps({'st0': st0, 'code': code, 'signed': r['signed_in'], 'user': r['username'], 'migrated': r['migrated'], 'kind': db.file_kind()}))
    """)
    assert out["st0"]["configured"] is False and out["signed"] and out["user"] == "Anna" and out["migrated"] is False and out["kind"] == "encrypted"
    assert len(out["code"].replace("-", "")) == 24

    out2 = raw(tmp_path, """
        from server.app import create_app
        c = create_app().test_client()
        locked = db.is_unlocked()
        try: db.get_settings(); readable = True
        except db.Locked: readable = False
        bad = c.post('/api/auth/login', json={'username': 'Anna', 'password': 'nope nope nope'}).status_code
        auth._ok()
        ok = c.post('/api/auth/login', json={'username': 'anna', 'password': 'my first passphrase'}).status_code
        db.init_db()
        goal = c.get('/api/state').get_json()['settings']['daily_goal_minutes']
        print(json.dumps({'unlocked_at_start': locked, 'readable': readable, 'bad': bad, 'ok': ok, 'goal': goal}))
    """)
    assert out2 == {"unlocked_at_start": False, "readable": False, "bad": 401, "ok": 200, "goal": 321}

    out3 = raw(tmp_path, f"""
        from server.app import create_app
        c = create_app().test_client()
        wrong = c.post('/api/auth/recover', json={{'recovery_code': 'AAAA-BBBB-CCCC-DDDD-EEEE-FFFF', 'new_password': 'brand new passphrase'}}).status_code
        auth._ok()
        weak = c.post('/api/auth/recover', json={{'recovery_code': {out['code']!r}, 'new_password': 'short'}}).status_code
        good = c.post('/api/auth/recover', json={{'recovery_code': {out['code'].lower().replace('-', ' ')!r}, 'new_password': 'brand new passphrase'}}).status_code
        db.init_db()
        goal = c.get('/api/state').get_json()['settings']['daily_goal_minutes']
        print(json.dumps({{'wrong': wrong, 'weak': weak, 'good': good, 'goal': goal}}))
    """)
    assert out3 == {"wrong": 401, "weak": 400, "good": 200, "goal": 321}
    out4 = raw(tmp_path, """
        auth_ok = None
        try: auth.login('Anna', 'my first passphrase'); auth_ok = True
        except auth.AuthError: auth_ok = False
        auth._ok()
        new_ok = bool(auth.login('Anna', 'brand new passphrase'))
        print(json.dumps({'old': auth_ok, 'new': new_ok}))
    """)
    assert out4 == {"old": False, "new": True}


def test_an_existing_readable_database_is_encrypted_when_the_account_is_made(tmp_path):
    (tmp_path / "uploads").mkdir()
    (tmp_path / "uploads" / "trigger_1.png").write_bytes(b"OLD-PICTURE-BYTES")
    plain = sqlite3.connect(str(tmp_path / "peersive.db"))
    plain.execute("CREATE TABLE usage (id INTEGER PRIMARY KEY, ts TEXT, app_display TEXT, duration_sec INTEGER)")
    plain.execute("INSERT INTO usage(ts, app_display, duration_sec) VALUES('2026-01-01T10:00:00', 'MySecretApp', 600)")
    plain.commit(); plain.close()
    assert (tmp_path / "peersive.db").read_bytes().startswith(b"SQLite format 3")
    out = raw(tmp_path, """
        r = auth.create_account('Old User', 'upgrade passphrase 1')
        row = db.one("SELECT app_display, duration_sec FROM usage")
        files = sorted(p.name for p in config.UPLOAD_DIR.iterdir())
        raw_bytes = b''.join(p.read_bytes() for p in config.DATA_DIR.glob('peersive.db*')) + b''.join(p.read_bytes() for p in config.UPLOAD_DIR.iterdir())
        print(json.dumps({'migrated': r['migrated'], 'kind': db.file_kind(), 'row': [row['app_display'], row['duration_sec']], 'files': files,
                          'leak': b'MySecretApp' in raw_bytes or b'OLD-PICTURE-BYTES' in raw_bytes, 'picture': auth.read_upload('trigger_1.png').decode()}))
    """)
    assert out["migrated"] and out["kind"] == "encrypted" and out["row"] == ["MySecretApp", 600]
    assert out["files"] == ["trigger_1.png.enc"] and out["leak"] is False and out["picture"] == "OLD-PICTURE-BYTES"
    assert not list(tmp_path.glob("peersive.db.new*"))


def test_an_orphaned_encrypted_database_is_set_aside_not_overwritten(tmp_path):
    out = raw(tmp_path, """
        auth.create_account('first', 'first passphrase ok'); db.init_db()
        db.set_settings({'hobby': 'kept'})
        (config.DATA_DIR / 'auth.json').unlink(); auth.reset_for_tests()
        r = auth.create_account('second', 'second passphrase ok'); db.init_db()
        print(json.dumps({'orphans': [p.name for p in config.DATA_DIR.glob('peersive.orphaned-*.db')], 'hobby': db.get_setting('hobby')}))
    """)
    assert len(out["orphans"]) == 1 and out["hobby"] != "kept"


def test_without_the_encryption_library_no_account_is_created(tmp_path, monkeypatch):
    out = raw(tmp_path, """
        db.ENCRYPTION = False
        try: auth.create_account('nolib', 'a fine passphrase'); res = 'created'
        except auth.AuthError as e: res = e.message
        print(json.dumps({'res': res, 'file': (config.DATA_DIR / 'auth.json').exists()}))
    """)
    assert "sqlcipher3" in out["res"] and out["file"] is False
