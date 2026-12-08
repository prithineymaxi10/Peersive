"""The Windows installer cannot be built here, so these tests keep its script, the workflow and the program's own idea of its paths in agreement."""
import re
import sys
from pathlib import Path

from server import config, desktop

ROOT = Path(__file__).resolve().parent.parent
ISS = (ROOT / "installer" / "peersive.iss").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github" / "workflows" / "build-exe.yml").read_text(encoding="utf-8")


def define(name):
    return re.search(rf'#define {name} "([^"]*)"', ISS).group(1)


def test_installer_is_per_user_and_has_an_uninstaller_entry():
    assert "PrivilegesRequired=lowest" in ISS
    assert "DefaultDirName={autopf}\\" in ISS
    assert "UninstallDisplayName=" in ISS and "UninstallDisplayIcon={app}\\{#AppExe}" in ISS
    assert "[Icons]" in ISS and '{group}\\{#AppName}"' in ISS and "{uninstallexe}" in ISS
    assert '{autodesktop}' in ISS and 'Tasks: desktopicon' in ISS


def test_wizard_lets_you_choose_the_folder_and_shortcuts():
    for line in ("DisableDirPage=no", "DisableProgramGroupPage=no", "DisableWelcomePage=no", "DisableReadyPage=no", "PrivilegesRequiredOverridesAllowed=dialog"):
        assert line in ISS, line
    assert 'Name: "desktopicon"' in ISS and "unchecked" not in re.search(r'Name: "desktopicon".*', ISS).group(0)
    assert 'Flags: nowait postinstall skipifsilent' in ISS


def test_files_the_script_needs_exist():
    for key in ("SetupIconFile", "LicenseFile", "WizardImageFile", "WizardSmallImageFile"):
        rel = re.search(rf"^{key}=(.+)$", ISS, re.M).group(1)
        assert (ROOT / "installer" / rel.replace("\\", "/")).resolve().exists(), rel


def test_installer_and_program_agree_about_start_up_and_data_folder():
    assert define("RunKey") == desktop.RUN_KEY
    assert 'ValueName: "Peersive"' in ISS and desktop.RUN_NAME == "Peersive"
    assert '{userappdata}\\Peersive' in ISS and config.user_data_home().name == "Peersive"


def test_uninstall_keeps_data_unless_asked_and_stops_the_background_program():
    assert "MB_DEFBUTTON2" in ISS and "DELETEDATA" in ISS
    assert "taskkill.exe" in ISS and "/F /IM {#AppExe}" in ISS


def test_workflow_tests_the_installer_it_builds():
    guid = re.search(r"AppId=\{\{([0-9A-F-]{36})\}", ISS).group(1)
    assert guid in WORKFLOW
    for step in ("/DAppVersion=", "Peersive-Setup-", "unins000.exe", "Start Menu", "PEERSIVE_ONEDIR"):
        assert step in WORKFLOW, step


def test_where_the_files_are(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "FROZEN", False)
    loc = desktop.locations()
    assert loc["installed"] is False and loc["data"] == str(config.DATA_DIR)
    monkeypatch.setattr(config, "FROZEN", True)
    monkeypatch.setattr(config, "user_data_home", lambda: tmp_path / "Peersive")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "app" / "Peersive.exe"))
    loc = desktop.locations()
    assert loc["installed"] is True and loc["data"] == str(tmp_path / "Peersive") and Path(loc["program"]) == tmp_path / "app"


def test_open_folder_endpoint(client, monkeypatch, tmp_path):
    opened = []
    monkeypatch.setattr(desktop, "open_folder", lambda p: opened.append(str(p)) or True)
    info = client.get("/api/data-location").get_json()
    assert set(info) == {"data", "program", "installed"}
    assert client.post("/api/data-location/open", json={"which": "../../etc"}).status_code == 400
    monkeypatch.setattr(desktop, "locations", lambda: {"data": str(tmp_path), "program": str(tmp_path / "missing"), "installed": True})
    assert client.post("/api/data-location/open", json={"which": "data"}).get_json() == {"ok": True} and opened == [str(tmp_path)]
    assert client.post("/api/data-location/open", json={"which": "program"}).status_code == 404
