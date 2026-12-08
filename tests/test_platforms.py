"""macOS and Linux support."""
import json

import pytest

from server import osdep


def test_sway_and_i3_tree_finds_the_focused_window(monkeypatch):
    tree = {"nodes": [{"nodes": [{"nodes": [], "focused": False, "app_id": "foot", "name": "term", "pid": 1},
                                 {"nodes": [], "focused": True, "app_id": "firefox", "name": "Inbox - Mozilla Firefox", "pid": 4242}]}],
            "floating_nodes": []}
    monkeypatch.setattr(osdep, "_pid_name", lambda pid, fb="Unknown": "firefox" if pid == 4242 else fb)
    assert osdep._parse_tree(json.dumps(tree)) == ("firefox", "Inbox - Mozilla Firefox")
    i3 = {"nodes": [{"nodes": [], "focused": True, "name": "vim", "pid": 7, "window_properties": {"class": "Alacritty"}}]}
    assert osdep._parse_tree(json.dumps(i3)) == ("Alacritty", "vim")
    assert osdep._parse_tree("not json") is None and osdep._parse_tree(json.dumps({"nodes": []})) is None


def test_hyprland_active_window(monkeypatch):
    monkeypatch.setattr(osdep, "_pid_name", lambda pid, fb="Unknown": fb)
    assert osdep._parse_hypr('{"class":"code","title":"app.py - Visual Studio Code","pid":99}') == ("code", "app.py - Visual Studio Code")
    assert osdep._parse_hypr("{}") is None and osdep._parse_hypr("") is None


def test_gnome_window_calls_output(monkeypatch):
    monkeypatch.setattr(osdep, "_pid_name", lambda pid, fb="Unknown": fb)
    out = """('[{"id":1,"focus":false,"wm_class":"gedit","title":"a","pid":5},{"id":2,"focus":true,"wm_class":"firefox","title":"Bob\\'s page","pid":6}]',)"""
    assert osdep._parse_gnome_windows(out) == ("firefox", "Bob's page")
    assert osdep._parse_gnome_windows("('[]',)") is None and osdep._parse_gnome_windows("") is None


def test_xprop_output():
    assert osdep._parse_xprop("_NET_ACTIVE_WINDOW(WINDOW): window id # 0x3a00007", "")[0] == "0x3a00007"
    assert osdep._parse_xprop("_NET_ACTIVE_WINDOW(WINDOW): window id # 0x0", "") is None
    title, pid, klass = osdep._xprop_fields('_NET_WM_NAME(UTF8_STRING) = "Report.odt - LibreOffice Writer"\n_NET_WM_PID(CARDINAL) = 3141\nWM_CLASS(STRING) = "soffice", "libreoffice-writer"')
    assert (title, pid, klass) == ("Report.odt - LibreOffice Writer", "3141", "libreoffice-writer")


