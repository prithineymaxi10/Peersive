# Feature tour

A tab-by-tab guide. Screenshots are in [`docs/images`](images).

## First-run set-up
After you create your account, seven short steps: your name; what you are here for; your waking day and daily screen-time goal; sites to block and what happens when one opens; smart breaks, eye rests and water;
alert style, away detection and the daily quote; privacy (window titles, predictions, automatic sign-out) with a plain-words account of what is recorded; and theme and accent.
Every answer changes a real setting, and *Skip set-up* uses the defaults. Settings → Appearance → *Run set-up again* reopens it.
The greeting (Good morning / afternoon / evening) comes from your computer's clock, on the sign-in screen and on the Overview.

## Overview
Today at a glance: screen time, focus score (with a breakdown), productive and distracting time, top distractions, limits and goals, and a "Right now" card with time left on the current limit.
Warns when a limit is nearly used up. Shows a forecast for how the day will end ([predictions](PREDICTIONS.md)).

## Activity
A minute-accurate day ribbon (Away periods are grey bands), apps and sites ranked by time, categories, and unusual days.
Window titles are matched to canonical app names (`server/appnames.py`), so "WhatsApp.Root.exe" and "WhatsApp" are one app everywhere: tracking, limits and the blocklist.

## Insights
Trends, a weekday-by-hour heatmap (activity / productive / distracting), your sharpest and drift hours, consistency score, focus quality, what tends to come before a distraction, weekday split, category trends, Away statistics, and a copyable weekly review.

## Time Machine
Compare any two days side by side (today vs yesterday, vs last week), including "by this time yesterday" while today is still going, with a plain-words verdict
("Too early to say" until there are 30 minutes of data). The **Calendar** tab has year and month heatmaps for eight measures (screen time, productive, distracting, focus, focus score, water, blocks, wellbeing);
click a day to compare it with another. The lightest and heaviest day leave out today.
**PDF reports:** daily, weekly (Monday to Sunday) and monthly, made on your computer with ReportLab: key numbers, highlights, charts, top apps and sites, a wellbeing table.
The PDF is **not encrypted** (the footer says so). Names with non-Latin letters are left off the header because the built-in PDF font cannot draw them.

## Focus
Timed focus sessions with 5/10/15-minute break choices. Distracting apps and sites are blocked while a session runs. A model suggests which start time and length you tend to finish.

## Blocklist
Block websites, apps and keywords, only real ones: websites must be valid domains, apps must be running or previously seen, keywords must be plain words.
Suggestions appear as you type and rejections are explained. A blocked site shows a countdown notice on the page itself (with the browser extension; 0 to 15 seconds, default 5),
then the tab moves to Peersive's block screen. Any rule can run on a schedule in one of two ways: **Block during these times** (the default), or **Allow only during these times**, where the site or app is usable only inside the window and blocked at every other time, including on days you did not pick. A small always-on-top popup and a desktop notification appear too (Settings → Blocking: Popup / System / Both, with **Send a test**).

## Limits & goals
Daily limits per app, site or category, and weekly goals ("10 hours of deep work", "at most 7 hours of distraction"). Predictions say whether you will keep each one and suggest a limit you could keep.

## Wellbeing
- **Today:** a 0 to 100 score (water 30, eye rests 20, stretches 15, breathing 15, a walk 10, a mood check-in 10, each capped at its target).
- **Breaks:** Smart Break Intelligence. A *stretch* is screen time with no gap of 5 minutes or more; a logged break also cuts a stretch. From your last four weeks Peersive finds where your focus starts to slip and uses that as your break point (30 to 60 minutes; 50 until it has seen enough).
  It watches the last 15 minutes too: constant app switching or mostly distracting time suggests one minute of breathing instead of a walk. Eye rests every 20 minutes, water only when you are behind pace.
  Nudges are throttled (40 minutes apart, 25 for eyes), quiet outside 06:00 to 23:00 and during focus sessions unless you are well overdue. Switch it off to bring back the fixed-interval reminder.
