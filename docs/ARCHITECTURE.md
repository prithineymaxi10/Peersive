# Architecture

Peersive is a local web app. A Python process tracks what you do, stores it in an encrypted database and serves a React interface on `127.0.0.1`.
Nothing leaves the computer.

```
 ┌────────────────────────── one process (python run.py / Peersive.exe) ──────────────────────────┐
 │                                                                                                │
 │  tracker thread ──► db (SQLCipher) ◄── Flask API (server/app.py) ◄── React UI (web/)           │
 │   1 sample/second        ▲                 ▲   ▲                       browser or WebView2     │
 │   idle, focus, limits    │                 │   └── SSE event stream (blocks, limits, breaks)    │
 │   breaks, forest         │                 └────── browser extension (active tab address)     │
 │        │                 └── ml/ (scikit-learn models, trained on your own history)            │
 │        └──► enforce.py ─► closes apps / moves tabs ─► popup_host.py (small Tk helper process)  │
 └────────────────────────────────────────────────────────────────────────────────────────────────┘
```

## Backend (`server/`)

| Module | Job |
|---|---|
| `app.py` | Flask app factory (`create_app`) and every route. A `before_request` guard checks the `Host` and `Origin` headers and the session. |
| `auth.py` | Account, scrypt-wrapped data key, recovery key, sessions, sign-in rate limit. Calls the `on_unlock` hooks when the key becomes available. |
| `db.py` | SQLCipher connection, schema and migrations, settings, small `rows/one/run` helpers. Raises `Locked` if there is no key. |
| `boot.py` | Starts tracking and other services **after** sign-in, because the database cannot be read before that. |
| `tracker.py` | Samples the active window each second and stores contiguous segments, split at every hour boundary so SQL aggregation is exact. |
| `desktop.py` | Background mode: tray icon, what happens when the window is closed, "Start with Windows". |
| `osdep.py` | The only place with operating-system specific code (active window, idle time, closing apps). Guarded so tests run everywhere. |
| `context.py`, `appnames.py`, `categories.py` | Turn a window or URL into an app, a site and a category; canonical app names so limits agree with real processes. |
| `enforce.py`, `validate.py`, `notifier.py`, `popup_host.py` | Block rules, limits, input validation, notifications and the always-on-top popup helper. |
| `focus.py`, `idle.py` | Focus sessions and idle (Away) detection. |
| `breaks.py`, `wellbeing.py`, `hydration.py` | Smart breaks, the wellbeing score, water logging. |
| `timemachine.py`, `reports.py`, `analytics.py` | Day comparison and heatmaps, PDF reports (ReportLab), aggregated statistics. |
| `forest.py`, `wisdom.py`, `demo.py` | The ecosystem model, quotes and stories, demo data. |
| `ml/` | One file per prediction model plus the framework in `__init__.py`. See [PREDICTIONS.md](PREDICTIONS.md). |

### Request flow

1. The browser calls `/api/...`. `guard()` rejects a `Host` that is not `127.0.0.1`/`localhost`, and rejects any mutating request whose `Origin` differs from `Host`.
2. Routes outside a small public set (`/api/auth/*`, `/api/health`, `/api/block-info`) need the `peersive_session` cookie. `/api/ingest/tab` uses the extension token instead.
3. Routes read and write through `db.py`. Long-running work (tracking, model training) runs in background threads, never in a request.
4. Live changes (a block, a limit reached, a break nudge) are published on an in-process event bus and pushed to the UI over Server-Sent Events.

The generated route list is in [API.md](API.md) (`python scripts/gen_api_docs.py` rebuilds it from the Flask URL map).

### Data and security model

- **At rest:** SQLCipher (AES-256) with the write-ahead log; uploads use AES-256-GCM.
- **Keys:** a random 256-bit data key is stored only *wrapped* (AES-256-GCM) by a key scrypt derives from the password, and again by the recovery key. The password is never stored.
- **In memory:** the data key lives in process memory while signed in. Signing out locks the interface, not tracking.
- **Before sign-in:** if Peersive starts with the computer and you have not signed in yet, it still counts the time. Each finished stretch is sealed to a public key (X25519 with AES-256-GCM) and appended to `spool.dat`. The matching private key is derived from your data key, so nothing in that file can be read until you sign in, when it is filed into the database and the file is emptied. The file holds no more than 8 MB.
- **Network:** binds to `127.0.0.1`; no telemetry, no cloud calls. The details and limits are in [SECURITY.md](../SECURITY.md).

### Threads

- **Tracker** (one thread, 1 s tick): window → segment → flush every 10 s; also drives idle, focus, limits, breaks and the forest.
- **ML trainer**: retrains when data changes, at most every 30 minutes, and on request from Model Lab.
- **Popup helper**: a separate process, so a Tk problem can never stall tracking.

## Frontend (`web-src/`, built into `web/`)

React 18 + Vite, HashRouter (so the Flask server needs no route fallbacks). `npm run build` writes to `../web`, which is committed so people can run Peersive without Node.

- `src/App.jsx`, `nav.js`: shell, sidebar, top bar, command palette (`Ctrl+K`).
- `src/pages/`: one file per tab (Overview, Activity, Insights, Time Machine, Focus, Blocklist, Limits, Notebook, Wellbeing, Hydration/Water, Forest, Daily, Model Lab, Settings).
- `src/components/`: shared pieces (pickers, charts, cards, overlays); `src/forest/`: the three.js island and the 2D scene; `src/auth/`: sign-in and set-up screens.
- `src/store.jsx`, `api.js`, `hooks.js`: state, the fetch wrapper and the event stream.
- Styling: CSS custom properties (design tokens) in `base.css`; `vibrant.css`, `features.css`, `wellbeing.css`, `ml.css`, `charts.css`, `pages.css` layer on top.

## Browser extension (`browser-bridge/`)

Manifest V3. Reports only the active tab's address to `http://127.0.0.1` with a token, and draws the countdown notice on a blocked page. It cannot close a tab, so the flow moves the tab to Peersive's block screen.

## Packaging

`launcher.py` shows a native splash, starts the server (on the next free port if the default is taken), then opens a window (Edge WebView2 via `pywebview`; falls back to the browser plus a small *Open / Quit* window).
`peersive.spec` is the PyInstaller recipe with explicit hidden imports and data files. Closing the window only hides it to a tray icon (`server/desktop.py`), because tracking and blocking run in the server process, not in the window. In the packaged program user data lives in `%APPDATA%\Peersive` (or the platform equivalent from `server/config.py`), never inside the program. See [BUILDING.md](BUILDING.md).

## Tests

`tests/` holds the pytest suite (authentication and encryption, endpoints, enforcement, features, ML, launcher, wellbeing/breaks/reports). Tests use throw-away databases and synthetic data (`tests/conftest.py`). `tests/e2e/` has Playwright scripts that click every control and exercise the model cards.
