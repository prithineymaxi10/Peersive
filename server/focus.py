"""Focus sessions: a timed period where chosen distractions are blocked."""
from __future__ import annotations

import threading
from datetime import datetime, timedelta

from . import db
from .state import bus

ISO = db.ISO


class FocusManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.active = False
        self.session_id: int | None = None
        self.started: datetime | None = None
        self.ends: datetime | None = None
        self.planned_min = 0
        self.label = ""
        self.quiet = False
        self.strict = False
        self.block_distracting = True
        self.use_blocklist = True
        self.items: list[dict] = []
        self.blocks = 0

    def restore(self) -> None:
        """Re-attach to a session that was running when the app last exited."""
        st = db.get_setting("focus_state")
        if not st:
            return
        try:
            ends = datetime.strptime(st["ends"], ISO)
            if ends <= datetime.now():
                self._finish_stale(st)
                return
            with self._lock:
                self.active = True
                self.session_id = st["session_id"]
                self.started = datetime.strptime(st["started"], ISO)
                self.ends = ends
                self.planned_min = st["planned_min"]
                self.label = st.get("label", "")
                self.quiet = st.get("quiet", False)
                self.strict = st.get("strict", False)
                self.block_distracting = st.get("block_distracting", True)
                self.use_blocklist = st.get("use_blocklist", True)
                self.items = st.get("items", [])
                self.blocks = st.get("blocks", 0)
        except Exception:
            db.set_settings({"focus_state": None})

    def _finish_stale(self, st: dict) -> None:
        db.run("UPDATE focus_sessions SET end_ts=?, actual_sec=?, completed=1 WHERE id=? AND end_ts IS NULL",
               (st["ends"], st["planned_min"] * 60, st["session_id"]))
        db.set_settings({"focus_state": None})

    def start(self, minutes: int, label: str = "", quiet: bool = False, strict: bool = False,
              block_distracting: bool = True, use_blocklist: bool = True, items: list[dict] | None = None) -> dict:
        minutes = max(1, min(int(minutes), 12 * 60))
        with self._lock:
            if self.active:
                raise ValueError("A focus session is already running.")
            now = datetime.now()
            clean = []
            for it in items or []:
                kind, value = it.get("kind"), (it.get("value") or "").strip().lower()
                if kind in ("app", "website", "keyword") and value:
                    clean.append({"kind": kind, "value": value})
            sid = db.run("INSERT INTO focus_sessions(start_ts, planned_min, label) VALUES(?,?,?)",
                         (now.strftime(ISO), minutes, label.strip()))
            self.active, self.session_id = True, sid
            self.started, self.ends = now, now + timedelta(minutes=minutes)
            self.planned_min, self.label = minutes, label.strip()
            self.quiet, self.strict = bool(quiet), bool(strict)
            self.block_distracting, self.use_blocklist = bool(block_distracting), bool(use_blocklist)
            self.items, self.blocks = clean, 0
            self._persist()
        db.log_event("focus_start", {"minutes": minutes, "label": self.label, "strict": self.strict})
        bus.publish({"type": "focus", "status": self.status()})
        return self.status()

    def stop(self, completed: bool = False, force: bool = False) -> dict:
        with self._lock:
            if not self.active:
                return self.status()
            if self.strict and not completed and not force and datetime.now() < self.ends:
                raise PermissionError("Strict session: it can't be ended early.")
            now = datetime.now()
            elapsed = int((now - self.started).total_seconds())
            db.run("UPDATE focus_sessions SET end_ts=?, actual_sec=?, completed=?, blocks=? WHERE id=?",
                   (now.strftime(ISO), min(elapsed, self.planned_min * 60), 1 if completed else 0, self.blocks, self.session_id))
            payload = {"minutes": round(elapsed / 60, 1), "completed": completed, "blocks": self.blocks, "label": self.label}
            self.active = False
            self.session_id = self.started = self.ends = None
            db.set_settings({"focus_state": None})
        db.log_event("focus_end", payload)
        bus.publish({"type": "focus", "status": self.status(), "finished": payload})
        return self.status()

    def tick(self) -> dict | None:
        """Called every second; completes the session when its time is up."""
        with self._lock:
            if self.active and datetime.now() >= self.ends:
                label, mins = self.label, self.planned_min
                quiet = self.quiet
            else:
                return None
        self.stop(completed=True)
        return {"label": label, "minutes": mins, "quiet": quiet}

    def record_block(self) -> None:
        with self._lock:
            if self.active:
                self.blocks += 1
                self._persist()

    def _persist(self) -> None:
        db.set_settings({"focus_state": {
            "session_id": self.session_id, "started": self.started.strftime(ISO), "ends": self.ends.strftime(ISO),
            "planned_min": self.planned_min, "label": self.label, "quiet": self.quiet, "strict": self.strict,
            "block_distracting": self.block_distracting, "use_blocklist": self.use_blocklist,
            "items": self.items, "blocks": self.blocks}})

    def status(self) -> dict:
        with self._lock:
            if not self.active:
                return {"active": False}
            now = datetime.now()
            return {
                "active": True, "label": self.label, "planned_min": self.planned_min,
                "started": self.started.strftime(ISO), "ends": self.ends.strftime(ISO),
                "remaining_sec": max(0, int((self.ends - now).total_seconds())),
                "elapsed_sec": int((now - self.started).total_seconds()),
                "quiet": self.quiet, "strict": self.strict, "blocks": self.blocks,
                "block_distracting": self.block_distracting, "use_blocklist": self.use_blocklist,
                "items": list(self.items),
            }


focus = FocusManager()
