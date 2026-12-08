"""Ways to bring screen time in from somewhere else: API tokens, the events endpoint, the drop-in inbox folder and phone open/close events."""
from __future__ import annotations

import hashlib
import json
import logging
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from . import categories as cats
from . import config, db

log = logging.getLogger("peersive.connect")

MAX_BATCH = 500
MAX_SECONDS = 12 * 3600
MAX_OPEN_SECONDS = 3 * 3600
MIN_SECONDS = 1


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_token(name: str) -> dict:
    """Make a token for a phone, script or plugin. The token itself is shown once; only its hash is stored."""
    name = (name or "").strip()[:40] or "My device"
    token = "pv_" + secrets.token_urlsafe(30)
    tid = db.run("INSERT INTO api_tokens(name, token_hash, prefix, created_at) VALUES(?,?,?,?)", (name, _hash(token), token[:7], db.now_iso()))
    return {"id": tid, "name": name, "token": token, "prefix": token[:7]}


def list_tokens() -> list[dict]:
    return db.rows("SELECT id, name, prefix, created_at, last_used, uses FROM api_tokens ORDER BY id DESC")


def revoke_token(tid: int) -> bool:
    return db.run("DELETE FROM api_tokens WHERE id=?", (tid,)) > 0


def verify_token(token: str | None) -> dict | None:
    if not token or not token.startswith("pv_") or len(token) > 120:
        return None
    row = db.one("SELECT id, name FROM api_tokens WHERE token_hash=?", (_hash(token),))
    if row:
        db.run("UPDATE api_tokens SET last_used=?, uses=uses+1 WHERE id=?", (db.now_iso(), row["id"]))
    return row


def _parse_ts(v) -> datetime | None:
    if v in (None, ""):
        return None
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v / 1000 if v > 1e11 else v)
        s = str(v).strip().replace("Z", "+00:00")
        d = datetime.fromisoformat(s)
        return d.astimezone().replace(tzinfo=None) if d.tzinfo else d
    except (ValueError, OSError, OverflowError):
        return None


def _text(v, n: int) -> str:
    return str(v or "").replace("\x00", "").strip()[:n]


def _normalise(ev: dict, now: datetime) -> tuple[dict | None, str]:
    """One incoming event -> a clean row (or the reason it was refused)."""
    app = _text(ev.get("app") or ev.get("app_name"), 80)
    site = _text(ev.get("website") or ev.get("site"), 120)
    if site:
        site = cats.normalize_domain(site) if cats.looks_like_domain(site) else site.lower()
    if not app and not site:
        return None, "needs an app or a website"
    dur = ev.get("duration_sec", ev.get("duration"))
    start, end = _parse_ts(ev.get("ts") or ev.get("start")), _parse_ts(ev.get("end"))
    if dur is None and start and end:
        dur = (end - start).total_seconds()
    try:
        dur = int(round(float(dur)))
    except (TypeError, ValueError):
        return None, "needs duration_sec (or start and end)"
    if dur < MIN_SECONDS:
        return None, "duration is too short"
    dur = min(dur, MAX_SECONDS)
    if start is None:
        start = (end or now) - timedelta(seconds=dur)
    if start > now + timedelta(minutes=5):
        return None, "starts in the future"
    if start < now - timedelta(days=400):
        return None, "older than 400 days"
    exe = _text(ev.get("exe") or app, 80)
    category = _text(ev.get("category"), 60) or cats.category_for(app, exe, site)
    return {"start": start.replace(microsecond=0), "dur": dur, "app": app or site, "exe": exe, "site": site, "category": category,
            "activity": _text(ev.get("title") or ev.get("activity"), 300) or (app or site), "device": _text(ev.get("device"), 40),
            "uid": _text(ev.get("id") or ev.get("uid"), 80)}, ""


