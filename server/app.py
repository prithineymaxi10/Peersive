"""Flask application: static UI + JSON API + live stream."""
from __future__ import annotations

import os
import csv
import io
import json
import queue
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, Response, abort, jsonify, request, send_from_directory, stream_with_context
from werkzeug.utils import secure_filename

from . import auth, idle, ml, wisdom, analytics, appnames, breaks, config, connect, db, demo, forest, hydration, notifier, osdep, packs, plugin_host, reports, timemachine, validate, wellbeing
from . import categories as cats
from .enforce import enforcer, period_start, schedule_active, schedule_next
from .focus import focus
from .state import bridge, bus
from .tracker import tracker

QUIET_PATHS = ("/api/ingest", "/api/auth", "/api/stream", "/api/popup", "/api/notify-test", "/api/data-location")
ACCENTS = {"ultramarine", "teal", "violet", "rose", "graphite"}
BACKUP_TABLES = ["usage", "blocklist", "limits", "goals", "events", "custom_categories", "journal_entries", "focus_sessions", "water", "goal_wins", "unlocks", "quest_days"]


def err(message: str, code: int = 400):
    return jsonify({"error": message}), code


def body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def parse_day(s: str | None, default: date | None = None) -> date:
    try:
        return date.fromisoformat(s) if s else (default or date.today())
    except ValueError:
        return default or date.today()


