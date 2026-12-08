# Building the program

A Windows program can only be built on Windows (PyInstaller does not cross-compile). Three ways:

1. **GitHub Actions (no Windows PC needed).** The *Build Windows installer* workflow (`.github/workflows/build-exe.yml`) runs the tests, builds the program, builds the installer with Inno Setup,
   then **tests the installer on a Windows runner**: silent install, Start menu and desktop shortcuts, the entry under Apps, starting the installed program, and uninstalling. Run it from the **Actions** tab
   (*Run workflow*) and download **Peersive-windows** from the run, or push a tag such as `v2.7.0` and both files are attached to the release:
   `Peersive-Setup-<version>.exe` (the installer) and `Peersive-<version>-portable.zip`.
2. **On a Windows PC.** Install Python 3.11+ (tick "Add to PATH") and, for the installer, [Inno Setup 6](https://jrsoftware.org/isdl.php). Double-click `build_windows.bat`.
   Result: `dist\Peersive\Peersive.exe` and, with Inno Setup present, `dist\Peersive-Setup-<version>.exe`.
3. **Linux / macOS.** `./build_unix.sh` gives `dist/Peersive`.

## Installing, finding your files, uninstalling (Windows)

Run `Peersive-Setup-<version>.exe`. The wizard has the usual steps: welcome, licence, **where to install** (you can browse to any folder), Start menu folder, **shortcut choices (desktop icon, Start menu, start with Windows)**, ready, install, finish (*Start Peersive now*). It installs for the current user, by default into `%LOCALAPPDATA%\Programs\Peersive` (choose "Install for all users" at the first prompt to use `Program Files`, which asks for administrator rights).

| | |
|---|---|
| **Start Peersive** | Start menu or Windows search ("Peersive"), the optional desktop icon, or *Start Peersive now* at the end of set-up. |
| **Start with Windows** | An optional task in the installer, and a switch in the tray icon's menu. You still sign in to Peersive, because the data key does not exist before that. |
| **The program** | The install folder (shown in Settings → Your data → Where your files are). |
| **Your data** | `%APPDATA%\Peersive` (macOS `~/Library/Application Support/Peersive`, Linux `~/.local/share/Peersive`). Settings → Your data has an **Open** button, so does the tray menu, and the Start menu has a *Peersive data folder* shortcut. |
| **Update** | Run a newer installer over the old one. Your data is not touched. |
| **Uninstall** | Settings → Apps → Installed apps → Peersive → Uninstall (or Start menu → *Uninstall Peersive*). It stops Peersive, removes the program, shortcuts and start-up entry, and **asks whether to also delete your data** (default: keep). Silent: `unins000.exe /VERYSILENT` keeps data, add `/DELETEDATA=1` to remove it. |
| **Delete data by hand** | Quit Peersive from the tray icon, then delete the `%APPDATA%\Peersive` folder. |

Unsigned programs can trigger a Windows SmartScreen warning ("More info → Run anyway"); avoiding it needs a code-signing certificate.

## What you get

- A start-up splash drawn by the program itself. The installed program is a folder build, so it starts faster than a single-file exe that unpacks itself every time.
- A window using Edge WebView2 (part of Windows 10/11). If it is missing, Peersive opens your browser and a small *Open / Quit* window.
- Closing the window hides Peersive to the system tray, and tracking and blocking keep running. Quit from the tray icon (right-click). Starting it a second time opens another window on the running one.
- Your data in `%APPDATA%\Peersive` (macOS: `~/Library/Application Support/Peersive`, Linux: `~/.local/share/Peersive`), not inside the program.

The first start of a one-file program is slower because it unpacks itself; `PEERSIVE_ONEDIR=1 pyinstaller peersive.spec` makes a folder build that starts faster.
Unsigned programs can trigger a Windows SmartScreen or antivirus warning ("More info → Run anyway"); avoiding it needs a code-signing certificate.

## Changing the interface

```bash
cd web-src
npm ci
npm run dev        # hot reload on :5173, proxies the API to :5077
npm run build      # writes ../web (committed, so users do not need Node)
```

## Platform notes

- **Linux (beta).** Peersive picks the best tool for your session; Settings → Tracking shows which one it found. Wayland: Hyprland (`hyprctl`), Sway (`swaymsg`), KDE (`kdotool`), GNOME (the *Window Calls* extension). X11 and i3: `xdotool` or `xprop`. Idle time needs `xprintidle` on X11. Closing a browser tab by blocking works on X11 only. Install with `packaging/linux/install.sh` (adds a menu entry), or build with `.github/workflows/build-unix.yml`.
- **macOS (beta).** Asks for Accessibility permission for the terminal (or the program). `pyinstaller peersive.spec` on a Mac builds `Peersive.app` (unsigned, so the first open is right-click → Open). "Start when I sign in" adds a LaunchAgent.
- **Phones.** See [PHONE.md](PHONE.md) for viewing Peersive on a phone and sending phone app time; [PLUGINS.md](PLUGINS.md) for plugins and the events API.
- The popup helper needs Tk (`sudo apt install python3-tk` on Debian/Ubuntu). Without it Peersive falls back to system notifications.

## Background mode (tray)

`server/desktop.py` handles it: the window's *closing* event is cancelled and the window hidden, while the server and tracker threads keep running in the same process. The tray icon uses `pystray`
(listed in `requirements-build.txt`; without it closing the window simply quits). Choices live in `launcher.json` in your data folder; *Start with Windows* writes the per-user key
`HKCU\Software\Microsoft\Windows\CurrentVersion\Run` (no administrator rights, removable from the tray menu or Task Manager → Startup).

## Verification status

The packaging was built and run as a Linux binary (splash, encrypted database on disk, sign-up and sign-in, all models, PDF reports, popup helper).
The Windows window (WebView2), the tray icon, the installer and uninstaller and Windows paths are exercised by the GitHub workflow on a Windows runner (everything except looking at the window); they have **not** been run by hand on Windows by the author.
