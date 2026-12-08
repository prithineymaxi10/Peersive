# PyInstaller recipe for Peersive.   pyinstaller --noconfirm peersive.spec
# Result: dist/Peersive.exe (one file, Windows) / dist/Peersive (Linux, macOS).  PEERSIVE_ONEDIR=1 makes a folder instead.
import os
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(SPECPATH)
ONEDIR = bool(os.environ.get("PEERSIVE_ONEDIR"))
WIN, MAC = sys.platform == "win32", sys.platform == "darwin"

try:                                    # the start-up splash is drawn with Tk; without it the program still builds, only without the splash
    import tkinter  # noqa: F401
    SPLASH = not MAC
except Exception:
    SPLASH = False
    print("NOTE: tkinter is missing in this Python, so the start-up splash is left out of this build.")

def _modules(pkg_dir, prefix):
    """Every module of a package, found by looking at the files (importing the package at build time can fail quietly)."""
    out = [prefix]
    for name in sorted(os.listdir(pkg_dir)):
        full = os.path.join(pkg_dir, name)
        if name.endswith(".py") and name != "__init__.py":
            out.append(f"{prefix}.{name[:-3]}")
        elif os.path.isdir(full) and os.path.exists(os.path.join(full, "__init__.py")):
            out += _modules(full, f"{prefix}.{name}")
    return out


hidden = _modules(os.path.join(ROOT, "server"), "server") + ["sqlcipher3", "sqlcipher3.dbapi2", "cryptography.hazmat.primitives.ciphers.aead",
                                          "tkinter", "psutil", "sklearn.utils._typedefs", "sklearn.neighbors._partition_nodes",
                                          "sklearn.utils._cython_blas", "PIL", "PIL.Image"]
# PDF reports: reportlab loads its font tables and parts of platypus by name, so bring all of it
for _pkg in ("reportlab.pdfbase", "reportlab.lib", "reportlab.platypus", "reportlab.pdfgen", "reportlab.graphics.shapes"):
    try:
        hidden += collect_submodules(_pkg)
    except Exception:
        pass
if WIN:
    hidden += ["webview.platforms.edgechromium", "webview.platforms.winforms", "clr_loader", "pythonnet", "pystray", "pystray._base", "pystray._win32"]
elif MAC:
    hidden += ["webview.platforms.cocoa"]
else:
    hidden += ["webview.platforms.gtk", "webview.platforms.qt", "pystray", "pystray._base", "pystray._xorg"]
for optional in ("plyer", "PIL"):
    try:
        __import__(optional)
        hidden.append(optional)
    except Exception:
        pass

datas = [(os.path.join(ROOT, "web"), "web"), (os.path.join(ROOT, "data"), "data"), (os.path.join(ROOT, "browser-bridge"), "browser-bridge"), (os.path.join(ROOT, "plugins"), "plugins"), (os.path.join(ROOT, "docs"), "docs"),
         (os.path.join(ROOT, "server", "popup_host.py"), "server"),
         (os.path.join(ROOT, "server", "ml", "models"), os.path.join("server", "ml", "models")),     # the pretrained sentiment model
         (os.path.join(ROOT, "branding"), "branding"),
         (os.path.join(ROOT, "packaging", "peersive.png"), "packaging")]
datas += collect_data_files("webview")
datas += collect_data_files("vaderSentiment")        # the word list and emoji list the mood reader uses
hidden += ["vaderSentiment", "vaderSentiment.vaderSentiment"]
try:
    datas += collect_data_files("reportlab")
except Exception:
    pass

a = Analysis([os.path.join(ROOT, "launcher.py")], pathex=[ROOT], datas=datas, hiddenimports=hidden, hookspath=[], runtime_hooks=[],
             excludes=["matplotlib", "IPython", "pytest", "PyQt5", "PyQt6", "PySide2", "PySide6", "notebook", "sphinx", "tkinter.test", "scipy.tests", "sklearn.tests",
                       "pandas", "skimage", "torch", "tensorflow"],
             noarchive=False)
pyz = PYZ(a.pure)

icon = os.path.join(ROOT, "packaging", "peersive.ico") if WIN else (os.path.join(ROOT, "packaging", "peersive.png") if not MAC else None)
parts = [pyz, a.scripts]
if SPLASH:
    splash = Splash(os.path.join(ROOT, "packaging", "splash.png"), binaries=a.binaries, datas=a.datas, minify_script=True, always_on_top=True)
    parts += [splash, splash.binaries]

if ONEDIR:
    exe = EXE(*parts, [], exclude_binaries=True, name="Peersive", icon=icon, console=False, upx=False)
    coll = COLLECT(exe, a.binaries, a.datas, name="Peersive")
else:
    exe = EXE(*parts, a.binaries, a.datas, [], name="Peersive", icon=icon, console=False, upx=False, runtime_tmpdir=None)

if MAC and ONEDIR:
    # a real Peersive.app that can be dragged to Applications (unsigned until you add your Developer ID)
    app = BUNDLE(coll, name="Peersive.app", icon=None, bundle_identifier="app.peersive.Peersive",
                 info_plist={"CFBundleName": "Peersive", "CFBundleDisplayName": "Peersive", "LSUIElement": False, "NSHighResolutionCapable": True,
                             "NSAppleEventsUsageDescription": "Peersive asks System Events which window is in front so it can measure screen time."})