@pytest.mark.parametrize("env,tools,want", [
    ({"HYPRLAND_INSTANCE_SIGNATURE": "x"}, {"hyprctl", "xdotool"}, "hyprland"),
    ({"SWAYSOCK": "/run/sway"}, {"swaymsg"}, "sway"),
    ({"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "KDE"}, {"kdotool"}, "kdotool"),
    ({"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "GNOME"}, {"gdbus"}, "gnome-windows"),
    ({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}, {"xdotool", "xprop"}, "xdotool"),
    ({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}, {"xprop"}, "xprop"),
    ({"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "GNOME"}, set(), ""),
])
def test_linux_backend_choice(monkeypatch, env, tools, want):
    for k in ("HYPRLAND_INSTANCE_SIGNATURE", "SWAYSOCK", "I3SOCK", "XDG_SESSION_TYPE", "XDG_CURRENT_DESKTOP", "DISPLAY", "WAYLAND_DISPLAY"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(osdep.shutil, "which", lambda t: f"/usr/bin/{t}" if t in tools else None)
    assert osdep.linux_backend() == want


def test_linux_foreground_goes_through_the_chosen_backend(monkeypatch):
    monkeypatch.setattr(osdep, "SIMULATE", False)
    monkeypatch.setattr(osdep, "PLATFORM", "linux")
    monkeypatch.setattr(osdep, "linux_backend", lambda: "hyprland")
    monkeypatch.setattr(osdep, "_run", lambda cmd, timeout=2.0: '{"class":"slack","title":"#general","pid":0}' if cmd[0] == "hyprctl" else "")
    monkeypatch.setattr(osdep, "_pid_name", lambda pid, fb="Unknown": fb)
    assert osdep.foreground() == ("slack", "#general")


def test_capabilities_explain_what_is_missing(monkeypatch):
    monkeypatch.setattr(osdep, "SIMULATE", False)
    monkeypatch.setattr(osdep, "PLATFORM", "linux")
    monkeypatch.setattr(osdep, "linux_backend", lambda: "")
    monkeypatch.setattr(osdep, "session_type", lambda: "wayland")
    c = osdep.capabilities()
    assert c["tracking"] is False and "xdotool" in c["notes"] and "Wayland" in c["notes"]
    monkeypatch.setattr(osdep, "linux_backend", lambda: "sway")
    c = osdep.capabilities()
    assert c["tracking"] is True and c["backend"] == "sway" and c["close_tab"] is False


def test_start_at_sign_in_files(monkeypatch, tmp_path):
    """The macOS LaunchAgent and the Linux autostart entry are written (and removed) under the user's home."""
    from server import autostart
    monkeypatch.setattr(autostart.Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(autostart, "command", lambda: ["/opt/Peersive/Peersive", "--start-minimized"])
    monkeypatch.setattr(autostart.sys, "platform", "linux")
    assert not autostart.is_enabled() and autostart.set_enabled(True) and autostart.is_enabled()
    text = (tmp_path / ".config" / "autostart" / "peersive.desktop").read_text()
    assert "Exec=/opt/Peersive/Peersive --start-minimized" in text and "[Desktop Entry]" in text
    assert autostart.set_enabled(False) and not autostart.is_enabled()
    monkeypatch.setattr(autostart.sys, "platform", "darwin")
    assert autostart.set_enabled(True) and autostart.is_enabled()
    import plistlib
    plist = plistlib.loads((tmp_path / "Library" / "LaunchAgents" / "app.peersive.Peersive.plist").read_bytes())
    assert plist["RunAtLoad"] is True and plist["ProgramArguments"][-1] == "--start-minimized"
    assert autostart.set_enabled(False) and not autostart.is_enabled()


def test_lan_switch_is_a_file_read_before_sign_in(monkeypatch, tmp_path, client):
    from server import config
    monkeypatch.setattr(config, "LAN_FLAG", tmp_path / "lan.flag")
    assert not config.lan_enabled()
    r = client.post("/api/connections/lan", json={"enabled": True}).get_json()
    assert r["ok"] and config.lan_enabled() and r["restart_needed"] is True
    assert client.get("/api/connections").get_json()["lan"]["next_start"] is True
    client.post("/api/connections/lan", json={"enabled": False})
    assert not config.lan_enabled()


def test_desktop_launcher_honours_the_phone_access_switch():
    """The packaged launcher used to bind 127.0.0.1 no matter what, so the QR code never appeared for desktop users."""
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "launcher.py").read_text()
    assert 'make_server("127.0.0.1"' not in src and "make_server(config.HOST" in src


def test_lan_urls_are_found_and_never_loopback():
    from server import app as appmod, config
    for u in appmod._lan_urls():
        assert u.startswith("http://") and u.endswith(f":{config.PORT}")
        assert "://127." not in u and "://169.254." not in u


def test_listening_check_tells_open_from_closed_ports():
    import socket
    from server import app as appmod
    srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
    port = srv.getsockname()[1]
    assert appmod._listening(f"http://127.0.0.1:{port}") is True
    srv.close()
    assert appmod._listening(f"http://127.0.0.1:{port}") is False
