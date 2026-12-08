"""The program wrapper: port choice, where data lives when packaged, the server-only mode, and the popup helper hand-off."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import launcher  # noqa: E402
from server import config  # noqa: E402


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_pick_port_prefers_wanted_port_when_free():
    p = free_port()
    assert launcher._pick_port(p) == (p, False)


def test_pick_port_moves_on_when_something_else_holds_it():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); s.listen()
        taken = s.getsockname()[1]
        port, running = launcher._pick_port(taken)
        assert running is False and port != taken


def test_user_data_home_is_per_user_and_outside_the_program(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", r"C:\Users\x\AppData\Roaming")
    assert config.user_data_home().name == "Peersive" and "AppData" in str(config.user_data_home())
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", "/home/x/.local/share")
    assert str(config.user_data_home()).replace("\\", "/") == "/home/x/.local/share/Peersive"


def test_splash_calls_are_harmless_outside_the_program():
    launcher._splash("hello"); launcher._splash(close=True)


def test_server_only_mode_starts_locked_and_a_second_launch_notices(tmp_path):
    port = free_port()
    env = dict(os.environ, PEERSIVE_PORT=str(port))
    p = subprocess.Popen([sys.executable, str(ROOT / "launcher.py"), "--no-window", "--port", str(port), "--data-dir", str(tmp_path), "--simulate"],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        url = f"http://127.0.0.1:{port}"
        for _ in range(80):
            try:
                with urllib.request.urlopen(url + "/api/health", timeout=1) as r:
                    assert json.load(r)["ok"]
                    break
            except Exception:
                time.sleep(0.25)
        else:
            pytest.fail("the launcher never answered")
        with urllib.request.urlopen(url + "/api/auth/status", timeout=2) as r:
            st = json.load(r)
        assert st["configured"] is False and st["signed_in"] is False
        assert launcher._pick_port(port) == (port, True)
        with urllib.request.urlopen(url + "/", timeout=2) as r:
            assert b"<div id=\"root\">" in r.read()
    finally:
        p.terminate()
        p.wait(timeout=10)
