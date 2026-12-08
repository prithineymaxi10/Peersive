"""One definition of "which app is this?".

Operating systems report the same program under many names: ``WhatsApp.exe``, ``WhatsApp.Root.exe`` (the
Microsoft Store build), ``whatsapp`` (macOS/Linux) or ``Microsoft.Photos.exe``. A limit or block rule typed as
"whatsapp" has to match all of them, and the UI should always show the same tidy name ("WhatsApp").

`app_key()` is the canonical, comparable form; `pretty()` is what people read. Both are dependency free so the
tracker, enforcement, validation and database migration can share them.
"""
from __future__ import annotations

import re

_NOISE_SUFFIX = {"root", "app", "desktop", "beta", "nightly", "main", "stable", "dev", "canary", "preview",
                 "x64", "x86", "arm64", "win32", "win64", "launcher", "client", "exe"}
_NOISE_PREFIX = {"microsoft", "windows", "com", "org", "io", "app"}

PRETTY = {
    "msedge": "Edge", "chrome": "Chrome", "firefox": "Firefox", "code": "VS Code", "devenv": "Visual Studio",
    "winword": "Word", "excel": "Excel", "powerpnt": "PowerPoint", "onenote": "OneNote", "outlook": "Outlook",
    "ms-teams": "Teams", "teams": "Teams", "explorer": "File Explorer", "windowsterminal": "Terminal",
    "pycharm64": "PyCharm", "idea64": "IntelliJ IDEA", "epicgameslauncher": "Epic Games", "spotify": "Spotify",
    "whatsapp": "WhatsApp", "telegram": "Telegram", "slack": "Slack", "discord": "Discord", "zoom": "Zoom",
    "obs64": "OBS Studio", "obs": "OBS Studio", "sublime_text": "Sublime Text", "notepad++": "Notepad++",
    "vlc": "VLC", "steam": "Steam", "notion": "Notion", "figma": "Figma", "signal": "Signal", "skype": "Skype",
    "instagram": "Instagram", "netflix": "Netflix", "photos": "Photos", "calculator": "Calculator",
    "snippingtool": "Snipping Tool", "wechat": "WeChat", "linkedin": "LinkedIn", "tiktok": "TikTok",
    "youtube": "YouTube", "chatgpt": "ChatGPT", "vscode": "VS Code", "postman": "Postman", "docker": "Docker",
}


def _base(raw: str | None) -> str:
    n = str(raw or "").strip().lower()
    for ext in (".exe", ".app"):
        if n.endswith(ext):
            n = n[: -len(ext)]
    return n.strip()


def app_key(raw: str | None) -> str:
    """Canonical key: lowercase, no .exe, no packaging suffix/prefix. "WhatsApp.Root.exe" -> "whatsapp"."""
    n = _base(raw)
    if "." not in n:
        return n
    parts = [p for p in n.split(".") if p]
    while len(parts) > 1 and parts[-1] in _NOISE_SUFFIX:
        parts.pop()
    while len(parts) > 1 and parts[0] in _NOISE_PREFIX:
        parts.pop(0)
    out = ".".join(parts)
    if len(parts) > 1 and not re.fullmatch(r"[\d.]+", parts[-1]):
        out = parts[0] if len(parts[0]) >= 3 else out
    return out


def pretty(raw: str | None) -> str:
    """Tidy display name for a raw process / app name."""
    k = app_key(raw)
    if not k:
        return "Unknown"
    if k in PRETTY:
        return PRETTY[k]
    k = re.sub(r"[_\-]+", " ", k).strip()
    return k[:1].upper() + k[1:]


def same_app(a: str | None, b: str | None) -> bool:
    """Do two names (process names, display names or user-typed values) refer to the same app?"""
    ka, kb = app_key(a), app_key(b)
    if not ka or not kb:
        return False
    return ka == kb or re.sub(r"[\s_\-]+", "", ka) == re.sub(r"[\s_\-]+", "", kb)
