# Bringing your own data in, and extending Peersive

There are three ways in, from simplest to most powerful. None of them sends anything off your computer.

| Way | You write | Good for | Needs switching on? |
|---|---|---|---|
| **HTTP events** (`POST /api/ingest/events`) | any script, phone automation, `curl` | phones, other computers, cron jobs | no, you just make a token |
| **Events folder** (`<data folder>/inbox/*.jsonl`) | a file with one JSON event per line | programs that cannot make web requests | no, always on |
| **Python plugins** (`<data folder>/plugins/*.py`) | a small Python file | new data sources, category rules, blocking packs, reacting to events | **yes**: Settings → Phone & plugins → Python plugins |

Settings → **Phone & plugins** shows both folders and your tokens. The Peersive data folder is where your database lives (see *Settings → Your data*).

## The event format

One event is a JSON object. A batch is `{"events": [ ... ]}`, optionally with a shared `"device"`. At most 500 events per request.

```json
{
  "app": "Kindle",                  // an app name, or...
  "website": "news.ycombinator.com", // ...a site (one of the two is required)
  "duration_sec": 1800,             // or give "start" and "end" instead
  "ts": "2026-11-26T09:30:00",      // when it started (ISO time or unix seconds/milliseconds). Default: now minus the duration
  "title": "Reading",               // optional, shown in Activity
  "category": "Education",          // optional. If left out Peersive picks one from its dataset and your own rules
  "device": "E-reader",             // optional name shown in Activity
  "id": "book-42-2026-11-26"        // optional. Sending the same id again is ignored, so retries are safe
}
```

What Peersive checks, so a buggy script cannot wreck your charts: a single event counts for at most 12 hours; events in the future (more than 5 minutes) or older than 400 days are refused; events spanning an hour boundary are split at the hour; bad events are reported back in `rejected` and the good ones in the same batch are still stored.

## 1. HTTP events

1. Settings → Phone & plugins → **Make a token**. Copy it, it is shown once. Tokens look like `pv_…` and only a hash is stored.
2. Send events:

```bash
curl -X POST http://127.0.0.1:5000/api/ingest/events \
  -H "Authorization: Bearer pv_YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"app":"Kindle","duration_sec":1800,"device":"E-reader"}'
# {"ok":true,"added":1,"seconds":1800,"rejected":[],"rejected_count":0}
```

Use your own address and port (Settings shows them). The token only works for this endpoint, it cannot read your data. Peersive must be running and signed in, otherwise you get `503`. A bad token gets `401`.

### Open / close events (for phones)

Phone automation apps can usually say only "this app opened" and "the screen turned off", not "this was used for 12 minutes". Send those and Peersive does the arithmetic:

```json
{"device": "Pixel 8", "event": "open",       "app": "Instagram"}
{"device": "Pixel 8", "event": "screen_off"}
```

An `open` starts a session for that device. The next `open`, `close`, `screen_off` or `lock` ends it and stores the time. A session that is never closed counts for at most 3 hours, so a forgotten phone does not invent a day of use. See [PHONE.md](PHONE.md).

## 2. The events folder

Append lines like the ones above (one JSON object per line) to any `*.jsonl` file in the `inbox` folder. Every 20 seconds Peersive reads files that have not been touched for 2 seconds, stores the good lines, and moves the file to `inbox/done/`.

```bash
echo '{"app":"Blender","duration_sec":5400,"category":"Design & Creativity"}' >> "$PEERSIVE_DATA/inbox/blender.jsonl"
```

## 3. Python plugins

A plugin is a single `.py` file in the plugins folder with a `register(api)` function. It runs with the same rights as Peersive, so switch plugins on only for files you wrote or trust. Files starting with `_` are ignored. If one plugin fails, it is shown with its error and the others keep running. **Reload** in Settings applies changes without restarting.

```python
def register(api):
    api.set_title("My plugin")
    api.add_category_rules({"jira.mycompany.com": "Business"})
    api.on("block", lambda e: api.log("blocked " + e.get("name", "")))
    api.add_source(poll, every=300)
```

| Call | What it does |
|---|---|
| `api.set_title(text)` | The name shown in Settings. |
| `api.log(text)` | A line in "Plugin messages" in Settings. |
| `api.add_category_rules({name: category})` | Says which category an app, site or window label belongs to. Your own rules in Categories still win. |
| `api.add_pack(key, title, keywords, description="", icon="tag")` | A blocking pack, listed in Blocklist → Packs. Keywords are 3+ letters and match like the built-in packs. |
| `api.add_source(fn, every=300)` | Calls `fn()` every `every` seconds (30 at least). It returns a list of events in the format above. Give each event an `id` so nothing is stored twice. Rows are marked `plugin:<file name>`. |
| `api.on(kind, fn)` | Calls `fn(event_dict)` when something happens. |

Events you can react to: `usage` (new usage stored from outside), `block`, `limit`, `focus_start`, `focus_end`, `idle`, `break`, `info`. A callback that raises is recorded as the plugin's error and never affects Peersive.

Examples to copy are in [`plugins/examples/`](../plugins/examples): custom rules and a pack, a CSV file as a data source, and a webhook on block and focus end.

## Limits

* Plugins are not sandboxed. Treat them like any program you run.
* Plugins are Python only, and loaded at start and on Reload.
* Peersive does not merge or de-duplicate time between devices: phone minutes and computer minutes are added. If you use both at once, totals can overlap.
* The data model has `source` (where a row came from) and `device`; there is no per-source charts page yet, Activity shows the device name.
