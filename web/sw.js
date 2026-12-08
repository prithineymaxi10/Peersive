/* Peersive service worker: keeps the app's own files (not your data) so it opens instantly and shows a calm
   offline page when the computer running Peersive is not reachable. Nothing under /api is ever stored. */
const V = "peersive-shell-v1";
const SHELL = ["/", "/manifest.webmanifest", "/icon-192.png", "/favicon.svg"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(V).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== V).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.startsWith("/api/")) return;
  e.respondWith(fetch(e.request).then((r) => { if (r.ok && (u.pathname.startsWith("/assets/") || SHELL.includes(u.pathname))) { const copy = r.clone(); caches.open(V).then((c) => c.put(e.request, copy)); } return r; })
    .catch(() => caches.match(e.request).then((hit) => hit || (e.request.mode === "navigate" ? new Response(
      "<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'><body style='font:16px system-ui;display:grid;place-content:center;height:100vh;text-align:center;background:#0B0F1A;color:#fff'><div><h2>Peersive can't reach your computer</h2><p style='opacity:.7'>Check that it is on, that Peersive is running, and that your phone is on the same Wi-Fi.</p><button onclick='location.reload()' style='font:inherit;padding:10px 18px;border-radius:10px;border:0'>Try again</button></div>",
      { headers: { "Content-Type": "text/html" } }) : Response.error()))));
});
