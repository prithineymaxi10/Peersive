"""Closing the window keeps Peersive running in the tray; start-up entry and remembered choices."""
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from server import config, desktop  # noqa: E402


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "user_data_home", lambda: tmp_path)
    return tmp_path


class FakeTray:
    def __init__(self):
        self.messages, self.stopped = [], False

    def notify(self, m):
        self.messages.append(m)

    def stop(self):
        self.stopped = True


def make(tray="default", prefs=None):
    calls = {"hide": 0, "show": 0, "destroy": 0}
    tray = FakeTray() if tray == "default" else tray
    life = desktop.Lifecycle(hide=lambda: calls.__setitem__("hide", calls["hide"] + 1), show=lambda: calls.__setitem__("show", calls["show"] + 1),
                             destroy=lambda: calls.__setitem__("destroy", calls["destroy"] + 1), tray=tray, prefs=prefs or desktop.load_prefs)
    return life, calls, tray


def test_closing_the_window_hides_it_and_cancels_the_close():
    life, calls, tray = make()
    assert life.on_closing() is False
    assert calls["hide"] == 1 and calls["destroy"] == 0


def test_the_user_is_told_once_that_it_is_still_running():
    life, _, tray = make()
    life.on_closing(); life.on_closing(); life.on_closing()
    assert len(tray.messages) == 1 and "still running" in tray.messages[0]


def test_without_a_tray_closing_quits_as_before():
    life, calls, _ = make(tray=None)
    assert life.on_closing() is True and calls["hide"] == 0


def test_the_switch_in_the_tray_menu_turns_background_mode_off():
    life, calls, _ = make()
    desktop.save_prefs(keep_running=False)
    assert life.on_closing() is True and calls["hide"] == 0


def test_quit_from_the_tray_really_quits():
    life, calls, tray = make()
    life.quit()
    assert tray.stopped and calls["destroy"] == 1
    assert life.on_closing() is True


def test_if_the_window_cannot_be_hidden_it_quits_rather_than_leave_an_invisible_window():
    def boom():
        raise RuntimeError("no hide here")
    life = desktop.Lifecycle(hide=boom, show=lambda: None, destroy=lambda: None, tray=FakeTray())
    assert life.on_closing() is True


def test_prefs_default_roundtrip_and_garbage(home):
    assert desktop.load_prefs() == {"keep_running": True, "autostart": False, "autostart_decided": False}
    desktop.save_prefs(keep_running=False, nonsense=True)
    assert desktop.load_prefs() == {"keep_running": False, "autostart": False, "autostart_decided": False}
    (home / "launcher.json").write_text("{not json", encoding="utf-8")
    assert desktop.load_prefs()["keep_running"] is True
    (home / "launcher.json").write_text('{"keep_running": "yes"}', encoding="utf-8")
    assert desktop.load_prefs()["keep_running"] is True


def test_autostart_is_a_windows_only_feature(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert desktop.autostart_supported() is False and desktop.autostart_enabled() is False and desktop.set_autostart(True) is False


def test_autostart_writes_and_removes_the_per_user_run_entry(monkeypatch):
    store = {}

    class Key:
        def __enter__(self): return self
        def __exit__(self, *a): return False

    fake = types.SimpleNamespace(
        HKEY_CURRENT_USER=1, KEY_READ=1, KEY_SET_VALUE=2, REG_SZ=1,
        OpenKey=lambda root, path, res=0, access=0: Key() if path == desktop.RUN_KEY else (_ for _ in ()).throw(OSError()),
        SetValueEx=lambda k, name, r, t, v: store.__setitem__(name, v),
        QueryValueEx=lambda k, name: (store[name], 1) if name in store else (_ for _ in ()).throw(FileNotFoundError()),
        DeleteValue=lambda k, name: store.pop(name) if name in store else (_ for _ in ()).throw(FileNotFoundError()),
    )
    monkeypatch.setitem(sys.modules, "winreg", fake)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(config, "FROZEN", True)
    monkeypatch.setattr(sys, "executable", r"C:\Apps\Peersive.exe")
    assert desktop.autostart_enabled() is False
    assert desktop.set_autostart(True) is True
    assert store["Peersive"] == '"C:\\Apps\\Peersive.exe"' and desktop.autostart_enabled() is True
    assert desktop.load_prefs()["autostart"] is True
    assert desktop.set_autostart(False) is True and "Peersive" not in store and desktop.autostart_enabled() is False
    assert desktop.set_autostart(False) is True


def test_autostart_from_source_runs_the_launcher_script(monkeypatch):
    monkeypatch.setattr(config, "FROZEN", False)
    assert desktop.autostart_command().endswith('launcher.py"')


def test_no_tray_on_macos(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert desktop.tray_available() is False


def _bare_tray(icon):
    t = desktop.Tray.__new__(desktop.Tray)
    t.icon = icon
    return t


def test_tray_start_waits_until_the_icon_is_really_showing():
    class Icon:
        visible = False
        def run(self, setup): setup(self)
    icon = Icon()
    _bare_tray(icon).start()
    assert icon.visible is True


def test_tray_start_raises_when_the_icon_cannot_appear_so_the_window_is_never_hidden_for_nothing():
    class Broken:
        def run(self, setup): raise NotImplementedError()
    with pytest.raises(RuntimeError):
        _bare_tray(Broken()).start(wait=2)
    class Silent:
        def run(self, setup): pass
    with pytest.raises(RuntimeError):
        _bare_tray(Silent()).start(wait=0.3)
