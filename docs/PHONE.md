# Peersive on your phone (beta)

Two separate things, and you can use either or both:

1. **See Peersive on your phone**: open your Peersive (running on your computer) in the phone's browser, installed like an app.
2. **Send your phone's app time to Peersive**, so the charts, forest and limits include it.

There is no native Android or iPhone app yet. This is the way that works today, built from the web app and an automation app you may already have.

## 1. See it on your phone

1. On the computer: Settings → Phone & plugins → switch on **Let my phone reach Peersive**, then quit Peersive from the tray icon and start it again. (Or start it with `--lan`.)
2. Scan the QR code with the phone's camera. Both must be on the same Wi-Fi. Sign in with your normal Peersive password.
3. **Android (Chrome)**: menu → *Install app* / *Add to Home screen*. **iPhone (Safari)**: Share → *Add to Home Screen*.

Things to know:

* Over a normal home network the page is plain `http`. That works, but the connection is **not encrypted** and the phone cannot cache the app offline (browsers only allow that over `https`). Use it on a network you trust.
* The computer has to be on and Peersive running, since that is where your data lives.
* Away from home: use a private network such as [Tailscale](https://tailscale.com) on both devices (its `https://` addresses give you the full installable app) rather than opening your router to the internet. Do not expose Peersive to the public internet.
* Turn it off any time with the same switch; it takes effect the next start.

## 2. Send your phone's app time

Make a token (Settings → Phone & plugins → **Make a token**, name it after the phone). Then give your automation app two jobs. Replace `ADDRESS` with the address under the QR code and `TOKEN` with your token.

* **When an app opens** → `POST ADDRESS/api/ingest/events`, header `Authorization: Bearer TOKEN`, header `Content-Type: application/json`, body
  `{"device":"My phone","event":"open","app":"%APPNAME"}`
* **When the screen turns off** → same address and headers, body
  `{"device":"My phone","event":"screen_off"}`

Peersive pairs them into minutes. An app left open with no later event counts for at most 3 hours.

### Android: Tasker

Profile → Event → *Variables → Application* (or *Display Off*), Task → *Net → HTTP Request*: Method POST, URL as above, Headers `Authorization: Bearer TOKEN` and `Content-Type: application/json`, Body as above using `%app_name` or `%newapp`.

### Android: MacroDroid

Trigger *Application Launched* (all apps) → Action *HTTP Request*, POST, the URL, Content type `application/json`, Request body `{"device":"My phone","event":"open","app":"{app_name}"}` and the Authorization header. Add a second macro with trigger *Screen Off* for `screen_off`.

### iPhone: Shortcuts

Shortcuts → Automation → *App → Is Opened* (choose the apps you want to count) → *Get Contents of URL*: POST, JSON body with `event` `open` and `app` set to the app's name. Add a *Device Lock* automation that posts `screen_off`. iOS only lets Shortcuts react to apps you choose, and some automations ask for confirmation unless you allow "Run immediately".

### Test it from any computer

```bash
curl -X POST ADDRESS/api/ingest/events -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" \
  -d '{"device":"My phone","events":[{"app":"Instagram","duration_sec":900}]}'
```

The row appears in Activity marked with the device name. Full event format: [PLUGINS.md](PLUGINS.md).

## What the beta does not do

* No automatic app tracking by itself: it depends on your automation app, and Android/iOS limits on what those can see.
* Phone and computer time are **added**, so using both at once counts twice.
* No blocking on the phone: Peersive can show and count phone time, but cannot stop an app there.
* Not yet tested on a wide range of phones. Please report what you find.
