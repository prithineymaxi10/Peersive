"""Strict validation for blocklist entries, plus suggestions for the UI."""
from __future__ import annotations

import re

from . import appnames
from . import categories as cats
from . import db, osdep

GENERIC_TLDS = {
    "com", "org", "net", "edu", "gov", "mil", "int", "info", "biz", "name", "pro", "io", "ai", "app", "dev", "co",
    "tv", "me", "xyz", "online", "site", "tech", "store", "shop", "blog", "cloud", "live", "news", "fm", "gg", "ly",
    "so", "sh", "to", "ws", "cc", "page", "link", "club", "top", "wiki", "social", "media", "video", "games", "game",
    "bet", "casino", "poker", "bingo", "porn", "xxx", "sex", "adult", "tube", "stream", "chat", "world", "today",
}
DOMAIN_RE = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+([a-z]{2,24})$")
KEYWORD_RE = re.compile(r"^[a-z0-9][a-z0-9 '\-]{1,38}[a-z0-9]$")
STOP_KEYWORDS = {"the", "and", "for", "you", "are", "www", "com", "http", "https", "html", "with", "not", "but", "all",
                 "can", "app", "web", "new", "one", "how", "why", "who", "was", "has", "use", "get"}
OWN = {"localhost", "127.0.0.1", "0.0.0.0"}


def clean_website(raw) -> tuple[str, str]:
    v = cats.normalize_domain(str(raw or ""))
    if not v:
        return "", "Enter a website address, like youtube.com."
    if v in OWN or v.endswith(".localhost"):
        return "", "That's this computer, not a website."
    m = DOMAIN_RE.match(v)
    if not m:
        return "", f"“{v}” doesn't look like a website. Use the address, like reddit.com."
    tld = m.group(1)
    if len(tld) > 2 and tld not in GENERIC_TLDS:
        return "", f"“.{tld}” isn't an address ending I recognise. Check the spelling."
    return v, ""


def _app_key(v: str) -> str:
    return appnames.app_key(v)


def known_apps() -> set[str]:
    """Names we'd accept: running now, seen in your history, or a well-known app."""
    out = {_app_key(a) for a in osdep.running_apps()}
    for r in db.rows("SELECT DISTINCT app_exe e, app_display d FROM usage WHERE app_exe IS NOT NULL AND is_website=0"):
        out.add(_app_key(r["e"]))
        out.add(_app_key(r["d"]))
    out |= {k for k in cats.KNOWN if "." not in k}
    out -= {""}
    return out


def clean_app(raw) -> tuple[str, str]:
    v = _app_key(raw)
    if len(v) < 2:
        return "", "Pick an app from the suggestions."
    if v in osdep.PROTECTED:
        return "", f"“{v}” is a system process. Peersive will never end it."
    if v not in known_apps():
        return "", f"I can't find an app called “{v}”. Start typing and pick one from the list."
    return v, ""


def clean_keyword(raw) -> tuple[str, str]:
    v = re.sub(r"\s+", " ", str(raw or "").strip().lower())
    if len(v) < 3:
        return "", "Keywords need at least 3 letters."
    if not KEYWORD_RE.match(v) or not re.search(r"[a-z]{2}", v):
        return "", "Use plain words: letters, numbers, spaces or hyphens."
    if v in STOP_KEYWORDS:
        return "", f"“{v}” is too common. It would block almost everything."
    for w in re.findall(r"[a-z]+", v):
        if (len(w) >= 5 and not re.search(r"[aeiouy]", w)) or re.search(r"[^aeiouy]{5,}", w):
            return "", f"“{v}” doesn't look like a real word. Check the spelling."
    return v, ""


def clean(kind: str, raw) -> tuple[str, str]:
    return {"website": clean_website, "app": clean_app, "keyword": clean_keyword}[kind](raw)


def suggest(kind: str, q: str, limit: int = 8) -> list[dict]:
    q = (q or "").strip().lower()
    if kind == "website":
        pool: dict[str, str] = {}
        for r in db.rows("SELECT website w, SUM(duration_sec) t FROM usage WHERE website<>'' AND is_website=1 GROUP BY website ORDER BY t DESC LIMIT 200"):
            pool[r["w"]] = "Seen in your history"
        for k, c in cats.KNOWN.items():
            if "." in k and k not in cats.IGNORED_SITES:
                pool.setdefault(k, c)
        items = [(k, v) for k, v in pool.items()]
    elif kind == "app":
        items = []
        seen = set()
        for a in osdep.running_apps():
            k = _app_key(a)
            if k not in seen and k not in osdep.PROTECTED:
                seen.add(k)
                items.append((k, "Running now"))
        for r in db.rows("SELECT app_exe e, SUM(duration_sec) t FROM usage WHERE is_website=0 AND app_exe IS NOT NULL GROUP BY e ORDER BY t DESC LIMIT 100"):
            k = _app_key(r["e"])
            if k not in seen and k not in osdep.PROTECTED:
                seen.add(k)
                items.append((k, "Seen in your history"))
        for k, c in cats.KNOWN.items():
            if "." not in k and k not in seen and k not in osdep.PROTECTED:
                seen.add(k)
                items.append((k, c))
    else:
        return []
    starts = [(k, v) for k, v in items if k.startswith(q)]
    inside = [(k, v) for k, v in items if q in k and not k.startswith(q)]
    hits = (starts + inside) if q else items
    return [{"value": k, "hint": v} for k, v in hits[:limit]]
