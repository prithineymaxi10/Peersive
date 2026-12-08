#!/usr/bin/env python3
"""Peersive as a desktop program: a start-up splash, the server, and a window of its own."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def _splash(text: str | None = None, close: bool = False) -> None:
    """Talk to the native start-up splash. Does nothing when there is none (running from source, or macOS)."""
    try:
        import pyi_splash
        if close:
            pyi_splash.close()
        elif text:
            pyi_splash.update_text(text)
    except Exception:
        pass


def _popup_host() -> int:
    """The packaged program is also the helper that draws the corner popups (the packaged python has no separate script)."""
    sys.argv = [sys.argv[0]]
    from server import popup_host
    return popup_host.main()


def _free(port: int) -> bool:
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        return s.connect_ex(("127.0.0.1", port)) != 0


def _peersive_on(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1.5) as r:
            return bool(json.load(r).get("ok"))
    except Exception:
        return False


def _pick_port(wanted: int) -> tuple[int, bool]:
    """(port, already_running). Prefer the usual port, because the browser extension is set to it."""
    if _free(wanted):
        return wanted, False
    if _peersive_on(wanted):
        return wanted, True
    for p in range(wanted + 1, wanted + 40):
        if _free(p):
            return p, False
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1], False


def _copy_extension() -> None:
    """Keep a copy of the browser extension in a folder that does not disappear, so Chrome's "Load unpacked" keeps working."""
    from server import config
    if not config.FROZEN:
        return
    src = config.ROOT / "browser-bridge"
    try:
        if src.is_dir():
            shutil.copytree(src, config.EXTENSION_DIR, dirs_exist_ok=True)
    except OSError:
        pass


class Server:
    def __init__(self, port: int):
        from werkzeug.serving import make_server
        from server import config
        from server.app import create_app
        self.httpd = make_server(config.HOST, port, create_app(), threaded=True)
        self.thread = threading.Thread(target=self.httpd.serve_forever, name="peersive-http", daemon=True)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        try:
            self.httpd.shutdown()
        except Exception:
            pass


def _wait_ready(port: int, seconds: float = 60) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if _peersive_on(port):
            return True
        time.sleep(0.15)
    return False


def _fallback_window(url: str, background: bool = True) -> None:
    """No native web view: open the browser, and keep a tiny window so the program can be closed."""
    webbrowser.open(url)
    from server import desktop
    if background and desktop.tray_available():
        done = threading.Event()
        try:
            tray = desktop.Tray(on_open=lambda: webbrowser.open(url), on_quit=done.set)
            tray.start()
            tray.notify("Peersive is running in your browser. Use this icon to open or quit it.")
            done.wait()
            tray.stop()
            return
        except Exception as exc:
            print(f"Tray icon unavailable ({exc}).", flush=True)
    try:
        import tkinter as tk
    except Exception:
        print(f"\n  Peersive is running at {url}\n  Press Ctrl+C to quit.\n", flush=True)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return
    root = tk.Tk()
    root.title("Peersive")
    root.resizable(False, False)
    tk.Label(root, text="Peersive is running", font=("Segoe UI", 13, "bold"), padx=28, pady=14).pack()
    tk.Label(root, text="It opened in your browser. Closing this window quits Peersive\nand stops tracking.", padx=28).pack()
    row = tk.Frame(root, pady=14)
    row.pack()
    tk.Button(row, text="Open Peersive", width=14, command=lambda: webbrowser.open(url)).pack(side="left", padx=6)
    tk.Button(row, text="Quit", width=14, command=root.destroy).pack(side="left", padx=6)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()


def _native_window(url: str, background: bool = True) -> bool:
    """Open the Peersive window. Returns False if there is no way to open one (the caller then uses the browser)."""
    try:
        import webview
    except Exception:
        return False
    life = None
    try:
        try:
            webview.settings["ALLOW_DOWNLOADS"] = True
        except Exception:
            pass
        hidden = bool(os.environ.get("PEERSIVE_HIDDEN"))
        window = webview.create_window("Peersive", url, width=1280, height=820, min_size=(380, 560), background_color="#0B0F1A", text_select=True, hidden=hidden)
        life = _keep_running_in_tray(window) if background else None
        if hidden and not (life and life.tray):
            window.show()
        webview.start(private_mode=False, storage_path=os.path.join(_user_dir(), "webview"))
        if life and life.tray:
            life.tray.stop()
        return True
    except Exception as exc:
        if life and life.tray:
            life.tray.stop()
        print(f"Native window unavailable ({exc}); using the browser instead.", flush=True)
        return False


