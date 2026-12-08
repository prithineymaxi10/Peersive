"""Category resolution for apps and websites."""
from __future__ import annotations

import csv
import re
import threading
from functools import lru_cache

from . import config, db

UNCATEGORIZED = "Uncategorized"

_TWO_LEVEL_TLDS = {"co.uk", "co.in", "com.au", "co.jp", "com.br", "ac.in", "ac.uk", "gov.in", "org.uk", "com.sg", "co.nz", "net.in"}


def norm(s: str | None) -> str:
    return (s or "").strip().lower()


def normalize_domain(s: str | None) -> str:
    if not s:
        return ""
    s = re.sub(r"^[a-z]+://", "", s.strip(), flags=re.I)
    s = s.split("/", 1)[0].split("?", 1)[0].split(":", 1)[0].lower()
    return s[4:] if s.startswith("www.") else s


def etld1(domain: str) -> str:
    d = normalize_domain(domain)
    parts = d.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in _TWO_LEVEL_TLDS:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else d


def looks_like_domain(s: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", normalize_domain(s) or ""))


IGNORED_SITES = {"localhost", "127.0.0.1"}

KNOWN: dict[str, str] = {}


def _add(category: str, *keys: str) -> None:
    for k in keys:
        KNOWN[norm(k)] = category


_add("Entertainment", "youtube.com", "youtu.be", "netflix.com", "primevideo.com", "hotstar.com", "twitch.tv",
     "disneyplus.com", "hulu.com", "crunchyroll.com", "vimeo.com", "jiocinema.com", "sonyliv.com", "zee5.com",
     "vlc", "netflix", "hotstar", "youtube", "twitch", "prime video")
_add("Social Media", "facebook.com", "instagram.com", "x.com", "twitter.com", "reddit.com", "tiktok.com",
     "snapchat.com", "pinterest.com", "tumblr.com", "threads.net", "mastodon.social", "quora.com",
     "facebook", "instagram", "twitter", "reddit", "tiktok", "snapchat", "pinterest")
_add("Communication", "mail.google.com", "gmail.com", "outlook.live.com", "outlook.office.com", "outlook.com",
     "web.whatsapp.com", "whatsapp.com", "web.telegram.org", "telegram.org", "slack.com", "app.slack.com",
     "meet.google.com", "zoom.us", "teams.microsoft.com", "discord.com", "skype.com", "messenger.com",
     "whatsapp", "telegram", "slack", "zoom", "teams", "ms-teams", "discord", "outlook", "thunderbird", "skype", "gmail", "signal")
_add("Technology & Development", "github.com", "gitlab.com", "bitbucket.org", "stackoverflow.com", "npmjs.com",
     "developer.mozilla.org", "pypi.org", "docker.com", "hub.docker.com", "localhost", "127.0.0.1", "w3schools.com",
     "geeksforgeeks.org", "leetcode.com", "codepen.io", "replit.com", "vercel.com", "netlify.com", "aws.amazon.com",
     "console.cloud.google.com", "portal.azure.com", "kaggle.com", "huggingface.co", "dev.to",
     "code", "devenv", "pycharm64", "pycharm", "idea64", "webstorm64", "androidstudio64", "sublime_text", "notepad++",
     "windowsterminal", "cmd", "powershell", "pwsh", "wt", "git-bash", "terminal", "iterm2", "xcode", "postman", "docker desktop",
     "visual studio code", "github desktop", "github")
_add("Productivity", "docs.google.com", "sheets.google.com", "slides.google.com", "drive.google.com", "calendar.google.com",
     "notion.so", "trello.com", "asana.com", "todoist.com", "evernote.com", "office.com", "onedrive.live.com",
     "sharepoint.com", "airtable.com", "miro.com", "linear.app", "atlassian.net", "keep.google.com", "obsidian.md",
     "chatgpt.com", "chat.openai.com", "claude.ai", "gemini.google.com", "copilot.microsoft.com", "perplexity.ai",
     "winword", "excel", "powerpnt", "onenote", "notepad", "notion", "obsidian", "acrobat", "acrord32", "soffice", "libreoffice",
     "calculator", "calc", "chatgpt", "claude", "typora", "sumatrapdf")
_add("Design & Creativity", "figma.com", "canva.com", "dribbble.com", "behance.net", "adobe.com", "framer.com",
     "figma", "illustrator", "indesign", "blender", "sketch", "inkscape", "krita", "canva")
_add("Photo & Video Editing", "photoshop", "premiere pro", "afterfx", "davinciresolve", "capcut", "lightroom", "gimp", "obs64", "obs", "filmora")
_add("Education", "wikipedia.org", "coursera.org", "udemy.com", "khanacademy.org", "edx.org", "nptel.ac.in",
     "udacity.com", "skillshare.com", "duolingo.com", "brilliant.org", "scholar.google.com", "researchgate.net",
     "arxiv.org", "byjus.com", "unacademy.com", "classroom.google.com", "canvas.instructure.com")
_add("News & Media", "medium.com", "nytimes.com", "bbc.com", "bbc.co.uk", "cnn.com", "news.google.com", "reuters.com",
     "theguardian.com", "timesofindia.indiatimes.com", "thehindu.com", "indianexpress.com", "ndtv.com",
     "hindustantimes.com", "bloomberg.com", "news.ycombinator.com", "substack.com", "cricbuzz.com", "espncricinfo.com")
_add("Music & Audio", "spotify.com", "open.spotify.com", "soundcloud.com", "music.youtube.com", "music.apple.com",
     "gaana.com", "jiosaavn.com", "wynk.in", "deezer.com", "spotify", "itunes", "musicbee", "audacity")
_add("E-Commerce & Shopping", "amazon.com", "amazon.in", "amazon.co.uk", "flipkart.com", "ebay.com", "myntra.com",
     "aliexpress.com", "walmart.com", "etsy.com", "ajio.com", "meesho.com", "snapdeal.com", "nykaa.com", "bestbuy.com", "amazon")
_add("Food & Delivery", "zomato.com", "swiggy.com", "ubereats.com", "doordash.com", "dominos.co.in", "grubhub.com")
_add("Travel & Navigation", "maps.google.com", "booking.com", "makemytrip.com", "airbnb.com", "tripadvisor.com",
     "irctc.co.in", "uber.com", "olacabs.com", "skyscanner.com", "google maps")
_add("Finance & Banking", "paypal.com", "zerodha.com", "groww.in", "coinbase.com", "binance.com", "tradingview.com",
     "moneycontrol.com", "phonepe.com", "paytm.com", "hdfcbank.com", "icicibank.com", "sbi.co.in", "robinhood.com")
_add("Games", "steam", "steamwebhelper", "epicgameslauncher", "valorant", "valorant-win64-shipping", "fortniteclient-win64-shipping",
     "minecraft", "javaw", "robloxplayerbeta", "leagueclient", "riotclientservices", "battle.net", "dota2", "csgo", "cs2",
     "steampowered.com", "store.steampowered.com", "roblox.com", "epicgames.com", "chess.com", "lichess.org", "poki.com", "miniclip.com")
_add("Search Engine", "google.com", "bing.com", "duckduckgo.com", "yahoo.com", "baidu.com", "yandex.com", "search.brave.com", "ecosia.org")
_add("Tools & Utilities", "explorer", "taskmgr", "mmc", "control", "systemsettings", "snippingtool", "winrar", "7zfm", "everything",
     "chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "safari", "arc", "finder", "settings", "peersive")
_add("Weather", "weather.com", "accuweather.com", "windy.com")
_add("Health & Fitness", "strava.com", "myfitnesspal.com", "fitbit.com", "healthline.com", "practo.com")
_add("Business", "linkedin.com", "salesforce.com", "hubspot.com", "zoho.com", "naukri.com", "indeed.com", "glassdoor.com", "quickbooks.intuit.com")
_add("Government & Civic", "gov.in", "irs.gov", "usa.gov", "gov.uk", "uidai.gov.in", "incometax.gov.in")

_dataset: dict[str, str] = {}
_custom: dict[str, str] = {}
_plugin: dict[str, str] = {}
_lock = threading.Lock()


def set_plugin_rules(rules: dict[str, str]) -> None:
    with _lock:
        _plugin.clear()
        _plugin.update({norm(k): v for k, v in rules.items()})
    category_for.cache_clear()


def _load_dataset() -> None:
    if _dataset or not config.CATEGORY_CSV.exists():
        return
    with open(config.CATEGORY_CSV, newline="", encoding="utf-8", errors="ignore") as fh:
        for row in csv.DictReader(fh):
            name, cat = norm(row.get("Name")), (row.get("Category") or "").strip()
            if name and cat and name not in _dataset:
                _dataset[name] = cat


def reload_custom() -> None:
    with db.conn() as c:
        rows = c.execute("SELECT name, category FROM custom_categories").fetchall()
    with _lock:
        _custom.clear()
        _custom.update({norm(r["name"]): r["category"] for r in rows})
    category_for.cache_clear()


def all_categories() -> list[str]:
    _load_dataset()
    cats = set(_dataset.values()) | set(KNOWN.values())
    with _lock:
        cats |= set(_custom.values()) | set(_plugin.values())
    cats.add(UNCATEGORIZED)
    return sorted(cats)


@lru_cache(maxsize=32768)
def category_for(app_display: str = "", app_exe: str = "", site: str = "") -> str:
    """Resolve a category for an (app, exe, website-or-label) triple."""
    _load_dataset()
    exe = norm(app_exe)
    exe = exe[:-4] if exe.endswith(".exe") else exe
    disp = norm(app_display)
    s = normalize_domain(site) if looks_like_domain(site or "") else norm(site)

    with _lock:
        custom = dict(_custom)
        plug = dict(_plugin)

    def lookup(table: dict[str, str], key: str) -> str | None:
        return table.get(key) if key else None

    for key in (s, etld1(s) if s and "." in s else "", disp, exe):
        hit = lookup(custom, key) or lookup(plug, key)
        if hit:
            return hit

    if s:
        for key in (s, etld1(s) if "." in s else "", s.split(".")[0] if "." in s else s):
            hit = lookup(KNOWN, key) or lookup(_dataset, key)
            if hit:
                return hit
        if "." in s:
            parts = s.split(".")
            for i in range(1, len(parts) - 1):
                hit = lookup(KNOWN, ".".join(parts[i:]))
                if hit:
                    return hit
        return UNCATEGORIZED

    for key in (disp, exe):
        hit = lookup(KNOWN, key) or lookup(_dataset, key)
        if hit:
            return hit
    for tok in re.findall(r"[a-z0-9+]{3,}", f"{disp} {exe}"):
        hit = lookup(KNOWN, tok)
        if hit:
            return hit
    return UNCATEGORIZED
