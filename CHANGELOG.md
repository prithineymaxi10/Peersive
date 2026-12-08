# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [2.9.5] - 2026-12-01

### Fixed
- **Screen time was not counted from the moment the laptop was opened.** Two gaps caused it. Start-at-sign-in was off by default, so Peersive was not even running unless you opened it, and time counted before you signed in lived in memory only, so a shutdown lost it.
  - The installed app now switches on **Start with Windows** the first time it runs, and the installer ticks that option by default. You can turn it off in Settings or from the tray icon, and that choice is remembered.
  - Time counted before you sign in is now saved in small pieces to an **encrypted file** (`spool.dat`) and filed into your data the moment you sign in, even after a restart or a power cut. It can only be opened with your data key, so nothing in it is readable before you sign in.

### Known limits
- A sudden power cut can lose up to 30 seconds of the stretch in progress.
- Blocking still starts only after you sign in, because it needs your blocklist.

## [2.9.4] - 2026-11-29

### Added
- **"Allow only during these times" for blocklist schedules.** Until now a schedule could only say when something is blocked. A rule can now say when it is *allowed*: for example Instagram usable from 19:10 to 19:15 and blocked the rest of the day. Pick the mode in the schedule editor, on a new rule or an existing one. Days you do not pick are blocked all day. The list shows "Allowed now · blocked again today 19:15" or "Blocked now · allowed again tomorrow 19:10", and the block screen says "Allowed only 19:10–19:15". Existing schedules are unchanged (they stay "block during").

### Fixed
- CI: the test jobs failed on a clean machine because `nbformat` and `pandas`, which two notebook tests need, were missing from `requirements-dev.txt`. Added.
- CI: one test, `test_feedback_is_recorded_when_items_are_saved_skipped_and_seen`, used fixed item numbers and failed on the days when that item was also the day's daily pick (for example 1 December). It now picks items that are not today's.
- Dependabot opened a pull request for every dependency at once. It now runs monthly, groups updates, and skips major-version jumps (React 19, Vite 8 and the like) that need manual work.

### Changed
- The "next change" time shown on scheduled rules is now worked out the same way for both modes.

## [2.9.3] - 2026-11-28

### Fixed
- **Screen time was not counted when Peersive was not signed in.** Tracking started only after you signed in, so if the app was started with Windows, restarted, or you closed it and opened it again, everything done before sign-in was lost. Peersive now watches the front window from the moment it starts, keeps that time in memory only (nothing is written while the data is locked), and adds it to today as soon as you sign in. It respects "Track screen time" being off, and a toast says how much was added. Blocking and your own settings still begin at sign-in, because they need your data.
- **Closing the window could quit Peersive when the tray library was missing.** `pystray` was only in the build requirements, so a copy run from source had no tray icon and closing the window quit everything. It is now in `requirements.txt`.
- Closing while signed out no longer raises an error on the way out.

### Known limits
- Time counted before sign-in uses the window title for the website (the browser extension needs your data to report tabs) and does not store titles. If the program is quit before you sign in, that time is lost.

## [2.9.2] - 2026-11-26

### Added
- Settings → Phone & plugins now checks that Peersive really accepts connections at the address on the QR code. If it does not (for example an older copy that only listens on this computer is still running), it says so and shows the running version, instead of showing a QR code that leads to "refused to connect".

## [2.9.1] - 2026-11-26

### Fixed
- **Phone access never turned on in the desktop app.** The packaged launcher always listened on this computer only, so switching on "Let my phone reach Peersive" had no effect and the QR code never appeared. It now follows the switch (and `--lan`) like `run.py` does. A test guards it.
- **The phone address could come back empty** on some Windows setups. Peersive now finds the Wi-Fi address several ways, and Settings says so if it truly has none.
- Clearer wording after switching phone access on or off (quit completely, then reopen).

## [2.9.0] - 2026-11-26

