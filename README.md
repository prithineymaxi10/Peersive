<div align="center">

# Peersive

**Screen time, focus, blocking and wellbeing in one private app that runs on your own computer.**

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![Local only](https://img.shields.io/badge/data-stays%20on%20your%20computer-6c5ce7.svg)

<img src="docs/images/demo.gif" alt="A short tour of Peersive: overview, Time Machine, wellbeing, focus and forest" width="760">

</div>

Peersive tracks what you do on your computer, blocks what pulls you away, and helps you look after yourself while you work.
Everything is stored in an encrypted database on your machine. There is no account to create online, no telemetry and no cloud.

|  |  |
|---|---|
| ![Overview](docs/images/overview.png) | ![Time Machine](docs/images/time-machine.png) |
| **Overview.** Today's screen time, focus score, limits and a forecast. | **Time Machine.** Compare any two days; calendar heatmaps; PDF reports. |
| ![Wellbeing](docs/images/wellbeing.png) | ![Forest](docs/images/forest.png) |
| **Wellbeing.** Smart breaks, quick breathe timer, water, mood and sleep. | **Forest.** Your habits grow a pixel-art world you can walk around in. |

## Highlights

- **Tracking.** Active app and website, idle detection (Away), a minute-accurate day ribbon, canonical app names so limits match real apps.
- **Blocking and limits.** Block sites, apps and keywords with a countdown notice on the page itself (browser extension), an on-screen popup and a block screen. Daily limits and weekly goals.
- **Focus sessions** that block distractions and learn which start time and length you actually finish.
- **Smart breaks.** Learns from your last four weeks when your focus starts to slip, instead of ringing every 50 minutes. Guided breathing, stretch and eye-rest player.
- **Time Machine.** Today vs yesterday (even "by this time yesterday"), year and month calendar heatmaps, daily, weekly and monthly **PDF reports**.
- **Notebook** with paper styles, templates, checklists, tags, mood, autosave and Markdown export.
- **Forest and Wellbeing.** A 0-100 wellbeing score, water tracking, and a retro 2D forest of seven worlds (walk around, open treasure chests, meet 23 animals and 18 residents) that follows how your day is going; a 3D view is still there.
- **On-device predictions.** Twelve small models learn from your history, are tested on data they have not seen, and say so when they cannot beat a plain baseline. [How they work](docs/PREDICTIONS.md).
- **Private by design.** SQLCipher-encrypted database, password never stored, recovery key, local-only server. [Details below](#privacy-and-security).

See the [feature tour](docs/FEATURES.md) for every tab.

## Quick start

You need Python 3.11 or newer. You do **not** need Node: the interface is already built into `web/`.

```bash
git clone <this repository>
cd peersive
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python launcher.py          # a window of its own (falls back to your browser)
# or: python run.py         # server only, opens http://127.0.0.1:5000
```

Windows: double-click `start.bat`. macOS and Linux: `./start.sh`.

The first time you open it you create an account (a username and a password) and get a one-time **recovery key**. Keep it somewhere safe and offline.

**Try it with sample data**, on any machine and without touching your system:

```bash
python run.py --demo --simulate --data-dir /tmp/peersive-demo
```

| Flag | Meaning |
|---|---|
| `--demo` | fill 45 days of sample data |
| `--simulate` | scripted activity, no operating-system access |
| `--port N` | use another port (default 5000; the extension must match) |
| `--no-browser` | do not open a browser |
| `--data-dir PATH` | keep data somewhere else |

**Install on Windows (recommended).** Download `Peersive-Setup-<version>.exe` from the [Releases](../../releases) page and run it. It installs for your user (no administrator rights), adds
**Peersive to the Start menu and Windows search**, offers a desktop icon and an optional "start when I sign in", and registers an uninstaller under **Settings → Apps → Installed apps**.
Your data stays in `%APPDATA%\Peersive`; uninstalling asks whether to delete it too. A portable zip (no installer) is attached to each release as well. Details in [docs/BUILDING.md](docs/BUILDING.md).

**Keeps running when you close the window.** Closing the window hides Peersive to the system tray, so tracking and blocking carry on. Right-click the tray icon to open it again or to quit
(that is also where *Start with Windows* is). After a restart or a quit, nothing is tracked until you start Peersive and sign in, because the data key is not available before that.

**Platform notes.** Linux (beta) works on X11 and on Hyprland, Sway, KDE and GNOME Wayland sessions (see docs/BUILDING.md). Idle time needs `xprintidle` on X11. macOS asks for Accessibility permission. The on-screen popup needs Tk (`sudo apt install python3-tk`);
without it Peersive uses system notifications.

**Browser extension (recommended).** Load `browser-bridge/` as an unpacked extension in Chrome or Edge and paste the token from Settings → Browser extension. See the [feature tour](docs/FEATURES.md#browser-extension).

## Privacy and security

- **Your password is never stored**, not even as a hash. A random 256-bit data key is kept only *wrapped* (AES-256-GCM) by a key derived from your password with scrypt.
- **The database is encrypted on disk** with SQLCipher (AES-256), including its write-ahead log. Uploaded pictures are encrypted too (AES-256-GCM).
- **Recovery key.** Shown once. It is the *only* way back in if you forget the password, because nobody can reset it for you.
- **Rate-limited sign-in** (up to 5 minutes after 5 wrong tries); a wrong username and a wrong password give the same answer.
- **Local only.** The server binds to `127.0.0.1`, checks `Host` and `Origin`, and uses an HttpOnly, SameSite=Strict session cookie. Nothing is uploaded.

What this does **not** do:

- While Peersive runs, the data key is in memory. Encryption protects files at rest (a copied folder, a stolen laptop, a backup), not a computer that is already compromised.
- Signing out locks the window, **not** tracking or blocking. After a restart nothing is tracked until you sign in. Because of the background mode, closing the window does not stop tracking either; quit from the tray icon.
- Exports, backups, PDF reports and the recovery-key file are **not** encrypted.
- Forgotten password **and** lost recovery key means the data cannot be recovered. That is the point.
- The design has been covered by automated tests but **has not been independently audited**.

Report vulnerabilities privately: see [SECURITY.md](SECURITY.md).

## Documentation

| | |
|---|---|
| [Feature tour](docs/FEATURES.md) | every tab, with screenshots |
| [Architecture](docs/ARCHITECTURE.md) | modules, request flow, security model, frontend, packaging |
| [Predictions and Model Lab](docs/PREDICTIONS.md) | the twelve models and how they are tested |
| [Colab notebooks](notebooks/README.md) | one notebook per algorithm, all loading one sample csv  |
| [API reference](docs/API.md) | every route (generated by `scripts/gen_api_docs.py`) |
| [Plugins and the events API](docs/PLUGINS.md) | bring in your own data, add category rules, packs and reactions |
| [Phone beta](docs/PHONE.md) | open Peersive on your phone, send phone app time (Tasker, MacroDroid, Shortcuts) |
| [Building and installing](docs/BUILDING.md) | the Windows installer, uninstalling, where your data lives, platform notes |
| [Changelog](CHANGELOG.md) | what changed in each version |
| [Contributing](CONTRIBUTING.md) | setup, checks, guidelines |

## Project layout

```
launcher.py        the program: splash + window + server (what Peersive.exe runs)
installer/         Inno Setup script for the Windows installer
run.py             start the server only
server/            Flask backend: tracking, enforcement, auth, wellbeing, reports
server/ml/         on-device prediction models, one file per model
web/               the built React app (what the server serves; committed)
web-src/           React 18 + Vite source (only needed to change the interface)
browser-bridge/    Chrome / Edge extension
packaging/         splash and icon; peersive.spec is the PyInstaller recipe
scripts/           developer scripts (API docs, model validation, notebook builder)
notebooks/         twelve Google Colab notebooks (one per algorithm) and the sample csv they load
tests/             pytest suite; tests/e2e has Playwright click-through scripts
docs/              documentation and screenshots
```

## Status and known limitations

Peersive is a young project. Please read this before relying on it.

- **Best tested on Linux** (simulated activity, headless Chromium with the extension, and 200 automated tests, including 36 for sign-in and encryption).
  The **Windows and macOS** code paths (window tracking, closing apps, idle time) are written but have had much less testing. The tray icon (background mode) is Windows and Linux only; macOS quits on close. **macOS, the Linux Wayland tools and the phone connection are beta**: checked against recorded tool output and simulated events, not on real Mac, Wayland or Android devices. Reports from those systems are the most useful contribution right now.
- **The Windows installer and `.exe` have not been run by hand by the author.** The same packaging was built and run as a Linux binary; the GitHub workflow smoke-tests the exe on a Windows runner.
- **Predictions are statistics on your own history**, not promises, and several need a few weeks of data. The break point in Smart Breaks is a simple statistic, not a trained model.
- Without the browser extension the website is guessed from the window title, which can miss some sites. Keyword validation rejects obvious nonsense but cannot know every word.
- The 3D forest was checked with software WebGL, not on a real GPU. The 2D pixel worlds were checked in headless Chromium (keyboard, click-to-walk and portals), not on a real phone.

## Contributing

Issues and pull requests are welcome; start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE).
