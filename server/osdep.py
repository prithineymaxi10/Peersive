"""Operating-system adapters."""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import time

import psutil

from . import appnames

log =logging.getLogger("peersive.os")

PLATFORM = "windows" if sys.platform == "win32" else "macos" if sys.platform == "darwin" else "linux"
SIMULATE = os.environ.get("PEERSIVE_SIMULATE") == "1"

PROTECTED = {
    "system", "idle", "registry", "smss", "csrss", "wininit", "winlogon", "services", "lsass", "svchost", "dwm",
    "explorer", "taskhostw", "sihost", "ctfmon", "fontdrvhost", "searchhost", "startmenuexperiencehost",
    "shellexperiencehost", "runtimebroker", "textinputhost", "conhost", "audiodg", "spoolsv",
    "python", "python3", "pythonw", "peersive", "systemd", "launchd", "finder", "loginwindow", "windowserver",
    "xorg", "gnome-shell", "kwin_x11", "plasmashell", "init",
}


def _run(cmd: list[str], timeout: float = 2.0) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return out.stdout.strip()
    except Exception:
        return ""


_SIM_SCRIPT = [
    ("code.exe", "peersive - server/app.py - Visual Studio Code", 25),
    ("chrome.exe", "How to structure a Flask app - Stack Overflow - Google Chrome", 12),
    ("winword.exe", "Quarterly report.docx - Word", 15),
    ("chrome.exe", "(3) YouTube - YouTube - Google Chrome", 10),
    ("slack.exe", "Slack | #general | Acme", 8),
    ("chrome.exe", "Home / X - Google Chrome", 8),
    ("spotify.exe", "Spotify Free", 6),
    ("chrome.exe", "Inbox (12) - you@example.com - Gmail - Google Chrome", 10),
    ("chrome.exe", "instagram - Instagram - Google Chrome", 8),
    ("code.exe", "tracker.py - peersive - Visual Studio Code", 25),
]
_sim_t0 = time.time()


def _sim_foreground() -> tuple[str, str]:
    total = sum(d for *_, d in _SIM_SCRIPT)
    t = (time.time() - _sim_t0) % total
    for exe, title, d in _SIM_SCRIPT:
        if t < d:
            return exe, title
        t -= d
    return _SIM_SCRIPT[0][:2]


