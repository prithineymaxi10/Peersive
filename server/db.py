"""SQLite storage: schema, connection helper and the settings store."""
from __future__ import annotations

import json
import os
import secrets
import threading
from contextlib import contextmanager
from datetime import datetime

from . import config

try:
    from sqlcipher3 import dbapi2 as sqlite3
    ENCRYPTION = True
except ImportError:
    import sqlite3
    ENCRYPTION = False

ISO = "%Y-%m-%dT%H:%M:%S"

SCHEMA = """
CREATE TABLE IF NOT EXISTS usage (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT NOT NULL,          -- segment start (local time, ISO)
    end_ts       TEXT,
    app_exe      TEXT,
    app_display  TEXT,
    activity     TEXT,
    website      TEXT,
    category     TEXT,
    is_website   INTEGER DEFAULT 0,
    duration_sec INTEGER NOT NULL,
    source       TEXT DEFAULT 'tracker', -- tracker | manual | demo | api:<name> | inbox:<file> | plugin:<name>
    device       TEXT DEFAULT '',        -- '' = this computer; otherwise the phone or machine that reported it
    ext_id       TEXT                    -- sender's own id, so a retried event is stored once
);
CREATE INDEX IF NOT EXISTS idx_usage_ts   ON usage(ts);
CREATE INDEX IF NOT EXISTS idx_usage_app  ON usage(app_display);
CREATE INDEX IF NOT EXISTS idx_usage_web  ON usage(website);

CREATE TABLE IF NOT EXISTS api_tokens (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,         -- the token itself is never stored
    prefix     TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_used  TEXT,
    uses       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS blocklist (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kind       TEXT NOT NULL,            -- app | website | keyword
    value      TEXT NOT NULL,
    enabled    INTEGER NOT NULL DEFAULT 1,
    schedule   TEXT,                     -- JSON {"days":[0-6],"start":"09:00","end":"17:00"} or NULL = always
    source     TEXT NOT NULL DEFAULT 'manual',   -- manual | pack:<name>
    created_at TEXT NOT NULL,
    UNIQUE(kind, value)
);

CREATE TABLE IF NOT EXISTS limits (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    kind          TEXT NOT NULL,         -- app | website | category
    name          TEXT NOT NULL,
    period        TEXT NOT NULL,         -- day | week | month
    limit_minutes INTEGER NOT NULL,
    block_mode    TEXT NOT NULL DEFAULT 'soft',  -- soft = per session, hard = per period total
    enabled       INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL,
    UNIQUE(kind, name, period)
);

CREATE TABLE IF NOT EXISTS goals (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    period         TEXT NOT NULL,        -- day | week | month
    title          TEXT NOT NULL,
    metric         TEXT NOT NULL DEFAULT 'screen_time',   -- screen_time | productive | distracting | focus
    direction      TEXT NOT NULL DEFAULT 'max',           -- max = stay under, min = reach at least
    target_minutes INTEGER NOT NULL,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL,
    kind    TEXT NOT NULL,               -- block | limit | focus_start | focus_end | idle | break | info
    payload TEXT,
    source  TEXT DEFAULT 'live'
);
CREATE INDEX IF NOT EXISTS idx_events_ts   ON events(ts);
CREATE INDEX IF NOT EXISTS idx_events_kind ON events(kind);

CREATE TABLE IF NOT EXISTS custom_categories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE,
    category   TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS journal (
    day        TEXT PRIMARY KEY,
    text       TEXT NOT NULL DEFAULT '',
    mood       INTEGER,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS journal_entries (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    day        TEXT NOT NULL,            -- the day the page belongs to (YYYY-MM-DD)
    title      TEXT NOT NULL DEFAULT '',
    body       TEXT NOT NULL DEFAULT '',
    mood       INTEGER,                  -- 1..5
    tags       TEXT NOT NULL DEFAULT '[]',
    pinned     INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    source     TEXT NOT NULL DEFAULT 'live'
);
CREATE INDEX IF NOT EXISTS idx_journal_day ON journal_entries(day);

CREATE TABLE IF NOT EXISTS water (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    ts     TEXT NOT NULL,
    ml     INTEGER NOT NULL,
    source TEXT DEFAULT 'manual'          -- manual | demo
);
CREATE INDEX IF NOT EXISTS idx_water_ts ON water(ts);

-- things done for wellbeing besides drinking water: a break, a breathing session, eye rest, a stretch, a walk, a mood or sleep note
CREATE TABLE IF NOT EXISTS wellbeing_log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL,
    kind    TEXT NOT NULL,               -- break | breathe | eyes | stretch | walk | mood | sleep
    seconds INTEGER NOT NULL DEFAULT 0,
    value   REAL,                        -- mood 1..5, sleep hours
    note    TEXT NOT NULL DEFAULT '',
    source  TEXT NOT NULL DEFAULT 'live' -- live | demo
);
CREATE INDEX IF NOT EXISTS idx_wb_ts ON wellbeing_log(ts);

CREATE TABLE IF NOT EXISTS goal_wins (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    goal_id    INTEGER NOT NULL,
    period_key TEXT NOT NULL,
    ts         TEXT NOT NULL,
    source     TEXT DEFAULT 'live',
    UNIQUE(goal_id, period_key)
);

CREATE TABLE IF NOT EXISTS idle_periods (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    start_ts     TEXT NOT NULL,
    end_ts       TEXT NOT NULL,
    duration_sec INTEGER NOT NULL,
    during_focus INTEGER NOT NULL DEFAULT 0,
    source       TEXT NOT NULL DEFAULT 'live'          -- live | demo
);
CREATE INDEX IF NOT EXISTS idx_idle_start ON idle_periods(start_ts);

CREATE TABLE IF NOT EXISTS daily_seen (
    day TEXT PRIMARY KEY,                 -- a day on which the daily quote / story was opened
    ts  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS wisdom_saved (
    kind    TEXT NOT NULL,                -- quote | story
    item_id INTEGER NOT NULL,
    ts      TEXT NOT NULL,
    PRIMARY KEY (kind, item_id)
);

CREATE TABLE IF NOT EXISTS wisdom_feedback (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL,
    kind    TEXT NOT NULL,            -- quote | story
    item_id INTEGER NOT NULL,
    theme   TEXT NOT NULL,
    reward  REAL NOT NULL,            -- 1 saved, 0 skipped, 0.25 shown and ignored
    source  TEXT NOT NULL DEFAULT 'live'
);

CREATE TABLE IF NOT EXISTS quest_days (
    day TEXT PRIMARY KEY,                 -- a day on which every daily quest was completed
    ts  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS unlocks (
    key TEXT PRIMARY KEY,
    ts  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS focus_sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    start_ts    TEXT NOT NULL,
    end_ts      TEXT,
    planned_min INTEGER NOT NULL,
    actual_sec  INTEGER NOT NULL DEFAULT 0,
    completed   INTEGER NOT NULL DEFAULT 0,
    blocks      INTEGER NOT NULL DEFAULT 0,
    label       TEXT DEFAULT '',
    source      TEXT DEFAULT 'live'
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

DEFAULT_CLASSES = {
    "productive": [
        "Productivity", "Technology & Development", "Education", "Business",
        "Books & Reference", "Design & Creativity",
    ],
    "distracting": [
        "Social Media", "Games", "Entertainment", "E-Commerce & Shopping",
        "News & Media", "Food & Delivery", "Sports",
    ],
}

DEFAULT_SETTINGS = {
    "plugins_enabled": False,
    "device_open": {},
    "theme": "auto",
    "accent": "ultramarine",
    "daily_goal_minutes": 480,
    "enforcement": "close",
    "blocking_enabled": True,
    "tracking_enabled": True,
    "idle_detection": True,
    "idle_pause_minutes": 5,
    "ml_enabled": True,
    "auto_lock_minutes": 60,
    "idle_alerts": True,
    "idle_notify_minutes": 10,
    "break_interval_minutes": 60,
    "smart_breaks": True,
    "eye_reminders": True,
    "desktop_notifications": True,
    "notify_style": "popup",
    "daily_popup": True,
    "store_titles": True,
    "trigger_message": "Pause. Is this what you meant to be doing?",
    "trigger_image": "",
    "hobby": "take a short walk",
    "category_classes": None,
    "onboarded": False,
    "bridge_token": "",
    "focus_state": None,
    "block_grace_seconds": 5,
    "hydration_goal_ml": 2500,
    "hydration_glass_ml": 250,
    "hydration_reminders": True,
    "hydration_interval_minutes": 90,
    "hydration_start_hour": 7,
    "hydration_end_hour": 22,
    "display_name": "",
    "day_start_hour": 6,
    "day_end_hour": 23,
    "focus_areas": [],
}

_local = threading.local()
_init_lock = threading.Lock()
_initialised = False


class Locked(RuntimeError):
    """The database key is not in memory: nobody has signed in since Peersive started."""


_key: str | None = None


def set_key(hex_key: str) -> None:
    global _key, _settings_cache
    _key = hex_key
    _settings_cache = None


def clear_key() -> None:
    global _key, _settings_cache
    _key = None
    _settings_cache = None


def is_unlocked() -> bool:
    return _key is not None


def _connect() -> sqlite3.Connection:
    if _key is None:
        raise Locked("Sign in to open your data")
    conn = sqlite3.connect(str(config.DB_PATH), timeout=15, check_same_thread=False)
    conn.execute(f"PRAGMA key=\"x'{_key}'\"")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def conn():
    """Short-lived connection that commits on success and always closes."""
    c = _connect()
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def _normalise_app_names(c) -> None:
    """Re-label history recorded under raw process names ("Whatsapp.root") with the canonical display name
    ("WhatsApp"), and store app limits / rules under the canonical key. Idempotent and cheap."""
    from . import appnames
    for r in c.execute("SELECT DISTINCT app_exe, app_display FROM usage WHERE app_exe IS NOT NULL AND app_exe<>''").fetchall():
        exe, shown = r["app_exe"], r["app_display"] or ""
        if appnames.app_key(exe) in ("applicationframehost",):
            continue
        want = appnames.pretty(exe)
        if shown != want and appnames.same_app(shown, exe):
            c.execute("UPDATE usage SET app_display=? WHERE app_exe=? AND app_display=?", (want, exe, shown))
    for table, col in (("limits", "name"), ("blocklist", "value")):
        for r in c.execute(f"SELECT id, {col} v, kind FROM {table} WHERE kind='app'").fetchall():
            key = appnames.app_key(r["v"])
            if key and key != r["v"]:
                try:
                    c.execute(f"UPDATE {table} SET {col}=? WHERE id=?", (key, r["id"]))
                except sqlite3.IntegrityError:
                    pass


def _migrate(c) -> None:
    """Carry old one-page-per-day journal rows over to the notebook table (once)."""
    _normalise_app_names(c)
    have = {r["name"] for r in c.execute("PRAGMA table_info(usage)").fetchall()}
    for col, ddl in (("device", "TEXT DEFAULT ''"), ("ext_id", "TEXT")):
        if col not in have:
            c.execute(f"ALTER TABLE usage ADD COLUMN {col} {ddl}")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_usage_ext ON usage(ext_id) WHERE ext_id IS NOT NULL")
    if not any(r["name"] == "source" for r in c.execute("PRAGMA table_info(wisdom_feedback)").fetchall()):
        c.execute("ALTER TABLE wisdom_feedback ADD COLUMN source TEXT NOT NULL DEFAULT 'live'")
    old = c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='journal'").fetchone()
    if old and not c.execute("SELECT 1 FROM journal_entries LIMIT 1").fetchone():
        for r in c.execute("SELECT day, text, mood, updated_at FROM journal").fetchall():
            c.execute("INSERT INTO journal_entries(day,title,body,mood,tags,pinned,created_at,updated_at) VALUES(?,?,?,?,?,0,?,?)",
                      (r["day"], "", r["text"], r["mood"], "[]", r["updated_at"], r["updated_at"]))


SQLITE_MAGIC = b"SQLite format 3\x00"


def file_kind(path=None) -> str:
    """'missing' | 'plain' (an old, readable database) | 'encrypted' (anything else: SQLCipher files have no readable header)."""
    path = path or config.DB_PATH
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except FileNotFoundError:
        return "missing"
    if not head:
        return "missing"
    return "plain" if head == SQLITE_MAGIC else "encrypted"


def shred(path) -> None:
    """Overwrite a file with zeros before deleting it, so an old readable copy does not linger."""
    try:
        size = os.path.getsize(path)
        with open(path, "r+b") as f:
            f.write(b"\x00" * size); f.flush(); os.fsync(f.fileno())
    except OSError:
        pass
    try:
        os.remove(path)
    except OSError:
        pass


def encrypt_plain_database(hex_key: str) -> bool:
    """Turn an old readable peersive.db into an encrypted one with the given key."""
    if file_kind() != "plain":
        return False
    src, dst = str(config.DB_PATH), str(config.DB_PATH) + ".new"
    for ext in ("", "-wal", "-shm", "-journal"):
        if os.path.exists(dst + ext):
            os.remove(dst + ext)
    c = sqlite3.connect(src)
    try:
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        c.execute("ATTACH DATABASE ? AS enc KEY \"x'%s'\"" % hex_key, (dst,))
        c.execute("SELECT sqlcipher_export('enc')")
        c.execute("DETACH DATABASE enc")
        c.commit()
    finally:
        c.close()
    for ext in ("-wal", "-shm", "-journal"):
        shred(src + ext)
    shred(src)
    os.replace(dst, src)
    return True


def init_db() -> None:
    global _initialised
    with _init_lock:
        config.ensure_dirs()
        with conn() as c:
            c.executescript(SCHEMA)
            _migrate(c)
        if not get_setting("bridge_token"):
            set_settings({"bridge_token": secrets.token_urlsafe(18)})
        _initialised = True


def now_iso() -> str:
    return datetime.now().strftime(ISO)


_settings_cache: dict | None = None
_settings_lock = threading.Lock()


def _load_settings() -> dict:
    global _settings_cache
    with _settings_lock:
        if _settings_cache is None:
            data = dict(DEFAULT_SETTINGS)
            with conn() as c:
                for row in c.execute("SELECT key, value FROM settings"):
                    try:
                        data[row["key"]] = json.loads(row["value"])
                    except Exception:
                        pass
            if not data.get("category_classes"):
                data["category_classes"] = {k: list(v) for k, v in DEFAULT_CLASSES.items()}
            _settings_cache = data
        return _settings_cache


def get_settings() -> dict:
    return dict(_load_settings())


def get_setting(key: str, default=None):
    return _load_settings().get(key, default)


def set_settings(values: dict) -> dict:
    allowed = set(DEFAULT_SETTINGS)
    clean = {k: v for k, v in values.items() if k in allowed}
    if not clean:
        return get_settings()
    with conn() as c:
        for k, v in clean.items():
            c.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (k, json.dumps(v)),
            )
    cache = _load_settings()
    with _settings_lock:
        cache.update(clean)
    return get_settings()


def category_class(category: str) -> str:
    """productive | neutral | distracting"""
    classes = get_setting("category_classes") or DEFAULT_CLASSES
    if category in classes.get("productive", []):
        return "productive"
    if category in classes.get("distracting", []):
        return "distracting"
    return "neutral"


def log_event(kind: str, payload: dict | None = None, ts: str | None = None, source: str = "live") -> int:
    with conn() as c:
        cur = c.execute(
            "INSERT INTO events(ts, kind, payload, source) VALUES(?,?,?,?)",
            (ts or now_iso(), kind, json.dumps(payload or {}), source),
        )
        eid = cur.lastrowid
    if source == "live":
        try:
            from . import plugin_host
            plugin_host.emit(kind, payload or {})
        except Exception:  # pragma: no cover
            pass
    return eid


def rows(sql: str, params: tuple | list = ()) -> list[dict]:
    with conn() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]


def one(sql: str, params: tuple | list = ()) -> dict | None:
    with conn() as c:
        r = c.execute(sql, params).fetchone()
        return dict(r) if r else None


def run(sql: str, params: tuple | list = ()) -> int:
    with conn() as c:
        return c.execute(sql, params).lastrowid