def record_events(events: list, source: str, device: str = "") -> dict:
    """Store events as usage rows."""
    now = datetime.now()
    added = seconds = 0
    problems: list[dict] = []
    inserted: list[dict] = []
    for i, ev in enumerate(events[:MAX_BATCH]):
        if not isinstance(ev, dict):
            problems.append({"index": i, "error": "not an object"})
            continue
        row, why = _normalise(ev, now)
        if not row:
            problems.append({"index": i, "error": why})
            continue
        dev = row["device"] or device
        start, left, part = row["start"], row["dur"], 0
        with db.conn() as c:
            while left > 0:
                room = max(1, int((start.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1) - start).total_seconds()))
                d = min(left, room)
                ext = f"{source}:{row['uid']}#{part}" if row["uid"] else None
                if ext and c.execute("SELECT 1 FROM usage WHERE ext_id=?", (ext,)).fetchone():
                    problems.append({"index": i, "error": "already stored", "duplicate": True})
                    break
                stop = start + timedelta(seconds=d)
                c.execute("INSERT INTO usage(ts,end_ts,app_exe,app_display,activity,website,category,is_website,duration_sec,source,device,ext_id) "
                          "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                          (start.strftime(db.ISO), stop.strftime(db.ISO), row["exe"], row["app"], row["activity"], row["site"], row["category"],
                           1 if row["site"] else 0, d, source, dev, ext))
                added += 1
                seconds += d
                start, left, part = stop, left - d, part + 1
        inserted.append({**row, "device": dev, "source": source})
    if inserted:
        try:
            from . import plugin_host
            for r in inserted:
                plugin_host.emit("usage", {"app": r["app"], "website": r["site"], "category": r["category"], "seconds": r["dur"], "device": r["device"], "source": source})
        except Exception:  # pragma: no cover - a broken plugin must never break ingestion
            log.exception("usage hook failed")
    return {"added": added, "seconds": seconds, "rejected": problems[:20], "rejected_count": len(problems)}


def handle_open_close(ev: dict, source: str, device: str) -> dict | None:
    """Phone automations (Tasker, Shortcuts) can only say "this app opened" or "screen turned off". Turn those into durations.

    {"event":"open","app":"Instagram"} starts a session; the next open, a "close" or "screen_off" ends it. An open that is never
    closed counts for at most three hours, so a forgotten phone does not invent a day of screen time."""
    kind = str(ev.get("event") or "").lower()
    if kind not in ("open", "close", "screen_off", "lock"):
        return None
    dev = _text(ev.get("device"), 40) or device or "Phone"
    state = db.get_setting("device_open") or {}
    cur = state.get(dev)
    now = datetime.now()
    out = {"added": 0, "seconds": 0, "rejected": [], "rejected_count": 0}
    if cur:
        began = _parse_ts(cur.get("ts")) or now
        secs = min(int((now - began).total_seconds()), MAX_OPEN_SECONDS)
        if secs >= 2:
            out = record_events([{"app": cur["app"], "duration_sec": secs, "ts": began.isoformat(), "device": dev}], source, dev)
        state.pop(dev, None)
    if kind == "open" and _text(ev.get("app"), 80):
        state[dev] = {"app": _text(ev.get("app"), 80), "ts": now.isoformat(timespec="seconds")}
    db.set_settings({"device_open": state})
    return out


def ingest(payload: dict, token_row: dict) -> dict:
    """The body of POST /api/ingest/events: one event, or {"events": [...]} with optional shared "device"."""
    source = f"api:{token_row['name']}"[:60]
    device = _text(payload.get("device"), 40)
    if isinstance(payload.get("events"), list):
        events = payload["events"]
        live = [e for e in events if isinstance(e, dict) and str(e.get("event") or "").lower() in ("open", "close", "screen_off", "lock")]
        rest = [e for e in events if e not in live]
        total = record_events(rest, source, device) if rest else {"added": 0, "seconds": 0, "rejected": [], "rejected_count": 0}
        for e in live:
            r = handle_open_close(e, source, device) or {}
            total["added"] += r.get("added", 0)
            total["seconds"] += r.get("seconds", 0)
        return total
    r = handle_open_close(payload, source, device)
    return r if r is not None else record_events([payload], source, device)


def inbox_dir() -> Path:
    d = config.DATA_DIR / "inbox"
    d.mkdir(parents=True, exist_ok=True)
    return d


def import_inbox() -> dict:
    """Read every *.jsonl file in the inbox (one JSON event per line), store the good lines, then move the file to inbox/done."""
    folder = inbox_dir()
    done = folder / "done"
    summary = {"files": 0, "added": 0, "rejected": 0}
    for f in sorted(folder.glob("*.jsonl")):
        if f.stat().st_mtime > datetime.now().timestamp() - 2:
            continue
        events, bad = [], 0
        try:
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict):
                        events.append(obj)
                    else:
                        bad += 1
                except ValueError:
                    bad += 1
        except OSError:
            continue
        res = record_events(events, f"inbox:{f.stem}"[:60]) if events else {"added": 0, "rejected_count": 0}
        done.mkdir(exist_ok=True)
        try:
            f.replace(done / f"{f.stem}-{datetime.now():%Y%m%d%H%M%S}.jsonl")
        except OSError:
            continue
        summary["files"] += 1
        summary["added"] += res["added"]
        summary["rejected"] += res.get("rejected_count", 0) + bad
    return summary