### Added
- **Plugins and a way to bring in your own data.** Three routes, none of which send anything off your computer: a token-protected HTTP endpoint (`POST /api/ingest/events`) for phones, scripts and other computers; an always-on **events folder** (drop `*.jsonl` files in, Peersive reads and files them); and **Python plugins** (off until you switch them on) that can add data sources, category rules and blocking packs and react to blocks, limits, focus sessions, idle and breaks. Events are checked the same way whatever the route (12 hour cap per event, no future or very old times, split at the hour, repeat ids ignored), and each plugin fails on its own without affecting Peersive. Rows keep their `source` and a new `device` name, shown as a chip in Activity. See `docs/PLUGINS.md` and `plugins/examples/`.
- **Settings → Phone & plugins**: make and revoke API tokens (shown once, stored as a hash), see which devices have reported, switch plugins on and reload them, see load errors and plugin messages, and find the events folder.
- **Phone and tablet (beta).** Let devices on your Wi-Fi open Peersive (a QR code and address in Settings, or `--lan`), install it to the home screen (web app manifest and icons), and send phone app time through Tasker, MacroDroid or iOS Shortcuts using simple open / screen-off events that Peersive turns into minutes (an app never closed counts for at most 3 hours). See `docs/PHONE.md`.
- **macOS and Linux (beta).** Linux foreground-window detection now works on Wayland and X11: Hyprland, Sway, i3, KDE (kdotool), GNOME (with the Window Calls extension), xdotool and xprop, with the choice and its limits explained in Settings. **Start Peersive when I sign in** for Windows, macOS (LaunchAgent) and Linux (autostart entry), starting quietly in the tray. A macOS app bundle in the PyInstaller spec, `packaging/linux/install.sh` with a desktop entry, and a GitHub Actions workflow that builds the Mac and Linux packages.

### Changed
- Peersive still listens on this computer only unless you turn on phone access. The sign-in password applies to every device.

### Known limits
- The Mac and Linux builds, the CI workflow and the phone flow were tested with simulated and recorded inputs here (parsers against real tool output formats), not on real Mac, Linux or Android devices. Treat them as beta.
- Over plain-HTTP Wi-Fi the connection is not encrypted and the phone cannot cache the app; use a trusted network or Tailscale.
- Phone time is added to computer time, so using both at once can count twice. Peersive cannot block apps on a phone.

## [2.8.0] - 2026-11-26

### Added
- **Screen-time summary on Activity.** Pick Today / 7 / 30 / 90 days and see the total (with the change against the period before), time per active day, productive share, busiest hour, a day-by-day stacked chart, where the time went by category and your top apps and sites. Click any category or app to filter the session log below it. Backed by a new `GET /api/screentime`.
- **A much bigger Forest map.** Every pixel-world map is now 72 x 48 tiles (about 3.1x the area), with proportionally more trees, flowers, rocks, ponds, buildings and chests, and a wider view (384 x 240, drawn in correct proportions instead of slightly stretched). A **mini-map** shows the whole world, your position and the camera frame. All seven worlds are checked to be fully walkable.
- **~2,000 more sites and apps** in the screen-time category dataset (now about 11.7k names): Indian and global shopping, finance and trading, news and sports, learning sites, dev tools and docs, design and video tools, and many process names. Source list in `scripts/catalog_extra.py`, merged by `scripts/extend_categories.py`.
- **12 more blocking packs** (22 in all, about 430 keywords): short videos, esports and game media, food delivery, news, sports and fantasy, music, messaging, forums, memes and gossip, anime and webcomics, dating, random chat, trading and crypto, torrents and piracy, gambling, adult content, AI chat toys and wishlists. Everyday words that would block innocent windows (for example "signal", "target", "shorts") are deliberately left out and a test keeps it that way.

### Changed
- Pack and category counts in the docs and Model Lab text now match the bigger datasets.

## [2.7.1] - 2026-11-25

### Fixed
- **Blocklist "Scheduled" now does what it says.** The schedule engine was fine, but you could not put an existing rule on a schedule: adding the same site again failed, and nothing let you edit a schedule afterwards. Now every row has **Schedule / Edit** with one-tap presets (Work hours, Evenings, Overnight, Weekends, All day), adding a listed site with a different schedule re-times it, and each scheduled rule shows **Blocking now · until 17:00** or **Waiting · starts tomorrow 09:00**. The Scheduled filter shows a count and a helpful empty state.
- **Notebook layout.** The helper card overflowed the page and clipped its Suggest button. The side column is now wide enough on large screens and drops under the page on smaller ones; nothing overflows at 1280, 1440 or 1920 px.
- **Settings on a phone** no longer scrolls sideways.

### Changed
- **The Notebook never names a feeling back at you.** No "Heavy", "Positive", "% sure" or tone bar. The page is still read behind the scenes, but all you see is a line of encouragement, a quote and a short story chosen to lift the rest of your day. The Daily page's reason reads "Chosen to go with what you wrote in your notebook".

## [2.7.0] - 2026-11-25

### Fixed
- **Sample data now really goes away.** Clearing it used to leave the animals, chests, bloom days, wins and Daily history that the forest had earned from it, so the Forest and Insights still looked full. Loading sample data now remembers what the forest held before, and clearing restores exactly that (older installs rebuild the forest from the data that is left). Every model is told to forget what it learned from the sample data.
- **A change on one screen now reaches all the others.** Logging +250 ml in Wellbeing updates the Forest (and the sidebar forest card, Overview and Daily) at once; clearing sample data refreshes every tab. Every successful change is announced on the live event stream, and each screen re-reads what it shows (a short delay merges a burst of changes into one refresh).

