"""Turn a raw (process name, window title) pair into an `ActiveContext`."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import appnames
from . import categories as cats

BROWSER_PREFIXES = ("chrome", "msedge", "edge", "firefox", "brave", "opera", "vivaldi", "safari", "arc", "chromium", "google chrome", "microsoft edge")
BROWSER_SUFFIX_RE = re.compile(
    r"\s+[-–—]\s+(Google Chrome|Mozilla Firefox|Microsoft\s*.?\s*Edge|Brave|Opera|Vivaldi|Chromium|Safari|Arc)(\s+[-–—]\s+.+)?$", re.I)
DOMAIN_RE = re.compile(r"\b((?:[a-z0-9-]+\.)+[a-z]{2,})\b", re.I)
SEARCH_RE = re.compile(r"^(.*?)\s+[-–—]\s+(Google Search|Bing|DuckDuckGo|Search)$", re.I)
YOUTUBE_RE = re.compile(r"^(?:\(\d+\)\s*)?(.*?)\s+[-–—]\s+YouTube$", re.I)

SITE_NAMES = {
    "youtube": "youtube.com", "gmail": "mail.google.com", "github": "github.com", "gitlab": "gitlab.com",
    "stack overflow": "stackoverflow.com", "linkedin": "linkedin.com", "reddit": "reddit.com", "twitter": "x.com",
    "x": "x.com", "facebook": "facebook.com", "instagram": "instagram.com", "netflix": "netflix.com",
    "amazon": "amazon.com", "amazon.in": "amazon.in", "flipkart": "flipkart.com", "ebay": "ebay.com",
    "wikipedia": "wikipedia.org", "spotify": "spotify.com", "whatsapp": "web.whatsapp.com", "telegram web": "web.telegram.org",
    "google docs": "docs.google.com", "google sheets": "sheets.google.com", "google slides": "slides.google.com",
    "google drive": "drive.google.com", "google meet": "meet.google.com", "google calendar": "calendar.google.com",
    "google maps": "maps.google.com", "chatgpt": "chatgpt.com", "claude": "claude.ai", "notion": "notion.so",
    "figma": "figma.com", "canva": "canva.com", "twitch": "twitch.tv", "discord": "discord.com", "pinterest": "pinterest.com",
    "tiktok": "tiktok.com", "medium": "medium.com", "hacker news": "news.ycombinator.com", "coursera": "coursera.org",
    "udemy": "udemy.com", "zomato": "zomato.com", "swiggy": "swiggy.com", "hotstar": "hotstar.com", "jiocinema": "jiocinema.com",
    "prime video": "primevideo.com", "disney+": "disneyplus.com", "outlook": "outlook.office.com", "microsoft teams": "teams.microsoft.com",
    "slack": "slack.com", "zoom": "zoom.us", "trello": "trello.com", "asana": "asana.com", "snapchat": "snapchat.com",
}


@dataclass
class ActiveContext:
    app_exe: str = ""
    app_display: str = "Unknown"
    title: str = ""
    is_browser: bool = False
    website: str = ""
    search_query: str = ""
    from_bridge: bool = False
    category: str = cats.UNCATEGORIZED
    extra: dict = field(default_factory=dict)

    @property
    def exe_base(self) -> str:
        e = cats.norm(self.app_exe)
        return e[:-4] if e.endswith(".exe") else e

    @property
    def app_key(self) -> str:
        """Canonical app identity ("WhatsApp.Root.exe" -> "whatsapp"); what limits and rules compare against."""
        return appnames.app_key(self.app_exe)

    @property
    def is_site(self) -> bool:
        return bool(self.website)


def is_browser_exe(app_exe: str) -> bool:
    n = cats.norm(app_exe)
    n = n[:-4] if n.endswith(".exe") else n
    return any(n.startswith(b) for b in BROWSER_PREFIXES)


def display_name(app_exe: str, title: str = "") -> str:
    exe = cats.norm(app_exe)
    base = exe[:-4] if exe.endswith(".exe") else exe
    if base in ("applicationframehost",):
        toks = re.findall(r"[A-Z][A-Za-z0-9+.-]{2,}", title or "")
        return toks[0] if toks else "Windows App"
    return appnames.pretty(app_exe)


def _strip_browser_suffix(title: str) -> str:
    return BROWSER_SUFFIX_RE.sub("", title or "").strip()


def infer_site(title: str) -> tuple[str, str]:
    """Return (website, search_query) inferred from a browser window title."""
    t = _strip_browser_suffix(title)
    if not t:
        return "", ""
    m = SEARCH_RE.match(t)
    if m:
        return "google.com", m.group(1).strip()
    if YOUTUBE_RE.match(t):
        return "youtube.com", ""
    d = DOMAIN_RE.search(t)
    if d:
        dom = cats.normalize_domain(d.group(1))
        if not dom.endswith((".exe", ".dll", ".txt", ".py", ".js", ".md")):
            return dom, ""
    segs = [s.strip() for s in re.split(r"\s+[-–—|·]\s+", t) if s.strip()]
    for seg in reversed(segs):
        key = cats.norm(seg)
        if key in SITE_NAMES:
            return SITE_NAMES[key], ""
    for seg in reversed(segs):
        key = cats.norm(seg)
        for name, dom in SITE_NAMES.items():
            if len(name) > 3 and name in key:
                return dom, ""
    if len(segs) > 1:
        label = re.sub(r"[^a-z0-9 ]+", "", cats.norm(segs[-1])).strip()
        if 2 < len(label) <= 24:
            return label.replace(" ", ""), ""
    return "", ""


def build_context(app_exe: str, title: str, bridge: dict | None = None) -> ActiveContext:
    ctx = ActiveContext(app_exe=app_exe or "", title=title or "")
    ctx.extra["raw_title"] = title or ""
    ctx.app_display = display_name(app_exe, title)
    ctx.is_browser = is_browser_exe(app_exe)
    if ctx.is_browser:
        if bridge and bridge.get("domain"):
            ctx.website = bridge["domain"]
            ctx.from_bridge = True
            if bridge.get("title"):
                ctx.title = bridge["title"]
            m = re.search(r"[?&](?:q|query|search_query)=([^&]+)", bridge.get("url", ""))
            if m:
                from urllib.parse import unquote_plus
                ctx.search_query = unquote_plus(m.group(1))
        else:
            ctx.website, ctx.search_query = infer_site(title)
    ctx.category = cats.category_for(ctx.app_display, ctx.app_exe, ctx.website)
    return ctx