if PLATFORM == "windows":
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32

    class _LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    def _win_foreground() -> tuple[str, str] | None:
        hwnd = _user32.GetForegroundWindow()
        if not hwnd:
            return None
        n = _user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        _user32.GetWindowTextW(hwnd, buf, n + 1)
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        try:
            name = psutil.Process(pid.value).name()
        except Exception:
            name = "Unknown"
        return name, buf.value

    def _win_idle() -> float:
        info = _LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        if not _user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        return ((_kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0

    def _win_ctrl_w() -> bool:
        VK_CONTROL, VK_W, UP = 0x11, 0x57, 0x0002
        _user32.keybd_event(VK_CONTROL, 0, 0, 0)
        _user32.keybd_event(VK_W, 0, 0, 0)
        _user32.keybd_event(VK_W, 0, UP, 0)
        _user32.keybd_event(VK_CONTROL, 0, UP, 0)
        return True


def _pid_name(pid, fallback: str = "Unknown") -> str:
    try:
        return psutil.Process(int(pid)).name()
    except Exception:
        return fallback or "Unknown"


def _find_focused(node: dict):
    """Sway and i3 give one big tree; the focused window is the leaf with focused=true."""
    if node.get("focused") and (node.get("pid") or node.get("app_id") or node.get("window_properties")):
        return node
    for child in (node.get("nodes") or []) + (node.get("floating_nodes") or []):
        hit = _find_focused(child)
        if hit:
            return hit
    return None


def _parse_tree(out: str) -> tuple[str, str] | None:
    import json
    try:
        node = _find_focused(json.loads(out))
    except ValueError:
        return None
    if not node:
        return None
    klass = node.get("app_id") or (node.get("window_properties") or {}).get("class") or ""
    return _pid_name(node.get("pid"), klass), node.get("name") or ""


def _parse_hypr(out: str) -> tuple[str, str] | None:
    import json
    try:
        w = json.loads(out)
    except ValueError:
        return None
    if not w or not (w.get("class") or w.get("title")):
        return None
    return _pid_name(w.get("pid"), w.get("class") or ""), w.get("title") or ""


def _parse_gnome_windows(out: str) -> tuple[str, str] | None:
    """The 'Window Calls' GNOME extension answers  ('[{...json...}]',)  over D-Bus."""
    import json
    a, b = out.find("["), out.rfind("]")
    if a < 0 or b < a:
        return None
    try:
        wins = json.loads(out[a:b + 1].replace("\\'", "'"))
    except ValueError:
        return None
    for w in wins:
        if w.get("focus"):
            return _pid_name(w.get("pid"), w.get("wm_class") or ""), w.get("title") or ""
    return None


def _parse_xprop(root: str, props: str) -> tuple[str, str] | None:
    """xprop output:  _NET_ACTIVE_WINDOW(WINDOW): window id # 0x3a00007   and   _NET_WM_NAME(UTF8_STRING) = "title"."""
    import re
    m = re.search(r"#\s*(0x[0-9a-fA-F]+)", root or "")
    if not m or m.group(1) in ("0x0", "0x00000000"):
        return None
    return m.group(1), props


def _xprop_fields(text: str) -> tuple[str, str, str]:
    import re
    t = re.search(r'_NET_WM_NAME\(\w+\) = "(.*)"', text) or re.search(r'WM_NAME\(\w+\) = "(.*)"', text)
    p = re.search(r"_NET_WM_PID\(CARDINAL\) = (\d+)", text)
    c = re.search(r'WM_CLASS\(STRING\) = "[^"]*", "([^"]*)"', text)
    return (t.group(1) if t else ""), (p.group(1) if p else ""), (c.group(1) if c else "")


def session_type() -> str:
    """x11 | wayland | unknown (Linux only)."""
    st = (os.environ.get("XDG_SESSION_TYPE") or "").lower()
    if st in ("x11", "wayland"):
        return st
    return "wayland" if os.environ.get("WAYLAND_DISPLAY") else "x11" if os.environ.get("DISPLAY") else "unknown"


def linux_backend() -> str:
    """Which way of asking 'which window is in front' this machine supports, best first. '' = none."""
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") and shutil.which("hyprctl"):
        return "hyprland"
    if os.environ.get("SWAYSOCK") and shutil.which("swaymsg"):
        return "sway"
    if shutil.which("kdotool") and "kde" in (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower() and session_type() == "wayland":
        return "kdotool"
    if session_type() == "wayland" and shutil.which("gdbus") and "gnome" in (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower():
        return "gnome-windows"
    if shutil.which("xdotool"):
        return "xdotool"
    if shutil.which("xprop"):
        return "xprop"
    if os.environ.get("I3SOCK") and shutil.which("i3-msg"):
        return "i3"
    return ""


def _linux_foreground() -> tuple[str, str] | None:
    be = linux_backend()
    if be == "hyprland":
        return _parse_hypr(_run(["hyprctl", "activewindow", "-j"]))
    if be == "sway":
        return _parse_tree(_run(["swaymsg", "-t", "get_tree"], timeout=3))
    if be == "i3":
        return _parse_tree(_run(["i3-msg", "-t", "get_tree"], timeout=3))
    if be == "kdotool":
        wid = _run(["kdotool", "getactivewindow"])
        if not wid:
            return None
        return _pid_name(_run(["kdotool", "getwindowpid", wid])), _run(["kdotool", "getwindowname", wid])
    if be == "gnome-windows":
        return _parse_gnome_windows(_run(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path",
                                          "/org/gnome/Shell/Extensions/Windows", "--method", "org.gnome.Shell.Extensions.Windows.List"], timeout=3))
    if be == "xdotool":
        wid = _run(["xdotool", "getactivewindow"])
        if not wid:
            return None
        return _pid_name(_run(["xdotool", "getwindowpid", wid])), _run(["xdotool", "getwindowname", wid])
    if be == "xprop":
        hit = _parse_xprop(_run(["xprop", "-root", "_NET_ACTIVE_WINDOW"]), "")
        if not hit:
            return None
        title, pid, klass = _xprop_fields(_run(["xprop", "-id", hit[0], "_NET_WM_NAME", "WM_NAME", "_NET_WM_PID", "WM_CLASS"]))
        return _pid_name(pid, klass), title
    return None


def foreground() -> tuple[str, str] | None:
    """(process name, window title) of the focused window, or None when unavailable."""
    if SIMULATE:
        return _sim_foreground()
    try:
        if PLATFORM == "windows":
            return _win_foreground()
        if PLATFORM == "macos":
            script = ('tell application "System Events" to set p to first application process whose frontmost is true\n'
                      'set n to name of p\n'
                      'try\n set t to name of front window of p\n on error\n set t to ""\n end try\n'
                      'return n & "||" & t')
            out = _run(["osascript", "-e", script])
            if "||" in out:
                n, t = out.split("||", 1)
                return n, t
            return None
        return _linux_foreground()
    except Exception as exc:  # pragma: no cover
        log.debug("foreground() failed: %s", exc)
    return None


SIM_IDLE = {"until": 0.0, "since": 0.0}


def sim_idle(seconds: float) -> None:
    """Pretend there has been no input for `seconds` (SIMULATE mode only). 0 ends it."""
    if seconds <= 0:
        SIM_IDLE.update(until=0.0, since=0.0)
    else:
        SIM_IDLE.update(since=time.time() - seconds, until=1e18)


def _linux_idle() -> float:
    if shutil.which("xprintidle"):
        v = _run(["xprintidle"])
        if v.isdigit():
            return int(v) / 1000.0
    if shutil.which("xssstate"):
        v = _run(["xssstate", "-i"])
        if v.isdigit():
            return int(v) / 1000.0
    if shutil.which("gdbus"):
        out = _run(["gdbus", "call", "--session", "--dest", "org.gnome.Mutter.IdleMonitor", "--object-path",
                    "/org/gnome/Mutter/IdleMonitor/Core", "--method", "org.gnome.Mutter.IdleMonitor.GetIdletime"])
        digits = "".join(ch for ch in out.split(",")[0] if ch.isdigit())
        if digits:
            return int(digits) / 1000.0
    return 0.0


def idle_seconds() -> float:
    if SIMULATE:
        return max(0.0, time.time() - SIM_IDLE["since"]) if SIM_IDLE["until"] > time.time() else 0.0
    try:
        if PLATFORM == "windows":
            return _win_idle()
        if PLATFORM == "macos":
            out = _run(["ioreg", "-c", "IOHIDSystem"])
            for line in out.splitlines():
                if "HIDIdleTime" in line:
                    return int(line.split("=")[-1].strip()) / 1e9
        else:
            return _linux_idle()
    except Exception:
        pass
    return 0.0


def close_active_tab() -> bool:
    """Send Ctrl/Cmd+W to the focused window."""
    if SIMULATE:
        log.info("[simulate] would close the active tab")
        return True
    try:
        if PLATFORM == "windows":
            return _win_ctrl_w()
        if PLATFORM == "macos":
            _run(["osascript", "-e", 'tell application "System Events" to keystroke "w" using command down'])
            return True
        if shutil.which("xdotool"):
            _run(["xdotool", "key", "ctrl+w"])
            return True
    except Exception as exc:
        log.warning("close_active_tab failed: %s", exc)
    return False


def close_active_window(app_name: str = "") -> bool:
    """Ask the focused window to close the polite way, so apps can prompt to save unsaved work."""
    if SIMULATE:
        log.info("[simulate] would close the active window (%s)", app_name)
        return True
    try:
        if PLATFORM == "windows":
            hwnd = _user32.GetForegroundWindow()
            if hwnd:
                _user32.PostMessageW(hwnd, 0x0010, 0, 0)
                return True
        elif PLATFORM == "macos" and app_name:
            _run(["osascript", "-e", f'tell application "{app_name}" to quit'])
            return True
        elif shutil.which("xdotool"):
            _run(["xdotool", "key", "alt+F4"])
            return True
    except Exception as exc:
        log.warning("close_active_window failed: %s", exc)
    return False


def terminate_app(name: str) -> int:
    """Terminate processes whose name matches exactly (case-insensitive, without .exe). Returns count."""
    target = name.lower().removesuffix(".exe")
    if not target or target in PROTECTED or appnames.app_key(target) in PROTECTED:
        return 0
    if SIMULATE:
        log.info("[simulate] would terminate %s", target)
        return 1
    me = os.getpid()
    killed = 0
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pname = (proc.info["name"] or "").lower().removesuffix(".exe")
            if (pname == target or appnames.same_app(pname, target)) and proc.info["pid"] != me and pname not in PROTECTED:
                proc.terminate()
                killed += 1
        except Exception:
            continue
    return killed


def capabilities() -> dict:
    if SIMULATE:
        return {"platform": PLATFORM, "tracking": True, "idle": True, "close_tab": True, "terminate": True, "simulated": True, "notes": "Simulation mode: activity is scripted."}
    caps = {"platform": PLATFORM, "simulated": False}
    if PLATFORM == "windows":
        caps.update(tracking=True, idle=True, close_tab=True, terminate=True, notes="")
    elif PLATFORM == "macos":
        caps.update(tracking=bool(shutil.which("osascript")), idle=bool(shutil.which("ioreg")), close_tab=True, terminate=True,
                    notes="Grant Accessibility permission to your terminal so window titles can be read.")
    else:
        be = linux_backend()
        st = session_type()
        notes = {
            "": ("Peersive could not find a way to see the front window. On X11 install xdotool (sudo apt install xdotool xprintidle); on Sway or Hyprland nothing "
                 "extra is needed; on GNOME Wayland add the 'Window Calls' extension; on KDE Wayland install kdotool."),
            "xdotool": "", "xprop": "Using xprop (works, a little slower). xdotool is faster: sudo apt install xdotool.", "sway": "", "i3": "", "hyprland": "",
            "kdotool": "KDE Wayland through kdotool.", "gnome-windows": "GNOME Wayland through the 'Window Calls' extension.",
        }[be]
        x11_keys = be in ("xdotool", "xprop") and st != "wayland"
        caps.update(tracking=bool(be), idle=bool(shutil.which("xprintidle") or shutil.which("xssstate") or shutil.which("gdbus")), close_tab=x11_keys and bool(shutil.which("xdotool")),
                    terminate=True, backend=be, session=st, notes=notes)
    return caps


def desktop_notify(title: str, message: str, **kw) -> None:
    """Show a notification in the user's chosen style (on-screen popup, system, or both). Never raises."""
    try:
        from . import notifier
        notifier.notify(title, message, **kw)
    except Exception as exc:  # pragma: no cover
        log.debug("notify failed: %s", exc)


def native_notify(title: str, message: str) -> None:
    """Best-effort native OS notification. Never raises."""
    try:
        if SIMULATE:
            log.info("[notify] %s - %s", title, message)
            return
        if PLATFORM == "windows":
            try:
                from plyer import notification
                notification.notify(title=title, message=message, app_name="Peersive", timeout=6)
                return
            except Exception:
                pass
            ps = ("[reflection.assembly]::loadwithpartialname('System.Windows.Forms')|Out-Null;"
                  "$n=New-Object System.Windows.Forms.NotifyIcon;$n.Icon=[System.Drawing.SystemIcons]::Information;"
                  "$n.Visible=$true;$n.ShowBalloonTip(5000,$env:FL_T,$env:FL_M,'Info');Start-Sleep -s 6;$n.Dispose()")
            env = dict(os.environ, FL_T=title, FL_M=message)
            subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        elif PLATFORM == "macos":
            esc = lambda s: s.replace('"', '\\"')  # noqa: E731
            subprocess.Popen(["osascript", "-e", f'display notification "{esc(message)}" with title "{esc(title)}"'])
        elif shutil.which("notify-send"):
            subprocess.Popen(["notify-send", "-a", "Peersive", title, message])
        else:
            log.info("[notify] %s - %s", title, message)
    except Exception as exc:  # pragma: no cover
        log.debug("notify failed: %s", exc)


def running_apps() -> list[str]:
    """Names of programs currently running (used to suggest and validate apps to block)."""
    if SIMULATE:
        return sorted({exe for exe, _t, _d in _SIM_SCRIPT} | {"discord.exe", "steam.exe"})
    try:
        import psutil
        names = set()
        for p in psutil.process_iter(["name"]):
            n = (p.info.get("name") or "").strip()
            if n and not n.lower().endswith((".dll", ".sys")):
                names.add(n)
        return sorted(names, key=str.lower)
    except Exception:
        return []