### Added
- **Notebook mood reader.** A sentiment model trained on public labelled text (10,000 posts, 10,662 review sentences, 5,000 neutral sentences) reads each page as negative, neutral or positive and the Notebook shows the tone, how sure it is, and **a quote and a story chosen for it** (a heavy page gets something steadying, a good page something that builds on it). The Daily page does the same from the pages you wrote today or yesterday. Once you rate your mood on ten pages it also learns your own scale. Details and numbers: [docs/SENTIMENT_REPORT.md](docs/SENTIMENT_REPORT.md); the 13th Colab notebook shows every step.
- **Model Lab shows where each model learns from**: *Pretrained + you* (mood reader, app categorizer) or *Learns from you* (all the others).
- **New logo**: a shield (protects your time) around a time ring (tracking, focus, insights) with a leaf growing from it (forest, wellbeing, notebook). One master drawing, `branding/peersive-logo.svg`, builds every icon (app, tray, browser extension, installer, favicon): `python packaging/make_assets.py`.
- **A fuller Windows installer wizard**: welcome page, licence, **choose the install folder**, Start menu folder, tick-boxes for the **desktop shortcut**, Start menu entry and start-with-Windows, ready page, and an **uninstaller** (Settings → Apps, Start menu, install folder) that offers to keep or delete your data. The wizard shows the new logo.
- `tests/test_reset_bus_sentiment.py`.

### Changed
- `requirements.txt` adds `vaderSentiment` (MIT licence word list, used by the mood reader); the Windows build bundles it and the model file.

## [2.6.0] - 2026-11-22

### Added
- **A 2D pixel-art forest, like a Game Boy Advance adventure.** The Forest page opens a 240x160 pixel world you walk around (arrow keys or WASD, click to walk, Space/Enter to talk, on-screen d-pad on touch screens) with day/night, weather, seasons and particles.
- **Seven worlds** (Sunny Meadow, Whispering Woods, Mirror Lake, Sun Dunes, Amber Hills, Frost Peaks, Starlight Isle). Forest points open them one by one; glowing gates join them; a world map lists chests and residents.
- **21 treasure chests** (three per world) that open by themselves when you reach a stat target, each worth 15 forest points, **18 new residents** that live in the worlds (on top of the 23 animals) and new badges (Treasure hunter, Explorer, Calm month).
- **A sky that follows your day.** Fresh, bright, clear or gloomy depending on how much of today's screen time is distracting and whether you passed your goal. A new `calm_days` stat counts days within your goal.
- `VALIDATION_REPORT.md`: the full before/after validation of every model, the test counts and the honest limits.
- `tests/test_worlds.py`; the e2e scripts now open the pixel view.

### Changed (more accurate predictions, found by measuring every model on eight sample histories)
- **Forecasts** use *median* "typical day" baselines (days are skewed, so the median beats the mean) and compare six models (a tree ensemble shrunk towards the typical day, a tree ensemble, gradient boosting, histogram boosting, extra trees, ridge) with four simple rules. Both the model and the rule are chosen on training days only; the result is reported on unseen days.
- **Distraction risk** adds recent-frequency features, a stronger baseline (smoothed event frequency) and a tree-ensemble / random-forest / logistic-regression contest.
- **Unusual days** now uses Local Outlier Factor: on planted odd days it catches about 99% (was about 85%) with about 7% false alarms (was about 14%).
- **Forest growth** blends six pace estimators (including a recency-weighted average and a typical-week median).
- **Daily taste** chooses the strength of its starting belief by walk-forward error on the earlier half of the reactions.
- **Notebooks** 1, 2, 3, 6, 11 and 12 are now *bake-offs* that mirror these algorithms step by step and show every candidate's score; file names changed to match.

### Fixed
- `scripts/build_notebooks.py` no longer deletes a notebook when its source is not registered.

## [2.5.0] - 2026-11-21

