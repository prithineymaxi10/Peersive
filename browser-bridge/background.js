const DEFAULTS = { host: "http://127.0.0.1:5000", token: "", incognito: false };

async function cfg() { return { ...DEFAULTS, ...(await chrome.storage.local.get(Object.keys(DEFAULTS))) }; }

function showNotice(n) {
  const ID = "peersive-notice-root";
  document.getElementById(ID)?.remove();
  const host = document.createElement("div");
  host.id = ID;
  host.style.cssText = "all:initial;position:fixed;inset:0;z-index:2147483647;";
  const root = host.attachShadow({ mode: "closed" });
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const WHY = { focus: "During your focus session", blocklist: "On your blocklist", schedule: "Blocked on your schedule", limit: "Limit reached", session: "Session limit reached" };
  const redirect = n.redirect || "";
  const seconds = Math.max(0, +n.seconds || 0);
  const full = !!redirect;
  root.innerHTML = `<style>
    *{box-sizing:border-box} .wrap{font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#fff}
    .full{position:fixed;inset:0;display:grid;place-items:center;padding:24px;text-align:center;background:radial-gradient(1100px 700px at 50% 38%,#343f8c 0%,#181e44 48%,#070914 100%);animation:in .25s ease-out}
    .bar{position:fixed;top:16px;left:50%;transform:translateX(-50%);width:min(520px,calc(100vw - 32px));padding:14px 16px;border-radius:16px;background:#181e44;box-shadow:0 18px 44px rgba(0,0,0,.4);display:flex;gap:14px;align-items:center;animation:drop .3s ease-out}
    @keyframes in{from{opacity:0}to{opacity:1}} @keyframes drop{from{opacity:0;transform:translate(-50%,-14px)}to{opacity:1;transform:translate(-50%,0)}}
    .card{max-width:520px;display:flex;flex-direction:column;align-items:center;gap:14px}
    h1{margin:0;font-size:30px;line-height:1.15;letter-spacing:-.02em;font-weight:700;word-break:break-word} h2{margin:0;font-size:16px}
    p{margin:0;opacity:.9} .why{padding:4px 12px;border-radius:99px;background:rgba(255,255,255,.14);font-size:13px;font-weight:600}
    img{max-width:min(320px,80vw);max-height:200px;border-radius:14px;object-fit:cover}
    .ring{position:relative;width:84px;height:84px} .ring svg{transform:rotate(-90deg)} .ring b{position:absolute;inset:0;display:grid;place-items:center;font-size:30px;font-weight:700}
    .row{display:flex;gap:10px;flex-wrap:wrap;justify-content:center}
    button{font:inherit;font-weight:600;padding:10px 18px;border-radius:12px;border:1px solid rgba(255,255,255,.3);background:rgba(255,255,255,.1);color:#fff;cursor:pointer} button:hover{background:rgba(255,255,255,.2)}
    button.p{background:#fff;color:#181e44;border-color:#fff}
    .mark{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;background:linear-gradient(135deg,#5470ff,#17b8b0);flex:none;font-weight:800}
    .small{font-size:12.5px;opacity:.7}
  </style><div class="wrap">${full ? `<div class="full" role="alertdialog" aria-label="Blocked by Peersive"><div class="card">
      <div class="small">Peersive</div>
      <h1>${esc(n.site || "This site")} is blocked</h1>
      ${WHY[n.source] ? `<span class="why">${esc(WHY[n.source])}</span>` : ""}
      <p>${esc(n.message || "Back to what matters.")}</p>
      ${n.image && /^\/uploads\/[\w.\-]+$/.test(n.image) ? `<img alt="" src="${esc(new URL(n.image, redirect).href)}">` : ""}
      ${n.hobby ? `<p>Instead, ${esc(n.hobby)}.</p>` : ""}
      ${seconds ? `<div class="ring" aria-live="polite"><svg width="84" height="84"><circle cx="42" cy="42" r="37" fill="none" stroke="rgba(255,255,255,.18)" stroke-width="6"/><circle id="arc" cx="42" cy="42" r="37" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-dasharray="232.5" stroke-dashoffset="0"/></svg><b id="n">${seconds}</b></div><div class="small">Taking you out in <span id="s">${seconds}</span>s</div>` : ""}
      <div class="row"><button class="p" id="go">Leave now</button></div></div></div>`
    : `<div class="bar" role="status"><div class="mark">P</div><div><h2>${esc(n.site || "This site")} is on your blocklist</h2><p>${esc(n.message || "")}${n.hobby ? ` Instead, ${esc(n.hobby)}.` : ""}</p></div><button id="x" aria-label="Dismiss">Dismiss</button></div>`}</div>`;
  document.documentElement.appendChild(host);
  const done = () => host.remove();
  const go = () => { if (redirect) location.assign(redirect); else done(); };
  root.getElementById("go")?.addEventListener("click", go);
  root.getElementById("x")?.addEventListener("click", done);
  root.getElementById("go")?.focus();
  let left = seconds;
  const total = Math.max(1, seconds), arc = root.getElementById("arc");
  const t = setInterval(() => {
    left -= 1;
    if (root.getElementById("n")) root.getElementById("n").textContent = Math.max(0, left);
    if (root.getElementById("s")) root.getElementById("s").textContent = Math.max(0, left);
    if (arc) arc.style.strokeDashoffset = String(232.5 * (1 - Math.max(0, left) / total));
    if (left <= 0) { clearInterval(t); go(); }
  }, 1000);
  if (!full) setTimeout(() => { clearInterval(t); done(); }, Math.max(6, seconds) * 1000);
  if (full && !seconds) go();
}

async function handleNotice(tab, n, host) {
  const redirect = n.redirect && n.redirect.startsWith(host + "/blocked") ? n.redirect : null;
  const note = { ...n, redirect };
  try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: showNotice, args: [note] });
  } catch {
    if (redirect) setTimeout(() => chrome.tabs.update(tab.id, { url: redirect }).catch(() => {}), (n.seconds || 0) * 1000);
  }
}

async function report() {
  const { host, token, incognito } = await cfg();
  if (!token) return;
  let tabs;
  try { tabs = await chrome.tabs.query({ active: true, lastFocusedWindow: true }); } catch { return; }
  const tab = tabs[0];
  if (!tab || !tab.url || !/^https?:/i.test(tab.url)) return;
  if (tab.incognito && !incognito) return;
  if (tab.url.startsWith(host)) return;
  try {
    const res = await fetch(host + "/api/ingest/tab", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Peersive-Token": token },
      body: JSON.stringify({ url: tab.url, title: tab.title || "" }),
    });
    if (!res.ok) return chrome.action.setBadgeText({ text: "!" });
    chrome.action.setBadgeText({ text: "" });
    const { notice } = await res.json();
    if (notice) handleNotice(tab, notice, host);
  } catch {
    chrome.action.setBadgeText({ text: "!" });
  }
}

chrome.alarms.create("tick", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener(report);
chrome.tabs.onActivated.addListener(report);
chrome.tabs.onUpdated.addListener((id, info) => { if (info.status === "complete" || info.url) report(); });
chrome.windows.onFocusChanged.addListener(report);
chrome.runtime.onStartup.addListener(report);
chrome.runtime.onInstalled.addListener(report);
setInterval(report, 2000);