def _keep_running_in_tray(window):
    """Closing the window hides it and leaves the server (tracking, blocking) running; a tray icon brings it back or quits."""
    from server import desktop

    def show() -> None:
        try:
            window.show()
            window.restore()
        except Exception:
            pass
    tray = None
    life = desktop.Lifecycle(hide=window.hide, show=show, destroy=window.destroy)
    if desktop.tray_available():
        try:
            tray = desktop.Tray(on_open=show, on_quit=life.quit)
            tray.start()
        except Exception as exc:
            print(f"Tray icon unavailable ({exc}); closing the window will quit.", flush=True)
            tray = None
    life.tray = tray
    window.events.closing += life.on_closing
    return life


def _user_dir() -> str:
    from server import config
    d = config.user_data_home()
    d.mkdir(parents=True, exist_ok=True)
    return str(d)


def main() -> int:
    if "--popup-host" in sys.argv:
        return _popup_host()

    ap = argparse.ArgumentParser(description="Peersive")
    ap.add_argument("--port", type=int)
    ap.add_argument("--data-dir")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--browser", action="store_true", help="use your browser instead of a window")
    ap.add_argument("--no-window", action="store_true", help="start the server only (used by tests)")
    ap.add_argument("--start-minimized", action="store_true", help="start in the tray without opening the window (used by start-at-sign-in)")
    ap.add_argument("--lan", action="store_true", help="let a phone on your Wi-Fi reach Peersive (turns on the same switch as Settings -> Connections)")
    args, _ = ap.parse_known_args()

    _splash("Starting…")
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Peersive.App")
        except Exception:
            pass
    if args.data_dir:
        os.environ["PEERSIVE_DATA"] = args.data_dir
    if args.simulate:
        os.environ["PEERSIVE_SIMULATE"] = "1"
    if args.lan:
        os.environ["PEERSIVE_HOST"] = "0.0.0.0"
    os.environ["PEERSIVE_HIDDEN"] = "1" if args.start_minimized else ""
    port, running = _pick_port(args.port or int(os.environ.get("PEERSIVE_PORT", "5000")))
    os.environ["PEERSIVE_PORT"] = str(port)
    url = f"http://127.0.0.1:{port}/"

    if running:
        _splash("Opening your Peersive…")
        server = None
    else:
        _splash("Loading Peersive…")
        import logging
        logging.basicConfig(level=logging.WARNING)
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        from server import boot
        boot.options["demo"] = args.demo
        _copy_extension()
        _splash("Preparing secure storage…")
        server = Server(port)
        server.start()
        boot.start_background()
        try:
            from server import desktop
            desktop.enable_autostart_once()
        except Exception:
            pass
        _splash("Almost ready…")
        if not _wait_ready(port):
            _splash(close=True)
            print("Peersive could not start.", file=sys.stderr)
            return 1

    try:
        if args.no_window:
            _splash(close=True)
            print(f"Peersive is running at {url}", flush=True)
            try:
                while True:
                    time.sleep(3600)
            except KeyboardInterrupt:
                return 0
        done = {"native": False}

        def close_splash_soon() -> None:
            time.sleep(1.2)
            _splash(close=True)
        threading.Thread(target=close_splash_soon, daemon=True).start()
        if not args.browser:
            done["native"] = _native_window(url, background=server is not None)
        if not done["native"]:
            _splash(close=True)
            _fallback_window(url, background=server is not None)
    finally:
        if server:
            from server import boot
            boot.stop_services()
            server.stop()
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except KeyboardInterrupt:
        code = 0
    sys.stdout.flush()
    os._exit(code or 0)