### Added
- **One shared sample csv** (`notebooks/data/peersive_sample_data.csv`: 120 days of usage, focus sessions, water, notes, reactions, limits and goals, one row per record) that every notebook loads, plus 9,703 labelled app names for the categorizer. `lab.export_csv()` / `lab.load_csv()` read and write the layout.
- **Twelve Google Colab notebooks** in `notebooks/`, one per prediction model and **organised by algorithm** (gradient boosting, logistic regression, Isolation Forest, k-means, TF-IDF + SVM, Markov chain, Thompson sampling...). Each is a plain, visible, step-by-step pipeline with **no hidden code**: load the csv, preprocess, train and predict, model accuracy, benchmark against a baseline (and against other algorithms where useful), stability over 1,000 resamples, predict right now, conclusion. They use only pandas, numpy, scikit-learn and matplotlib, ask for `peersive_sample_data.csv` on Google Colab, and have their results saved inside. Rebuild them with `python scripts/build_notebooks.py --run`.
- `scripts/validate_models.py`: trains all twelve models on several sample histories and prints how each does against its baseline (mean, spread, better/similar/worse, problems).
- `notebooks/README.md` and a validation table in `docs/PREDICTIONS.md`.

### Changed (model enhancements, found by validating every model)
- **Forecasts** (Overview, limits, water) choose between gradient boosting and ridge regression using the training days only; with a few weeks of data the simpler model often wins.
- **Distraction risk** chooses between boosting and logistic regression the same way (it was unstable on short histories).
- **Gateways** now smooths the "what comes after this app" table with a time-of-day back-off (strength picked on the training part only): top-3 accuracy 52% against 24% for guessing your most-used apps on sample data.
- **Focus fit** is tested by a rolling-origin backtest pooled over four forward steps instead of one 70/30 split, so the verdict no longer hinges on a handful of sessions. Stronger regularisation.
- **Forest growth** fits its trend on whole-week totals (daily numbers swing with weekdays and weekends), damps it, and now picks the method on earlier backtest weeks and reports it on later ones.
- **Unusual days** now has a baseline too (a total-screen-time-only check at the same false-alarm rate), so it gets a verdict instead of "n/a".
- Sample data is more realistic: distraction comes in streaks, people open the same app after another, drink at habitual times, and slowly build the focus habit. Water history is 60 days (was 30).

## [2.4.0] - 2026-11-19

### Added
- **A proper Windows installer** (`Peersive-Setup-<version>.exe`, built with Inno Setup). Installs per user without administrator rights, adds Peersive to the **Start menu and Windows search**, an optional **desktop shortcut** and an optional **start when I sign in**, a *Peersive data folder* shortcut, and an **uninstaller** under Settings → Apps → Installed apps that stops the program, removes everything it installed and asks whether to also delete your data (default: keep). Updating is running a newer installer over the old one.
- **Where your files are**: Settings → Your data shows the data folder and the program folder, with Open and Copy buttons. The tray menu has *Open data folder*.
- A portable zip of the same build is attached to each release.

### Changed
- The Windows program is now built as a **folder** (faster to start than a single file that unpacks itself every time). The GitHub workflow is renamed *Build Windows installer*; it installs the result on a Windows runner, checks the shortcuts and uninstall entry, starts it and uninstalls it.
- `build_windows.bat` builds the installer too when Inno Setup 6 is installed.

## [2.3.1] - 2026-11-19

### Fixed
- **Forest weather.** It opened on "clear skies" and a first glass of water could make it *drier*. Now the land is in drought until you have had water today (inside your waking day), every glass moves it toward rain, and keeping pace with your goal brings the rain. A good week no longer hides a dry day; it only slows the drying. Before your day starts, the land is judged by yesterday instead. New regression tests cover the climb from drought to rain.

## [2.3.0] - 2026-11-19

### Added
- **Guided set-up** after you create your account, replacing the old welcome pop-up. Seven short steps, each answer changes something real: your name (greetings), what you are here for (decides the first steps suggested), your waking day and screen-time goal, the sites you want blocked and what happens when one opens, smart breaks / eye rests / water goal, alert style and away detection, privacy choices (window titles, predictions, automatic sign-out) with a plain-words explanation of what is recorded, and theme and accent. A summary and tailored first steps finish it. **Skip set-up** is always available, and Settings → Appearance → *Run set-up again* reopens it with your answers filled in.
- Settings: your name and your waking day (break and water nudges now stay quiet outside it; they used to assume 06:00 to 23:00).
- A small refinement pass on the interface: focus rings, press feedback, scrollbars, blurred dialog backdrop, reduced-motion support.

### Changed
- **Greetings follow the computer's clock.** The sign-in screen now says Good morning, afternoon or evening (and shows the current date and time as your computer reports it); the Overview adds your name. Afternoon now starts at 12:00 and evening at 17:00; between midnight and 05:00 it says "Working late".
- The sample-data option is no longer part of set-up. It is still in Settings → Your data.

## [2.2.0] - 2026-11-19

