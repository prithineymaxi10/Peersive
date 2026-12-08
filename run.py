#!/usr/bin/env python3
"""Start Peersive:  python run.py   (then open http://127.0.0.1:5000)"""
import argparse
import logging
import os
import sys
import threading
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    ap = argparse.ArgumentParser(description="Peersive: screen time + distraction blocker")
    ap.add_argument("--port", type=int, help="port (default 5000)")
    ap.add_argument("--no-browser", action="store_true", help="don't open the dashboard automatically")
    ap.add_argument("--demo", action="store_true", help="load 45 days of demo data on first run")
    ap.add_argument("--simulate", action="store_true", help="scripted activity feed (no real window tracking)")
    ap.add_argument("--data-dir", help="where to keep the database (default ./userdata)")
    ap.add_argument("--lan", action="store_true", help="let a phone on your Wi-Fi reach Peersive (listens on all network interfaces)")
    args = ap.parse_args()

    if args.port:
        os.environ["PEERSIVE_PORT"] = str(args.port)
    if args.simulate:
        os.environ["PEERSIVE_SIMULATE"] = "1"
    if args.data_dir:
        os.environ["PEERSIVE_DATA"] = args.data_dir
    if args.lan:
        os.environ["PEERSIVE_HOST"] = "0.0.0.0"

    from server import boot, config
    from server.app import create_app

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("werkzeug").setLevel(logging.WARNING)

    boot.options["demo"] = args.demo
    url = f"http://{config.HOST}:{config.PORT}"
    print(f"\n  Peersive {config.VERSION} is running at {url}\n  Sign in there to unlock your data. Press Ctrl+C to quit.\n")
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    boot.start_background()
    try:
        create_app().run(host=config.HOST, port=config.PORT, threaded=True, debug=False, use_reloader=False)
    finally:
        boot.stop_services()


if __name__ == "__main__":
    main()