def create_app() -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024
    app.json.sort_keys = False

    allowed_hosts = {"127.0.0.1", "localhost", "[::1]", "::1"}

    def hostname() -> str:
        h = request.host
        return h[: h.index("]") + 1] if h.startswith("[") else h.rsplit(":", 1)[0]

    PUBLIC = {"/api/auth/status", "/api/auth/setup", "/api/auth/login", "/api/auth/recover", "/api/health", "/api/block-info"}

    @app.before_request
    def guard():
        if config.HOST in ("127.0.0.1", "localhost", "::1") and hostname() not in allowed_hosts:
            abort(403)
        path = request.path
        if not path.startswith("/api/"):
            return None
        if path in ("/api/ingest/tab", "/api/ingest/events"):
            if request.method != "OPTIONS" and not db.is_unlocked():
                return err("Peersive is locked. Sign in first.", 423)
            return None
        origin = request.headers.get("Origin")
        if origin and request.method not in ("GET", "HEAD", "OPTIONS") and urlparse(origin).netloc != request.host:
            abort(403)
        if path in PUBLIC:
            return None
        s = auth.session(request.cookies.get(auth.COOKIE), touch=request.method != "GET" or path == "/api/auth/ping")
        if not s:
            return err("Sign in to continue.", 401)
        request.environ["peersive.user"] = s["username"]
        return None

    @app.after_request
    def headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/api/ingest"):
            resp.headers["Access-Control-Allow-Origin"] = "*"
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Peersive-Token, Authorization"
        if request.path.startswith("/api/") and request.path != "/api/stream":
            resp.headers["Cache-Control"] = "no-store"
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and resp.status_code < 400 and request.path.startswith("/api/") and not request.path.startswith(QUIET_PATHS):
            bus.publish({"type": "data", "path": request.path, "ts": time.time()})
        return resp

    @app.errorhandler(404)
    def not_found(_e):
        if request.path.startswith("/api/"):
            return err("Not found", 404)
        return Response("Not found", 404)

    @app.errorhandler(db.Locked)
    def locked(_e):
        return err("Sign in to continue.", 401)

    @app.errorhandler(auth.AuthError)
    def auth_failed(e):
        resp = jsonify({"error": e.message, **({"retry_after": e.retry_after} if e.retry_after else {})})
        if e.retry_after:
            resp.headers["Retry-After"] = str(e.retry_after)
        return resp, e.status

    def with_cookie(payload: dict, token: str | None):
        resp = jsonify(payload)
        if token:
            resp.set_cookie(auth.COOKIE, token, httponly=True, samesite="Strict", path="/")
        else:
            resp.delete_cookie(auth.COOKIE, path="/")
        return resp

    @app.get("/api/health")
    def health():
        """Liveness check (public); also says if the data is locked."""
        return jsonify({"ok": True, "version": config.VERSION})

    @app.get("/api/auth/status")
    def auth_status():
        """Whether an account exists, whether this session is signed in, and the sign-in settings."""
        return jsonify(auth.status(request.cookies.get(auth.COOKIE)))

    @app.post("/api/auth/setup")
    def auth_setup():
        """Create the one account on first run; returns the recovery key once."""
        d = body()
        made = auth.create_account(str(d.get("username") or ""), str(d.get("password") or ""))
        tok = auth.new_session(made["username"])
        return with_cookie({**auth.status(tok), "recovery_code": made["recovery_code"], "migrated": made["migrated"]}, tok)

    @app.post("/api/auth/login")
    def auth_login():
        """Sign in with username and password (rate limited); sets the session cookie."""
        d = body()
        tok, st = auth.login(str(d.get("username") or ""), str(d.get("password") or ""))
        return with_cookie(st, tok)

    @app.post("/api/auth/recover")
    def auth_recover():
        """Sign in with the recovery key and set a new password."""
        d = body()
        tok, st = auth.recover(str(d.get("recovery_code") or ""), str(d.get("new_password") or ""))
        return with_cookie(st, tok)

    @app.post("/api/auth/logout")
    def auth_logout():
        """Sign out and forget the session."""
        auth.end_session(request.cookies.get(auth.COOKIE))
        return with_cookie({"ok": True}, None)

    @app.post("/api/auth/ping")
    def auth_ping():
        """Keep the session alive while the interface is open."""
        return jsonify({"ok": True})

    @app.post("/api/auth/password")
    def auth_password():
        """Change the password; re-wraps the data key, the data itself is not re-encrypted."""
        d = body()
        auth.change_password(str(d.get("current") or ""), str(d.get("new") or ""))
        return jsonify({"ok": True})

    @app.post("/api/auth/recovery-key")
    def auth_recovery_key():
        """Make a new recovery key (the old one stops working)."""
        d = body()
        return jsonify({"recovery_code": auth.new_recovery_key(str(d.get("password") or ""))})

    @app.get("/")
    def index():
        return send_from_directory(config.WEB_DIR, "index.html")

    @app.get("/blocked")
    def blocked_page():
        return send_from_directory(config.WEB_DIR, "blocked.html")

    @app.get("/uploads/<path:name>")
    def uploads(name):
        name = secure_filename(name)
        data = auth.read_upload(name)
        if data is None:
            abort(404)
        import mimetypes
        resp = Response(data, mimetype=mimetypes.guess_type(name)[0] or "application/octet-stream")
        resp.headers["Cache-Control"] = "private, max-age=300"
        return resp

    @app.get("/<path:p>")
    def static_files(p):
        if p.startswith("api/"):
            abort(404)
        resp = send_from_directory(config.WEB_DIR, p)
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.get("/api/state")
    def state():
        """Live state: version, capabilities, settings, what is being tracked now."""
        return jsonify({
            "version": config.VERSION,
            "capabilities": osdep.capabilities(),
            "settings": db.get_settings(),
            "live": tracker.live(),
            "has_demo": demo.has_demo(),
            "categories": cats.all_categories(),
            "bridge": {"connected": bridge.connected()},
            "today": date.today().isoformat(),
        })

    @app.post("/api/control")
    def control():
        """Pause, resume or flush tracking, or switch protection on or off."""
        action = body().get("action")
        if action == "pause":
            tracker.pause()
        elif action == "resume":
            tracker.resume()
        elif action == "flush":
            tracker.flush()
        elif action in ("protect_on", "protect_off"):
            db.set_settings({"blocking_enabled": action == "protect_on"})
        else:
            return err("Unknown action")
        return jsonify({"ok": True, "live": tracker.live(), "settings": db.get_settings()})

    @app.get("/api/dashboard")
    def dashboard():
        """Overview numbers for a day or range."""
        return jsonify(analytics.dashboard(request.args.get("period", "day"), parse_day(request.args.get("date"))))

    @app.get("/api/timeline")
    def timeline():
        """Session timeline for a day."""
        day = parse_day(request.args.get("date"))
        out = analytics.day_timeline(day)
        out["idle"] = idle.day_periods(day)
        return jsonify(out)

    @app.get("/api/idle")
    def idle_info():
        """Idle detection status."""
        try:
            n = int(request.args.get("days", 14))
        except ValueError:
            n = 14
        return jsonify(idle.summary(n))

    @app.post("/api/idle/test")
    def idle_test():
        """Show the 'away' and 'welcome back' notifications so you can see what to expect."""
        s = db.get_settings()
        idle.monitor._tell("Looks like you're away", f"No keyboard or mouse activity for {max(1, int(s.get('idle_pause_minutes') or 5))} min. Tracking is paused until you're back.", tone="info", settings=s)
        idle.monitor._tell("Welcome back, you were away 12 min", idle.welcome_line(12 * 60), tone="good", settings=s)
        return jsonify({"ok": True, "simulated": osdep.SIMULATE})

    @app.post("/api/debug/idle")
    def debug_idle():
        """Simulation only: pretend there has been no input for N seconds (0 ends it)."""
        if not osdep.SIMULATE:
            return err("Only available in simulation mode", 403)
        try:
            osdep.sim_idle(float((request.get_json(silent=True) or {}).get("seconds", 0)))
        except (TypeError, ValueError):
            return err("seconds must be a number")
        return jsonify({"ok": True})

    @app.get("/api/insights")
    def insights():
        """The weekly review and highlights."""
        return jsonify({"insights": analytics.insights(request.args.get("period", "week"), parse_day(request.args.get("date"))),
                        "streak": analytics.streaks()})

    @app.post("/api/notify/test")
    def notify_test():
        """Send a sample 'blocked' notification so you can see exactly what you'll get, and whether popups work here."""
        s = db.get_settings()
        st = notifier.status() if not osdep.SIMULATE or os.environ.get("PEERSIVE_POPUP_TEST") else {"popup": False, "reason": "demo mode never shows real popups", "style": notifier.style()}
        how = notifier.notify("Blocked: instagram.com", s.get("trigger_message") or "Back to what matters.", tone="block",
                              sub=f"Try instead: {s['hobby']}" if s.get("hobby") else "", image=s.get("trigger_image", ""), seconds=5)
        return jsonify({"ok": True, "popup": st["popup"], "reason": st["reason"], "style": st["style"], "shown": how, "simulated": osdep.SIMULATE})

    @app.get("/api/daily")
    def daily_get():
        """Today's quote or story, chosen from how the week is going."""
        return jsonify(wisdom.today())

    @app.post("/api/daily/seen")
    def daily_seen():
        """Record that an item was shown."""
        return jsonify({"ok": True, **wisdom.mark_seen()})

    @app.post("/api/daily/save")
    def daily_save():
        """Save or unsave a quote or story."""
        d = request.get_json(silent=True) or {}
        try:
            ok = wisdom.set_saved(str(d.get("kind")), int(d.get("id")), bool(d.get("saved", True)))
        except (TypeError, ValueError):
            ok = False
        return jsonify({"ok": True}) if ok else err("Unknown item")

    @app.get("/api/daily/library")
    def daily_library():
        """Saved and seen quotes and stories."""
        a = request.args
        kind = "story" if a.get("kind") == "story" else "quote"
        return jsonify(wisdom.library(kind, a.get("theme", ""), a.get("saved") == "1", (a.get("q") or "").strip()))

    @app.get("/api/daily/random")
    def daily_random():
        """Another quote or story."""
        a = request.args
        kind = "story" if a.get("kind") == "story" else "quote"
        try:
            ex = int(a["exclude"]) if "exclude" in a else None
        except ValueError:
            ex = None
        if ex is not None:
            wisdom.record_feedback(kind, ex, 0.0)
        return jsonify(wisdom.random_item(kind, a.get("theme", ""), ex))

    @app.get("/api/insights/patterns")
    def insights_patterns():
        """Patterns found in your history (best hour, drift hour, best days)."""
        try:
            n = int(request.args.get("days", 28))
        except ValueError:
            n = 28
        return jsonify(analytics.patterns(n, parse_day(request.args.get("date"))))

    @app.get("/api/achievements")
    def achievements():
        """Forest achievements and which ones are unlocked."""
        return jsonify({"achievements": analytics.achievements(), "streak": analytics.streaks()})

    @app.get("/api/usage")
    def usage_list():
        """Usage rows with search, filter and paging."""
        a = request.args
        start = _dt(parse_day(a.get("from"), date.today()))
        end = _dt(parse_day(a.get("to"), date.today()) + timedelta(days=1))
        q = (a.get("q") or "").strip().lower()
        limit = max(1, min(int(a.get("limit", 100)), 500))
        offset = max(0, int(a.get("offset", 0)))
        where, params = "ts>=? AND ts<?", [start, end]
        if q:
            where += " AND (lower(app_display) LIKE ? OR lower(website) LIKE ? OR lower(category) LIKE ? OR lower(activity) LIKE ?)"
            params += [f"%{q}%"] * 4
        total = db.one(f"SELECT COUNT(*) n, COALESCE(SUM(duration_sec),0) s FROM usage WHERE {where}", params)
        rows = db.rows(f"SELECT id, ts, end_ts, app_display, website, category, activity, duration_sec, source, device FROM usage WHERE {where} "
                       f"ORDER BY ts DESC LIMIT ? OFFSET ?", params + [limit, offset])
        for r in rows:
            r["class"] = db.category_class(r["category"])
        return jsonify({"rows": rows, "total": total["n"], "seconds": total["s"]})

    @app.get("/api/screentime")
    def screentime():
        """Screen-time summary for a date range: totals, per-day stack, categories, top apps and sites, and the change versus the range before it."""
        a = request.args
        end_d = parse_day(a.get("to"), date.today())
        start_d = max(parse_day(a.get("from"), end_d - timedelta(days=6)), end_d - timedelta(days=89))
        if start_d > end_d:
            start_d = end_d
        n_days = (end_d - start_d).days + 1
        rows = db.rows("SELECT ts, app_display, website, category, duration_sec FROM usage WHERE ts>=? AND ts<?", [_dt(start_d), _dt(end_d + timedelta(days=1))])
        prev_total = db.one("SELECT COALESCE(SUM(duration_sec),0) s FROM usage WHERE ts>=? AND ts<?",
                            [_dt(start_d - timedelta(days=n_days)), _dt(start_d)])["s"]
        cls_cache: dict[str, str] = {}
        days = {(start_d + timedelta(days=i)).isoformat(): {"productive": 0, "neutral": 0, "distracting": 0} for i in range(n_days)}
        by_cat: dict[str, int] = {}
        items: dict[str, dict] = {}
        hours = [0] * 24
        for r in rows:
            sec = int(r["duration_sec"] or 0)
            cat = r["category"] or "Uncategorized"
            cl = cls_cache.get(cat) or cls_cache.setdefault(cat, db.category_class(cat))
            d = r["ts"][:10]
            if d in days:
                days[d][cl] += sec
            hours[int(r["ts"][11:13] or 0)] += sec
            by_cat[cat] = by_cat.get(cat, 0) + sec
            name = r["website"] or r["app_display"] or "Unknown"
            it = items.setdefault(name, {"name": name, "seconds": 0, "category": cat, "class": cl})
            it["seconds"] += sec
        total = sum(by_cat.values())
        pct = lambda v: round(v / total * 100, 1) if total else 0
        series = []
        for d, v in days.items():
            dd = date.fromisoformat(d)
            series.append({"day": d, "label": dd.strftime("%a") if n_days <= 14 else dd.strftime("%d"), "tipLabel": dd.strftime("%a, %b %d"),
                           **v, "total": sum(v.values())})
        active = [x for x in series if x["total"] > 0]
        cats = sorted(({"name": k, "seconds": v, "class": cls_cache.get(k) or db.category_class(k), "pct": pct(v)} for k, v in by_cat.items()), key=lambda x: -x["seconds"])
        top = sorted(items.values(), key=lambda x: -x["seconds"])[:14]
        for t in top:
            t["pct"] = pct(t["seconds"])
        by_class = {c: sum(x[c] for x in series) for c in ("productive", "neutral", "distracting")}
        peak = max(range(24), key=lambda h: hours[h]) if total else None
        return jsonify({
            "from": start_d.isoformat(), "to": end_d.isoformat(), "days": n_days, "total": total, "prev_total": prev_total,
            "change_pct": round((total - prev_total) / prev_total * 100) if prev_total else None,
            "avg_active_day": round(total / len(active)) if active else 0, "active_days": len(active),
            "busiest_day": max(active, key=lambda x: x["total"]) if active else None, "peak_hour": peak, "by_class": by_class,
            "uncategorized_pct": pct(by_cat.get("Uncategorized", 0)), "series": series, "categories": cats[:12], "top": top,
        })

    @app.delete("/api/usage/<int:uid>")
    def usage_delete(uid):
        """Delete one usage row."""
        db.run("DELETE FROM usage WHERE id=?", (uid,))
        return jsonify({"ok": True})

    @app.post("/api/usage/manual")
    def usage_manual():
        """Add a usage row by hand."""
        d = body()
        app_name = (d.get("app") or "").strip()[:80]
        site = cats.normalize_domain(d.get("website") or "") if looks_like_site(d.get("website")) else (d.get("website") or "").strip().lower()[:80]
        try:
            minutes = float(d.get("minutes", 0))
        except (TypeError, ValueError):
            return err("Minutes must be a number.")
        if not (app_name or site) or minutes <= 0 or minutes > 24 * 60:
            return err("Give an app or website and a duration between 1 and 1440 minutes.")
        day = parse_day(d.get("day"))
        try:
            hh, mm = map(int, (d.get("time") or datetime.now().strftime("%H:%M")).split(":"))
        except ValueError:
            return err("Time must look like 14:30.")
        start = datetime(day.year, day.month, day.day, hh, mm)
        category = (d.get("category") or "").strip() or cats.category_for(app_name or site, app_name, site)
        _insert_manual(start, int(minutes * 60), app_name or "Manual entry", site, category)
        return jsonify({"ok": True, "category": category})

    @app.get("/api/export.csv")
    def export_csv():
        """Download usage as CSV."""
        start = _dt(parse_day(request.args.get("from"), date.today() - timedelta(days=29)))
        end = _dt(parse_day(request.args.get("to"), date.today()) + timedelta(days=1))
        rows = db.rows("SELECT ts,end_ts,app_display,website,category,activity,duration_sec FROM usage WHERE ts>=? AND ts<? ORDER BY ts", (start, end))
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["start", "end", "app", "website", "category", "window_title", "seconds"])
        for r in rows:
            w.writerow([r["ts"], r["end_ts"], r["app_display"], r["website"], r["category"], r["activity"], r["duration_sec"]])
        return Response(buf.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=peersive-usage.csv"})

    @app.get("/api/backup")
    def backup():
        """Download a JSON backup of your data. It is a plain file, not encrypted."""
        data = {"app": "peersive", "version": config.VERSION, "exported": db.now_iso(), "tables": {}}
        for t in BACKUP_TABLES:
            data["tables"][t] = db.rows(f"SELECT * FROM {t}")
        s = db.get_settings()
        s.pop("bridge_token", None)
        s.pop("focus_state", None)
        data["settings"] = s
        return Response(json.dumps(data), mimetype="application/json",
                        headers={"Content-Disposition": "attachment; filename=peersive-backup.json"})

    @app.post("/api/restore")
    def restore():
        """Restore from a backup file."""
        d = body()
        if d.get("app") != "peersive" or "tables" not in d:
            return err("This doesn't look like a Peersive backup.")
        with db.conn() as c:
            for t in BACKUP_TABLES:
                rows = d["tables"].get(t)
                if rows is None:
                    continue
                c.execute(f"DELETE FROM {t}")
                for r in rows:
                    cols = [k for k in r.keys() if re.fullmatch(r"[a-z_]+", k)]
                    c.execute(f"INSERT OR REPLACE INTO {t}({','.join(cols)}) VALUES({','.join('?' * len(cols))})", [r[k] for k in cols])
        db.set_settings(_clean_settings(d.get("settings") or {}))
        cats.reload_custom()
        enforcer.invalidate()
        enforcer.refresh_limits()
        return jsonify({"ok": True})

    @app.post("/api/reset")
    def reset():
        """Erase usage data or everything (scope); needs confirm: true."""
        d = body()
        if d.get("confirm") is not True:
            return err("Confirmation required.")
        scope = d.get("scope", "usage")
        with db.conn() as c:
            c.execute("DELETE FROM usage")
            c.execute("DELETE FROM events")
            c.execute("DELETE FROM focus_sessions")
            if scope == "all":
                for t in ("blocklist", "limits", "goals", "custom_categories", "journal_entries", "water", "goal_wins", "unlocks", "quest_days"):
                    c.execute(f"DELETE FROM {t}")
        cats.reload_custom()
        enforcer.invalidate()
        enforcer.refresh_limits()
        tracker.flush()
        return jsonify({"ok": True})

    @app.get("/api/data-location")
    def data_location():
        """Where your data and the program live on this computer."""
        from . import desktop
        return jsonify(desktop.locations())

    @app.post("/api/data-location/open")
    def data_location_open():
        """Open the data folder (which=data) or the program folder (which=program) in the file manager."""
        from . import desktop
        loc = desktop.locations()
        which = body().get("which", "data")
        if which not in ("data", "program"):
            return err("which must be data or program.")
        p = Path(loc[which])
        if not p.is_dir():
            return err("That folder does not exist yet.", 404)
        return jsonify({"ok": desktop.open_folder(p)})

    @app.post("/api/demo")
    def demo_toggle():
        """Load or clear the sample data."""
        action = body().get("action")
        if action == "load":
            return jsonify({"ok": True, **demo.seed_demo()})
        if action == "clear":
            return jsonify({"ok": True, **demo.clear_demo()})
        return err("Unknown action")

    @app.get("/api/blocklist")
    def blocklist_get():
        """The blocklist entries and the available packs."""
        items = db.rows("SELECT * FROM blocklist ORDER BY id DESC")
        for it in items:
            it["enabled"] = bool(it["enabled"])
            it["schedule"] = json.loads(it["schedule"]) if it["schedule"] else None
            it["active_now"] = it["enabled"] and schedule_active(it["schedule"])
            it["next"] = schedule_next(it["schedule"]) if it["schedule"] else None
        state_ = {}
        for key, p in packs.PACKS.items():
            have = [i for i in items if i["source"] == f"pack:{key}"]
            state_[key] = {"key": key, "title": p["title"], "icon": p["icon"], "description": p["description"],
                           "keywords": p["keywords"], "enabled": len(have) > 0}
        return jsonify({"items": items, "packs": list(state_.values())})

    @app.post("/api/blocklist")
    def blocklist_add():
        """Add a site, app or word to the blocklist (validated)."""
        d = body()
        kind = d.get("kind")
        if kind not in ("app", "website", "keyword"):
            return err("Choose app, website or keyword.")
        value, problem = validate.clean(kind, d.get("value"))
        if problem:
            return err(problem, 422)
        sched = _clean_schedule(d.get("schedule"))
        if sched is False:
            return err("That schedule isn't valid.")
        have = db.rows("SELECT id, source, schedule FROM blocklist WHERE kind=? AND value=?", (kind, value))
        if have:
            if have[0]["source"].startswith("pack:"):
                return err(f"'{value}' is already blocked by one of your packs.", 409)
            if (json.loads(have[0]["schedule"]) if have[0]["schedule"] else None) == sched:
                return err(f"'{value}' is already on the list.", 409)
            db.run("UPDATE blocklist SET schedule=?, enabled=1 WHERE id=?", (json.dumps(sched) if sched else None, have[0]["id"]))
            enforcer.invalidate()
            return jsonify({"ok": True, "value": value, "updated": True})
        db.run("INSERT INTO blocklist(kind,value,enabled,schedule,source,created_at) VALUES(?,?,1,?,'manual',?)",
               (kind, value, json.dumps(sched) if sched else None, db.now_iso()))
        enforcer.invalidate()
        return jsonify({"ok": True, "value": value})

    @app.patch("/api/blocklist/<int:bid>")
    def blocklist_patch(bid):
        """Edit or enable/disable a blocklist entry."""
        d = body()
        if "enabled" in d:
            db.run("UPDATE blocklist SET enabled=? WHERE id=?", (1 if d["enabled"] else 0, bid))
        if "schedule" in d:
            sched = _clean_schedule(d["schedule"])
            if sched is False:
                return err("That schedule isn't valid.")
            db.run("UPDATE blocklist SET schedule=? WHERE id=?", (json.dumps(sched) if sched else None, bid))
        enforcer.invalidate()
        return jsonify({"ok": True})

    @app.delete("/api/blocklist/<int:bid>")
    def blocklist_del(bid):
        """Remove a blocklist entry."""
        db.run("DELETE FROM blocklist WHERE id=?", (bid,))
        enforcer.invalidate()
        return jsonify({"ok": True})

    @app.post("/api/packs/<key>")
    def pack_toggle(key):
        """Turn a curated blocklist pack on or off."""
        p = packs.PACKS.get(key)
        if not p:
            return err("Unknown pack", 404)
        on = bool(body().get("enabled"))
        with db.conn() as c:
            if on:
                for kw in p["keywords"]:
                    c.execute("INSERT OR IGNORE INTO blocklist(kind,value,enabled,source,created_at) VALUES('keyword',?,1,?,?)",
                              (kw, f"pack:{key}", db.now_iso()))
            else:
                c.execute("DELETE FROM blocklist WHERE source=?", (f"pack:{key}",))
        enforcer.invalidate()
        return jsonify({"ok": True})

    @app.get("/api/limits")
    def limits_get():
        """Daily limits with today's progress and forecast."""
        return jsonify({"limits": enforcer.limit_status()})

    @app.post("/api/limits")
    def limits_add():
        """Add a daily limit."""
        d = body()
        kind, period, mode = d.get("kind"), d.get("period", "day"), d.get("block_mode", "soft")
        name = _clean_value("category" if kind == "category" else kind, d.get("name"), min_len=2)
        if kind in ("app", "website") and name:
            name, problem = validate.clean(kind, name)
            if problem:
                return err(problem, 422)
        try:
            minutes = int(d.get("limit_minutes"))
        except (TypeError, ValueError):
            minutes = 0
        if kind not in ("app", "website", "category") or not name or period not in ("day", "week", "month") or mode not in ("soft", "hard") or not (1 <= minutes <= 60 * 24 * 31):
            return err("Check the name, period and minutes.")
        try:
            db.run("INSERT INTO limits(kind,name,period,limit_minutes,block_mode,enabled,created_at) VALUES(?,?,?,?,?,1,?)",
                   (kind, name, period, minutes, mode, db.now_iso()))
        except Exception:
            return err("You already have a limit like that.", 409)
        enforcer.refresh_limits()
        return jsonify({"ok": True})

    @app.patch("/api/limits/<int:lid>")
    def limits_patch(lid):
        """Edit or pause a limit."""
        d = body()
        if "enabled" in d:
            db.run("UPDATE limits SET enabled=? WHERE id=?", (1 if d["enabled"] else 0, lid))
        if "limit_minutes" in d:
            try:
                m = int(d["limit_minutes"])
                if m < 1:
                    raise ValueError
                db.run("UPDATE limits SET limit_minutes=? WHERE id=?", (m, lid))
            except (TypeError, ValueError):
                return err("Minutes must be 1 or more.")
        if d.get("block_mode") in ("soft", "hard"):
            db.run("UPDATE limits SET block_mode=? WHERE id=?", (d["block_mode"], lid))
        enforcer.refresh_limits()
        return jsonify({"ok": True})

    @app.delete("/api/limits/<int:lid>")
    def limits_del(lid):
        """Remove a limit."""
        db.run("DELETE FROM limits WHERE id=?", (lid,))
        enforcer.refresh_limits()
        return jsonify({"ok": True})

    @app.get("/api/goals")
    def goals_get():
        """Goals and their progress."""
        out = []
        for g in db.rows("SELECT * FROM goals ORDER BY id"):
            out.append({**g, **_goal_progress(g)})
        return jsonify({"goals": out, "daily_goal_minutes": db.get_setting("daily_goal_minutes")})

    @app.post("/api/goals")
    def goals_add():
        """Add a goal."""
        d = body()
        title = (d.get("title") or "").strip()[:80]
        try:
            minutes = int(d.get("target_minutes"))
        except (TypeError, ValueError):
            minutes = 0
        period, metric, direction = d.get("period", "week"), d.get("metric", "screen_time"), d.get("direction", "max")
        if not title or minutes < 1 or period not in ("day", "week", "month") or metric not in ("screen_time", "productive", "distracting", "focus") or direction not in ("max", "min"):
            return err("Give the goal a title, a period and a target in minutes.")
        db.run("INSERT INTO goals(period,title,metric,direction,target_minutes,created_at) VALUES(?,?,?,?,?,?)",
               (period, title, metric, direction, minutes, db.now_iso()))
        return jsonify({"ok": True})

    @app.delete("/api/goals/<int:gid>")
    def goals_del(gid):
        """Remove a goal."""
        db.run("DELETE FROM goals WHERE id=?", (gid,))
        return jsonify({"ok": True})

    @app.get("/api/categories")
    def categories_get():
        """The category list and custom category rules."""
        custom = db.rows("SELECT id, name, category FROM custom_categories ORDER BY name")
        return jsonify({"categories": cats.all_categories(), "classes": db.get_setting("category_classes"), "custom": custom})

    @app.post("/api/categories/custom")
    def custom_add():
        """Add a custom category rule."""
        d = body()
        name, cat = (d.get("name") or "").strip().lower()[:80], (d.get("category") or "").strip()[:60]
        if not name or not cat:
            return err("Enter a name and a category.")
        name = cats.normalize_domain(name) if cats.looks_like_domain(name) else name
        db.run("INSERT INTO custom_categories(name,category,created_at) VALUES(?,?,?) "
               "ON CONFLICT(name) DO UPDATE SET category=excluded.category", (name, cat, db.now_iso()))
        cats.reload_custom()
        return jsonify({"ok": True})

    @app.delete("/api/categories/custom/<int:cid>")
    def custom_del(cid):
        """Remove a custom category rule."""
        db.run("DELETE FROM custom_categories WHERE id=?", (cid,))
        cats.reload_custom()
        return jsonify({"ok": True})

    @app.get("/api/focus")
    def focus_get():
        """Current focus session and its history."""
        hist = db.rows("SELECT * FROM focus_sessions ORDER BY id DESC LIMIT 30")
        today = db.one("SELECT COALESCE(SUM(actual_sec),0) s, COUNT(*) n FROM focus_sessions WHERE start_ts>=?", (_dt(date.today()),))
        wk = db.one("SELECT COALESCE(SUM(actual_sec),0) s, COUNT(*) n, COALESCE(SUM(completed),0) c FROM focus_sessions WHERE start_ts>=?",
                    (_dt(date.today() - timedelta(days=6)),))
        return jsonify({"status": focus.status(), "history": hist,
                        "today": {"minutes": round(today["s"] / 60), "sessions": today["n"]},
                        "week": {"minutes": round(wk["s"] / 60), "sessions": wk["n"], "completed": wk["c"]}})

    @app.post("/api/focus/start")
    def focus_start():
        """Start a focus session."""
        d = body()
        try:
            st = focus.start(int(d.get("minutes", 25)), d.get("label", ""), bool(d.get("quiet")), bool(d.get("strict")),
                             bool(d.get("block_distracting", True)), bool(d.get("use_blocklist", True)), d.get("items") or [])
        except ValueError as e:
            return err(str(e), 409)
        return jsonify({"ok": True, "status": st})

    @app.post("/api/focus/stop")
    def focus_stop():
        """End the focus session."""
        try:
            st = focus.stop(completed=False)
        except PermissionError as e:
            return err(str(e), 423)
        return jsonify({"ok": True, "status": st})

    @app.get("/api/suggest")
    def suggest():
        """Autocomplete suggestions for websites or apps."""
        kind = request.args.get("kind", "")
        if kind not in ("website", "app"):
            return err("kind must be website or app")
        return jsonify({"items": validate.suggest(kind, request.args.get("q", ""))})

    @app.post("/api/validate-block")
    def validate_block():
        """Check a blocklist entry before it is added."""
        d = body()
        if d.get("kind") not in ("website", "app", "keyword"):
            return err("Choose app, website or keyword.")
        value, problem = validate.clean(d["kind"], d.get("value"))
        return jsonify({"ok": not problem, "value": value, "error": problem})

    def _entry(r: dict, full: bool = False) -> dict:
        out = {"id": r["id"], "day": r["day"], "title": r["title"], "mood": r["mood"], "pinned": bool(r["pinned"]),
               "tags": json.loads(r["tags"] or "[]"), "updated_at": r["updated_at"], "created_at": r["created_at"],
               "words": len(r["body"].split()), "preview": re.sub(r"\s+", " ", re.sub(r"[#>*\[\]\-]", "", r["body"]))[:150]}
        if full:
            out["body"] = r["body"]
        return out

    def _clean_tags(tags) -> list[str]:
        out = []
        for t in (tags or [])[:12]:
            t = re.sub(r"[^a-z0-9\- ]", "", str(t).lower().strip().lstrip("#"))[:24].strip()
            if t and t not in out:
                out.append(t)
        return out

    def _entry_fields(d: dict) -> dict:
        mood = d.get("mood")
        return {"title": str(d.get("title") or "")[:120], "body": str(d.get("body") or "")[:30000],
                "mood": int(mood) if isinstance(mood, (int, float)) and 1 <= int(mood) <= 5 else None,
                "tags": json.dumps(_clean_tags(d.get("tags"))), "pinned": 1 if d.get("pinned") else 0}

    @app.get("/api/journal/entries")
    def journal_list():
        """List notebook pages."""
        where, args = ["1=1"], []
        q = (request.args.get("q") or "").strip()
        if q:
            where.append("(title LIKE ? OR body LIKE ? OR tags LIKE ?)")
            args += [f"%{q}%"] * 3
        tag = (request.args.get("tag") or "").strip().lower()
        if tag:
            where.append("tags LIKE ?")
            args.append(f'%"{tag}"%')
        if request.args.get("day"):
            where.append("day=?")
            args.append(parse_day(request.args.get("day")).isoformat())
        if request.args.get("month"):
            where.append("substr(day,1,7)=?")
            args.append(request.args["month"][:7])
        if request.args.get("mood"):
            where.append("mood=?")
            args.append(int(request.args["mood"]))
        limit = max(1, min(200, int(request.args.get("limit", 60))))
        rows_ = db.rows(f"SELECT * FROM journal_entries WHERE {' AND '.join(where)} ORDER BY pinned DESC, day DESC, id DESC LIMIT ?", args + [limit])
        return jsonify({"entries": [_entry(r) for r in rows_]})

    @app.get("/api/journal/entries/<int:eid>")
    def journal_one(eid):
        """Read one notebook page."""
        r = db.one("SELECT * FROM journal_entries WHERE id=?", (eid,))
        return jsonify(_entry(r, True)) if r else err("Not found", 404)

    @app.post("/api/journal/entries")
    def journal_new():
        """Create a notebook page."""
        d = body()
        day = parse_day(d.get("day")).isoformat()
        f, now_ = _entry_fields(d), db.now_iso()
        eid = db.run("INSERT INTO journal_entries(day,title,body,mood,tags,pinned,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
                     (day, f["title"], f["body"], f["mood"], f["tags"], f["pinned"], now_, now_))
        forest.sync()
        return jsonify(_entry(db.one("SELECT * FROM journal_entries WHERE id=?", (eid,)), True)), 201

    @app.patch("/api/journal/entries/<int:eid>")
    def journal_edit(eid):
        """Edit a notebook page."""
        cur = db.one("SELECT * FROM journal_entries WHERE id=?", (eid,))
        if not cur:
            return err("Not found", 404)
        d = body()
        merged = {**{"title": cur["title"], "body": cur["body"], "mood": cur["mood"], "tags": json.loads(cur["tags"]), "pinned": cur["pinned"]},
                  **{k: d[k] for k in ("title", "body", "mood", "tags", "pinned") if k in d}}
        f = _entry_fields(merged)
        day = parse_day(d["day"]).isoformat() if d.get("day") else cur["day"]
        db.run("UPDATE journal_entries SET day=?, title=?, body=?, mood=?, tags=?, pinned=?, updated_at=? WHERE id=?",
               (day, f["title"], f["body"], f["mood"], f["tags"], f["pinned"], db.now_iso(), eid))
        return jsonify(_entry(db.one("SELECT * FROM journal_entries WHERE id=?", (eid,)), True))

    @app.delete("/api/journal/entries/<int:eid>")
    def journal_del(eid):
        """Delete a notebook page."""
        db.run("DELETE FROM journal_entries WHERE id=?", (eid,))
        return jsonify({"ok": True})

    @app.get("/api/journal/overview")
    def journal_overview():
        """Notebook summary: streak, moods, tags."""
        month = (request.args.get("month") or date.today().strftime("%Y-%m"))[:7]
        days = db.rows("SELECT day, COUNT(*) n, AVG(mood) mood, SUM(length(body)>0) written FROM journal_entries WHERE substr(day,1,7)=? GROUP BY day", (month,))
        tag_counts: dict[str, int] = {}
        for r in db.rows("SELECT tags FROM journal_entries"):
            for t in json.loads(r["tags"] or "[]"):
                tag_counts[t] = tag_counts.get(t, 0) + 1
        all_days = sorted({r["day"] for r in db.rows("SELECT DISTINCT day FROM journal_entries WHERE length(body)>0")}, reverse=True)
        streak, cursor = 0, date.today()
        if all_days and all_days[0] != cursor.isoformat():
            cursor -= timedelta(days=1)
        have = set(all_days)
        while cursor.isoformat() in have:
            streak += 1
            cursor -= timedelta(days=1)
        since = (date.today() - timedelta(days=29)).isoformat()
        trend = db.rows("SELECT day, AVG(mood) mood FROM journal_entries WHERE mood IS NOT NULL AND day>=? GROUP BY day ORDER BY day", (since,))
        words = db.one("SELECT COUNT(*) n, COALESCE(SUM(length(body)-length(replace(body,' ',''))+1),0) w FROM journal_entries WHERE length(body)>0") or {"n": 0, "w": 0}
        try:
            size = config.DB_PATH.stat().st_size
        except OSError:
            size = 0
        return jsonify({"month": month, "days": days, "streak": streak, "entries": words["n"], "words": int(words["w"]),
                        "storage": {"path": str(config.DB_PATH), "bytes": size, "local": True},
                        "tags": sorted(({"tag": k, "count": v} for k, v in tag_counts.items()), key=lambda x: -x["count"])[:30],
                        "mood_trend": [{"day": r["day"], "mood": round(r["mood"], 1)} for r in trend]})

    @app.get("/api/journal/context")
    def journal_context():
        """The 'that day in numbers' context for a notebook page."""
        day = parse_day(request.args.get("date")).isoformat()
        dash = analytics.dashboard("day", date.fromisoformat(day))
        return jsonify({"day": day, "seconds": dash["totals"]["seconds"], "productive": dash["totals"]["productive"],
                        "distracting": dash["totals"]["distracting"], "blocks": dash["totals"]["blocks"], "score": dash["score"],
                        "top_apps": dash["top_apps"][:3], "water_ml": hydration.total(date.fromisoformat(day))})

    @app.get("/api/journal/export.md")
    def journal_export():
        """Download the notebook as Markdown."""
        out = ["# Peersive notebook\n"]
        for r in db.rows("SELECT * FROM journal_entries ORDER BY day, id"):
            tags = " ".join("#" + t for t in json.loads(r["tags"] or "[]"))
            out.append(f"\n## {r['day']}{' - ' + r['title'] if r['title'] else ''}\n{tags}\n\n{r['body']}\n")
        return Response("".join(out), mimetype="text/markdown", headers={"Content-Disposition": "attachment; filename=peersive-notebook.md"})

    @app.get("/api/wellbeing")
    def wellbeing_get():
        """Wellbeing summary: score, today's breaks, mood, sleep, catalog of routines."""
        return jsonify(wellbeing.summary())

    @app.post("/api/wellbeing/log")
    def wellbeing_log():
        """Log a break, breathing, eye rest, stretch, walk, mood or sleep."""
        d = body()
        kind = str(d.get("kind") or "")
        if kind not in wellbeing.KINDS:
            return err("That kind of entry is not known.")
        try:
            seconds = max(0, min(7200, int(d.get("seconds") or 0)))
            value = None if d.get("value") in (None, "") else float(d.get("value"))
        except (TypeError, ValueError):
            return err("Enter a number.")
        if kind == "mood" and (value is None or not 1 <= value <= 5):
            return err("Mood is 1 to 5.")
        if kind == "sleep" and (value is None or not 0 <= value <= 16):
            return err("Enter the hours you slept, from 0 to 16.")
        when = None
        if d.get("time"):
            try:
                hh, mm = str(d["time"]).split(":")[:2]
                when = datetime.now().replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
                if when > datetime.now():
                    return err("That time has not happened yet.")
            except (ValueError, TypeError):
                return err("Use a time like 14:30.")
        if kind in ("mood", "sleep"):
            lo = (when or datetime.now()).strftime("%Y-%m-%d")
            db.run("DELETE FROM wellbeing_log WHERE kind=? AND substr(ts,1,10)=?", (kind, lo))
        wid = wellbeing.log(kind, seconds, value, str(d.get("note") or ""), when)
        return jsonify({"ok": True, "id": wid, "summary": wellbeing.summary(), "breaks": breaks.status()})

    @app.delete("/api/wellbeing/<int:wid>")
    def wellbeing_del(wid):
        """Remove a wellbeing log entry."""
        wellbeing.remove(wid)
        return jsonify({"ok": True, "summary": wellbeing.summary()})

    @app.get("/api/breaks")
    def breaks_get():
        """Smart break status: stretch length, learned break point, suggestions."""
        return jsonify(breaks.status())

    @app.get("/api/timemachine/compare")
    def tm_compare():
        """Time Machine: compare two days."""
        a = parse_day(request.args.get("a"))
        b = parse_day(request.args.get("b"), a - timedelta(days=1))
        if a > date.today() or b > date.today():
            return err("Pick a day that has already started.")
        return jsonify(timemachine.compare(a, b))

    @app.get("/api/timemachine/heatmap")
    def tm_heatmap():
        """Time Machine: calendar heatmap for one measure."""
        end = min(parse_day(request.args.get("to")), date.today())
        start = parse_day(request.args.get("from"), end - timedelta(days=364))
        if (end - start).days > 800 or start > end:
            return err("Pick a range of up to two years.")
        return jsonify(timemachine.heatmap(request.args.get("metric", "screen"), start, end))

    @app.get("/api/reports/preview")
    def report_preview():
        """The numbers a report would contain, for the preview."""
        kind = request.args.get("kind", "daily")
        if kind not in reports.KINDS:
            return err("Choose daily, weekly or monthly.")
        return jsonify(reports.preview(kind, min(parse_day(request.args.get("date")), date.today())))

    @app.get("/api/reports/<kind>.pdf")
    def report_pdf(kind):
        """Download a daily, weekly or monthly PDF report."""
        if kind not in reports.KINDS:
            return err("Choose daily, weekly or monthly.", 404)
        day = min(parse_day(request.args.get("date")), date.today())
        try:
            pdf = reports.build_pdf(kind, day, request.environ.get("peersive.user"))
        except reports.Unavailable as exc:
            return err(str(exc), 501)
        return Response(pdf, mimetype="application/pdf", headers={"Content-Disposition": f'attachment; filename="{reports.filename(kind, day)}"', "Cache-Control": "no-store"})

    @app.get("/api/hydration")
    def hydration_get():
        """Water log, goal and forecast for a day."""
        return jsonify(hydration.summary())

    @app.post("/api/hydration")
    def hydration_add():
        """Log a drink."""
        d = body()
        try:
            ml = int(d.get("ml"))
        except (TypeError, ValueError):
            return err("Enter an amount in millilitres.")
        if not 10 <= ml <= 2000:
            return err("Enter between 10 and 2000 ml.")
        drink = str(d.get("drink") or "water")
        if drink not in hydration.DRINKS:
            return err("Pick a drink from the list.")
        when = None
        if d.get("time"):
            try:
                hh, mm = map(int, str(d["time"]).split(":"))
                when = datetime.now().replace(hour=hh, minute=mm, second=0, microsecond=0)
            except (ValueError, TypeError):
                return err("Use a time like 14:30.")
            if when > datetime.now():
                return err("That time hasn't happened yet.")
        wid = hydration.add(ml, when, drink)
        fresh = forest.sync()
        return jsonify({"ok": True, "id": wid, "summary": hydration.summary(), "unlocked": fresh})

    @app.delete("/api/hydration/<int:wid>")
    def hydration_del(wid):
        """Remove a drink."""
        hydration.remove(wid)
        return jsonify({"ok": True, "summary": hydration.summary()})

    def _ml_meta():
        return {"enabled": bool(ml._enabled()), "available": ml.AVAILABLE, "why": ml.WHY}

    @app.get("/api/ml/status")
    def ml_status():
        """Model Lab: every model, its score and its baseline."""
        return jsonify({**_ml_meta(), "models": ml.status() if ml._enabled() and ml.AVAILABLE else [{**s, "status": "off" if ml.AVAILABLE else "unavailable", "n": 0, "metrics": {}, "verdict": "n/a",
                                                                                                         "note": "Switched off in Settings." if ml.AVAILABLE else ml.WHY} for s in ml.specs()]})

    @app.post("/api/ml/retrain")
    def ml_retrain():
        """Retrain the on-device models now."""
        if not ml._enabled() or not ml.AVAILABLE:
            return err("Predictions are off or scikit-learn is not installed")
        return jsonify({**_ml_meta(), "models": ml.retrain_all()})

    @app.post("/api/ml/sentiment")
    def ml_sentiment():
        """How the page sounds (negative / neutral / positive) and the quote and story that fit it."""
        d = request.get_json(silent=True) or {}
        return jsonify({**_ml_meta(), **ml.run("sentiment", title=str(d.get("title") or "")[:200], body=str(d.get("body") or "")[:20000], day=str(d.get("day") or "")[:10])})

    @app.get("/api/ml/<name>")
    def ml_get(name):
        """The prediction for one tab (see docs/PREDICTIONS.md)."""
        if name not in ml.MODULES:
            return err("Unknown model", 404)
        kw = {}
        a = request.args
        try:
            if name == "categorizer" and a.get("name"):
                kw["text"] = a["name"][:120]
            if name == "focusfit":
                if a.get("hour") not in (None, ""):
                    kw["hour"] = min(max(float(a["hour"]), 0.0), 23.99)
                if a.get("minutes") not in (None, ""):
                    kw["minutes"] = min(max(int(float(a["minutes"])), 5), 480)
        except ValueError:
            return err("Bad parameter")
        return jsonify({**_ml_meta(), **ml.run(name, **kw)})

    @app.post("/api/ml/notes")
    def ml_notes():
        """Save feedback on a prediction."""
        d = request.get_json(silent=True) or {}
        try:
            ex = int(d["exclude_id"]) if d.get("exclude_id") not in (None, "") else None
        except (TypeError, ValueError):
            ex = None
        return jsonify({**_ml_meta(), **ml.run("notes", title=str(d.get("title") or "")[:200], body=str(d.get("body") or "")[:20000], day=str(d.get("day") or "")[:10], exclude_id=ex)})

    @app.get("/api/forest")
    def forest_get():
        """Forest state: trees, animals, ecosystem health, quests."""
        return jsonify(forest.snapshot())

    @app.get("/api/settings")
    def settings_get():
        """All settings."""
        out = db.get_settings()
        out["extension_dir"] = str(config.EXTENSION_DIR)
        return jsonify(out)

    @app.put("/api/settings")
    def settings_put():
        """Change settings (whitelisted, validated)."""
        clean = _clean_settings(body())
        if not clean:
            return err("Nothing to update.")
        return jsonify(db.set_settings(clean))

    @app.post("/api/trigger-image")
    def trigger_image():
        """Upload the picture shown on the block page (encrypted at rest)."""
        f = request.files.get("image")
        if not f or not f.filename:
            return err("Choose an image.")
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        if ext not in config.ALLOWED_IMAGE_EXT:
            return err("Use a PNG, JPG, GIF or WebP image.")
        name = f"trigger_{int(time.time())}.{ext}"
        auth.save_upload(name, f.read())
        auth.delete_upload(db.get_setting("trigger_image") or "")
        db.set_settings({"trigger_image": f"/uploads/{name}"})
        return jsonify({"ok": True, "image": f"/uploads/{name}"})

    @app.delete("/api/trigger-image")
    def trigger_image_del():
        """Remove that picture."""
        auth.delete_upload(db.get_setting("trigger_image") or "")
        db.set_settings({"trigger_image": ""})
        return jsonify({"ok": True})

    @app.get("/api/block-info")
    def block_info():
        """The details the block page needs (what was blocked and why)."""
        if not db.is_unlocked():
            return jsonify({"message": "Pause. Is this what you meant to be doing?", "image": "", "hobby": "take a short walk", "theme": "auto", "accent": "ultramarine"})
        s = db.get_settings()
        return jsonify({"message": s["trigger_message"], "image": s["trigger_image"], "hobby": s["hobby"],
                        "theme": s["theme"], "accent": s["accent"]})

    @app.get("/api/events")
    def events_get():
        """Recent events (blocks, limits, focus, reminders)."""
        kind = request.args.get("kind")
        limit = max(1, min(int(request.args.get("limit", 50)), 300))
        rows = db.rows("SELECT id, ts, kind, payload FROM events " + ("WHERE kind=? " if kind else "") + "ORDER BY id DESC LIMIT ?",
                       ([kind] if kind else []) + [limit])
        for r in rows:
            try:
                r["payload"] = json.loads(r["payload"])
            except Exception:
                r["payload"] = {}
        return jsonify({"events": rows})

    @app.get("/api/stream")
    def stream():
        """Server-sent events for live updates."""
        def gen():
            q = bus.subscribe()
            last = 0.0
            try:
                yield "retry: 2000\n\n"
                while True:
                    try:
                        ev = q.get(timeout=1.0)
                        yield f"event: {ev.get('type', 'message')}\ndata: {json.dumps(ev)}\n\n"
                    except queue.Empty:
                        pass
                    if time.time() - last >= 1.0:
                        last = time.time()
                        yield f"event: live\ndata: {json.dumps(tracker.live())}\n\n"
            finally:
                bus.unsubscribe(q)
        return Response(stream_with_context(gen()), mimetype="text/event-stream",
                        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.route("/api/ingest/events", methods=["POST", "OPTIONS"])
    def ingest_events():
        """Screen time from somewhere else (a phone, a script, another computer)."""
        if request.method == "OPTIONS":
            return ("", 204)
        auth_h = request.headers.get("Authorization", "")
        token = auth_h[7:].strip() if auth_h.lower().startswith("bearer ") else request.headers.get("X-Peersive-Token")
        row = connect.verify_token(token)
        if not row:
            return err("Bad token", 401)
        d = body()
        if not d:
            return err("Send a JSON object: one event, or {\"events\": [...]}.")
        res = connect.ingest(d, row)
        if res["added"]:
            bus.publish({"type": "data", "path": "/api/usage", "ts": time.time()})
        return jsonify({"ok": True, **res})

    @app.get("/api/connections")
    def connections_get():
        """Everything the Connections card needs: tokens, plugin status, the inbox folder and the addresses a phone can use."""
        lan = _lan_urls()
        return jsonify({"tokens": connect.list_tokens(), "plugins": plugin_host.status(), "inbox": str(connect.inbox_dir()),
                        "lan": {"enabled": config.HOST not in ("127.0.0.1", "localhost", "::1"), "next_start": config.lan_enabled(), "urls": lan, "port": config.PORT,
                                "listening": _listening(lan[0]) if lan and config.HOST not in ("127.0.0.1", "localhost", "::1") else None, "version": config.VERSION},
                        "devices": db.rows("SELECT device, COUNT(*) n, COALESCE(SUM(duration_sec),0) seconds, MAX(ts) last FROM usage WHERE device<>'' GROUP BY device ORDER BY last DESC")})

    @app.post("/api/connections/tokens")
    def connections_token_create():
        return jsonify({"ok": True, **connect.create_token(body().get("name", ""))})

    @app.delete("/api/connections/tokens/<int:tid>")
    def connections_token_delete(tid):
        return jsonify({"ok": connect.revoke_token(tid)})

    @app.post("/api/connections/lan")
    def connections_lan():
        """Let a phone on the same Wi-Fi open Peersive. Takes effect the next time Peersive starts."""
        on = bool(body().get("enabled"))
        config.set_lan(on)
        return jsonify({"ok": True, "enabled_next_start": on, "restart_needed": on != (config.HOST not in ("127.0.0.1", "localhost", "::1"))})

    @app.get("/api/autostart")
    def autostart_get():
        from . import autostart
        return jsonify({"enabled": autostart.is_enabled(), "platform": osdep.PLATFORM})

    @app.post("/api/autostart")
    def autostart_set():
        from . import autostart
        ok = autostart.set_enabled(bool(body().get("enabled")))
        return jsonify({"ok": ok, "enabled": autostart.is_enabled()})

    @app.post("/api/plugins/enable")
    def plugins_enable():
        db.set_settings({"plugins_enabled": bool(body().get("enabled"))})
        return jsonify({"ok": True, **plugin_host.status(), "loaded": plugin_host.load_all()})

    @app.post("/api/plugins/reload")
    def plugins_reload():
        return jsonify({"ok": True, "loaded": plugin_host.load_all(), **{k: v for k, v in plugin_host.status().items() if k != "loaded"}})

    @app.route("/api/ingest/tab", methods=["POST", "OPTIONS"])
    def ingest_tab():
        """The browser extension reports the active tab (needs the extension token)."""
        if request.method == "OPTIONS":
            return ("", 204)
        if request.headers.get("X-Peersive-Token") != db.get_setting("bridge_token"):
            return err("Bad token", 401)
        d = body()
        url = str(d.get("url") or "")[:2000]
        domain = cats.normalize_domain(url) if re.match(r"^https?://", url, re.I) else ""
        bridge.update({"url": url, "title": str(d.get("title") or "")[:300], "domain": domain})
        notice = bridge.take_notice()
        return jsonify({"ok": True, "notice": notice, "redirect": notice.get("redirect") if notice else None})

    return app


def _dt(d: date) -> str:
    return datetime(d.year, d.month, d.day).strftime(db.ISO)


def _listening(url: str) -> bool:
    """Does this program really accept connections at that network address?"""
    import socket
    host, _, port = url.removeprefix("http://").partition(":")
    try:
        with socket.create_connection((host, int(port)), timeout=0.8):
            return True
    except (OSError, ValueError):
        return False


def _lan_urls() -> list[str]:
    """Addresses of this computer on the local network (what a phone on the same Wi-Fi would type), best guess first."""
    import socket
    ips: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            ips.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        import psutil
        for _name, addrs in psutil.net_if_addrs().items():
            for a in addrs:
                if a.family == socket.AF_INET:
                    ips.append(a.address)
    except Exception:
        pass
    try:
        ips += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    seen, out = set(), []
    for ip in ips:
        if ip and ip not in seen and not ip.startswith(("127.", "169.254.", "0.")):
            seen.add(ip)
            out.append(f"http://{ip}:{config.PORT}")
    return out


def looks_like_site(s) -> bool:
    return bool(s) and cats.looks_like_domain(str(s))


def _insert_manual(start: datetime, dur: int, app_name: str, site: str, category: str) -> None:
    start = start.replace(microsecond=0)
    with db.conn() as c:
        while dur > 0:
            room = max(1, int((start.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1) - start).total_seconds()))
            d = min(dur, room)
            end = start + timedelta(seconds=d)
            c.execute("INSERT INTO usage(ts,end_ts,app_exe,app_display,activity,website,category,is_website,duration_sec,source) VALUES(?,?,?,?,?,?,?,?,?,'manual')",
                      (start.strftime(db.ISO), end.strftime(db.ISO), app_name, app_name, "Manual entry", site, category, 1 if site else 0, d))
            start, dur = end, dur - d


def _clean_value(kind: str, value, min_len: int | None = None) -> str:
    v = (value or "").strip().lower()
    if kind == "website" and cats.looks_like_domain(v) or v.startswith(("http://", "https://")):
        v = cats.normalize_domain(v)
    if kind == "app":
        v = appnames.app_key(v)
    need = min_len or (3 if kind == "keyword" else 2)
    return v[:80] if len(v) >= need else ""


def _clean_schedule(s):
    """None -> always. False -> invalid. Otherwise a normalised dict."""
    if not s:
        return None
    try:
        days = sorted({int(x) for x in s.get("days", [])})
        if not days or any(x < 0 or x > 6 for x in days):
            return False
        for k in ("start", "end"):
            h, m = map(int, s[k].split(":"))
            if not (0 <= h < 24 and 0 <= m < 60):
                return False
        out = {"days": days, "start": s["start"], "end": s["end"]}
        if s.get("mode") == "allow":
            out["mode"] = "allow"
        return out
    except Exception:
        return False


FOCUS_AREAS = {"less_screen", "focus", "block", "health", "journal", "insights"}


def _clean_settings(d: dict) -> dict:
    out: dict = {}
    for k in ("tracking_enabled", "blocking_enabled", "desktop_notifications", "store_titles", "onboarded", "hydration_reminders", "idle_detection", "idle_alerts", "daily_popup", "ml_enabled", "smart_breaks", "eye_reminders"):
        if k in d:
            out[k] = bool(d[k])
    for k, (lo, hi) in {"block_grace_seconds": (0, 15), "hydration_goal_ml": (500, 6000), "hydration_glass_ml": (50, 1000),
                        "hydration_interval_minutes": (15, 240), "hydration_start_hour": (0, 23), "hydration_end_hour": (1, 24),
                        "daily_goal_minutes": (30, 1440), "idle_pause_minutes": (1, 120), "auto_lock_minutes": (0, 1440), "idle_notify_minutes": (0, 600), "break_interval_minutes": (0, 480)}.items():
        if k in d:
            try:
                out[k] = max(lo, min(hi, int(d[k])))
            except (TypeError, ValueError):
                pass
    for k, allowed in {"theme": {"auto", "light", "dark"}, "accent": ACCENTS, "enforcement": {"notify", "close", "terminate"}, "notify_style": {"popup", "system", "both"}}.items():
        if d.get(k) in allowed:
            out[k] = d[k]
    if "day_start_hour" in d or "day_end_hour" in d:
        cur = db.get_settings()
        try:
            a = max(0, min(23, int(d.get("day_start_hour", cur["day_start_hour"]))))
            b = max(1, min(24, int(d.get("day_end_hour", cur["day_end_hour"]))))
            if b - a >= 4:
                out["day_start_hour"], out["day_end_hour"] = a, b
        except (TypeError, ValueError):
            pass
    if isinstance(d.get("focus_areas"), list):
        out["focus_areas"] = [x for x in dict.fromkeys(str(x) for x in d["focus_areas"]) if x in FOCUS_AREAS][:len(FOCUS_AREAS)]
    for k, n in {"trigger_message": 200, "hobby": 100, "display_name": 40}.items():
        if k in d:
            out[k] = str(d[k]).strip()[:n]
    cc = d.get("category_classes")
    if isinstance(cc, dict):
        out["category_classes"] = {"productive": [str(x) for x in cc.get("productive", [])][:60],
                                   "distracting": [str(x) for x in cc.get("distracting", [])][:60]}
    return out


def _goal_progress(g: dict) -> dict:
    start = period_start(g["period"])
    s = start.strftime(db.ISO)
    cls_total = {"productive": 0, "neutral": 0, "distracting": 0}
    for r in db.rows("SELECT category, SUM(duration_sec) t FROM usage WHERE ts>=? GROUP BY category", (s,)):
        cls_total[db.category_class(r["category"])] += int(r["t"] or 0)
    if g["metric"] == "focus":
        row = db.one("SELECT COALESCE(SUM(actual_sec),0) t FROM focus_sessions WHERE start_ts>=?", (s,))
        current = int(row["t"])
    elif g["metric"] == "screen_time":
        current = sum(cls_total.values())
    else:
        current = cls_total[g["metric"]]
    target = g["target_minutes"] * 60
    pct = round(100 * current / target, 1) if target else 0
    met = current >= target if g["direction"] == "min" else current <= target
    return {"current_sec": current, "pct": pct, "on_track": met}