### Added
- **Background mode.** Closing the Peersive window now hides it to the system tray instead of quitting, so tracking, blocking, limits and break nudges keep running. The tray icon opens the window again or quits Peersive. Its menu also has a *Keep running when the window is closed* switch (turn it off to get the old quit-on-close behaviour) and, on Windows, *Start with Windows*. Choices are kept in `launcher.json` in your Peersive data folder. There is no tray on macOS yet, so closing the window still quits there.
- Tests for the close-to-tray behaviour, the remembered choices and the Windows start-up entry (`tests/test_desktop.py`).

### Changed
- A second launch while Peersive is already running opens another window on it; closing that extra window does not stop the first.

## [2.1.0] - 2026-11-18

### Added
- **Smart Break Intelligence.** Learns from your last four weeks when your focus starts to slip and suggests the break you need: breathing when you are switching apps a lot, eye rests every 20 minutes, a stretch or walk when you are overdue. Falls back to 50 minutes until it has seen enough long stretches. Nudges are throttled and quiet at night and during focus sessions.
- **Quick breathe timer** and guided players for breathing (box, calm 5-5, 4-7-8, double sigh), stretches (neck, wrists, back, legs) and the 20-20-20 eye rest. Available from the top bar and the command palette.
- **Wellbeing** page replacing Hydration: a daily score, break log, water (the full hydration page), mood and sleep.
- **Time Machine**: compare any two days, with a "by this time yesterday" view and a plain-words verdict, plus year and month calendar heatmaps for eight measures.
- **PDF reports**: daily, weekly and monthly, made on your computer with ReportLab.
- Community files: license (MIT), security policy, contributing guide, code of conduct, issue and pull request templates, Dependabot, and a CI workflow.
- Screenshots, a demo animation and architecture and API documentation.

### Changed
- `/hydration` now redirects to the Water tab of Wellbeing.
- Internal files renamed to describe what they contain (`features.css`, `wellbeing.css`, `test_features.py`, `test_wellbeing_breaks_reports.py`).

### Fixed
- The password strength bar no longer leaves a large gap under weak and okay passwords.
- The close button on the daily quote and story is a proper round button.
- The top bar no longer runs off the right edge on 1280-pixel-wide windows.
- Weekly and monthly reports named the day with the highest productive *share* as "most productive"; they now use productive time.
- Time Machine's lightest and heaviest day no longer include today, which is unfinished.
- Removed unused imports and variables found by lint.

## [2.0.0] - 2026-11-16

### Added
- **Sign-in and encryption.** Accounts with a username and password; SQLCipher (AES-256) encrypted database, AES-256-GCM encrypted uploads, scrypt-wrapped data key, one-time recovery key, rate-limited sign-in, automatic sign-out, Host/Origin guard and an HttpOnly SameSite=Strict session cookie.
- **Packaged program.** `Peersive.exe` (PyInstaller, one file) with a native start-up splash and its own window; build scripts for Windows, Linux and macOS and a GitHub Actions workflow that builds and smoke-tests the Windows program.
- Responsive username display in the top bar and menus.

## [1.7.0]

### Added
- **A prediction model on every tab** (scikit-learn, on your computer only), each tested on unseen data against a plain baseline and honest about it. Model Lab page. See [docs/PREDICTIONS.md](docs/PREDICTIONS.md).

## [1.6.0]

### Added
- Ten more animals (23 in all), a food web with an ecosystem health score, land that changes with the animals, and seasons for the 2D and 3D forest.

### Fixed
- An out-of-range idle time is clamped to 1-120 minutes instead of silently turning idle detection off.

## [1.5.0]

### Added
- **Idle detection** with an Away state and a welcome-back message.
- **Daily quote or story** chosen from how yesterday went; saved favourites and a library.
- **3D forest** (low-poly island with weather, day and night, walking animals) with a 2D fallback.
- Notebook comfort panel, restyled dropdowns, a richer hydration page.

## [1.4.0]

### Added
- **Live block popups**: a small always-on-top card when something is blocked, with the same card style for limits, finished focus sessions, water reminders and new animals; falls back to a system notification.
- A vibrant theme and fixed blocklist dropdowns.

## [1.3.0]

### Added
- Canonical app names so limits, the blocklist and tracking agree about real apps.
- Notebook saving made explicit, hydration drink types and forecasts, forest quests and achievements, a Patterns section in Insights.

## [1.2.0]

### Added
- Notification centre, forest widget, keyboard shortcuts, command palette actions, weekly review, break choices for focus sessions.

## [1.1.0]

### Added
- Combined the ScreenTime tracker and the Distractor Blocker into one app, rebuilt the interface in React with light and dark themes and five accents, a notebook, hydration tracking and a living forest, validated blocklist input, and an on-page block notice with the browser extension.