- **Quick breathe:** the wind icon in the top bar or `Ctrl+K` → "Quick breathe". Box, calm 5-5, 4-7-8 and double sigh, for 1, 2, 3 or 5 minutes, with an orb and text cues. Stretch routines (neck, wrists, back, legs) and the 20-20-20 eye rest use the same player. Anything over 20 seconds is logged.
- **Water:** log drinks (tea, coffee and juice count by a hydration factor), log for an earlier time, undo, an hour-by-hour chart, statistics and tomorrow's forecast.
- **Mood and sleep** check-ins.

## Notebook

The page editor shows a **mood reader**: whether what you are writing sounds negative, neutral or positive (a pretrained sentiment model), how sure it is, and a quote and story that fit it. Daily uses the same reading of your latest page. See [SENTIMENT_REPORT.md](SENTIMENT_REPORT.md).
Ruled, grid, dotted or plain paper; serif, handwriting or mono; several pages per day, templates, prompts, checklists, tags, mood stickers, pinning, calendar, search, mood trend, streak, autosave
(about a second after you stop typing, on page switch, when the tab is hidden and on `Ctrl+S`), focus and zen mode, writing sprints, background sounds (rain, waves, fire, brown noise, generated in the browser),
and a sticky note with that day's numbers. Export everything, or one page, as Markdown.

## Forest
Your habits grow a living ecosystem. 23 animals unlock through goals met, focus sessions, water days, streaks, notebook pages and resisted distractions. A food web gives each animal a role
(pollinator, grazer, insect eater, pond life, hunter); an **Ecosystem** card shows a 0-100 health score. Water intake sets the weather: no water yet today means drought, every glass moves it toward rain, and keeping pace with your goal brings the rain.
A 3D low-poly island you can drag, zoom and photograph (needs WebGL; **2D** falls back), five seasons, daily quests, achievements and a timeline.

## Daily
The first time you open Peersive each day, a small card shows a quote or a short original story chosen from how yesterday went. Save favourites, browse the library. Quote attributions are widely quoted lines; the stories are original. Can be turned off in Settings.

## Model Lab
Status, sample size and score against the baseline for each of the thirteen on-device models, with *Retrain all*. See [PREDICTIONS.md](PREDICTIONS.md).

## Settings
Appearance (light/dark, five accents), tracking (idle time 1-120 minutes), blocking, predictions, security (password, recovery key, automatic sign-out), the browser-extension token, backup and export, and **where your files are** (data and program folders, with Open and Copy buttons).

## Running in the background
Closing the window hides Peersive to the system tray; tracking, blocking, limits and break nudges keep running. Right-click the tray icon:
**Open Peersive**, **Keep running when the window is closed** (switch it off to quit on close), **Start with Windows** (Windows only) and **Quit Peersive**.
Peersive tells you once, the first time you close the window. After a restart nothing is tracked until you sign in, because the data key does not exist before that; with *Start with Windows* the sign-in window opens by itself.
Not available on macOS yet (closing the window quits there).

## Everywhere
Command palette (`Ctrl+K`: pages, notebook search, actions), keyboard shortcuts (`?` lists them; `g` then a letter jumps to a page), a notification centre, a mobile layout, and a forest widget in the sidebar with a one-tap "+glass".

## Browser extension
1. Open `chrome://extensions` (or `edge://extensions`) and turn on Developer mode.
2. **Load unpacked** and choose the `browser-bridge` folder.
3. Open the extension and paste the token from Peersive → Settings → Browser extension (set the address if you changed the port).
   Private (incognito) windows are skipped by default. To track and block there too, tick **Allow in Incognito** on the extension's page in Chrome, then tick *Also track and block in private windows* in the extension's options.

It reports only the active tab's address to Peersive on this computer. It needs access to all sites so it can draw the warning on the page you are blocked from; it contacts nothing else.
Without it, the website is guessed from the window title, which can miss some sites.
