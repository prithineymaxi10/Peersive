export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function dur(sec) {
  sec = Math.max(0, Math.round(sec || 0));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
  if (h && m) return `${h}h ${m}m`;
  if (h) return `${h}h`;
  if (m) return `${m}m`;
  return sec ? `${sec}s` : "0m";
}
export function durParts(sec) {
  sec = Math.max(0, Math.round(sec || 0));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
  return { h, m, s: sec };
}
export const clock = (sec) => {
  sec = Math.max(0, Math.round(sec));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return (h ? `${h}:${String(m).padStart(2, "0")}` : String(m)) + `:${String(s).padStart(2, "0")}`;
};
export function timeOfDay(sec) {
  const h = Math.floor(sec / 3600) % 24, m = Math.floor((sec % 3600) / 60);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}
export const hourLabel = (h) => `${h % 12 || 12} ${h < 12 ? "AM" : "PM"}`;
const pad = (n) => String(n).padStart(2, "0");
export const isoOf = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export const todayISO = () => isoOf(new Date());
export function addDays(iso, n) { const d = new Date(iso + "T12:00:00"); d.setDate(d.getDate() + n); return isoOf(d); }
export const prettyDate = (iso) => new Date(iso + "T12:00:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
export const shortDate = (iso) => new Date(iso + "T12:00:00").toLocaleDateString(undefined, { day: "numeric", month: "short" });
export const shortDT = (ts) => new Date(ts).toLocaleString(undefined, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
export const timeHM = (ts) => new Date(ts).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
export const liters = (ml) => (ml >= 1000 ? `${+(ml / 1000).toFixed(2)} L` : `${ml} ml`);
export const greeting = (d = new Date()) => { const h = d.getHours(); return h < 5 ? "Working late" : h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };
export const longNow = (d = new Date()) => `${d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" })} · ${d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}`;

export function debounce(fn, ms = 300) { let t; const f = (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; f.cancel = () => clearTimeout(t); return f; }
export const CLASS_LABEL = { productive: "Productive", neutral: "Neutral", distracting: "Distracting" };
export function download(url) { const a = document.createElement("a"); a.href = url; a.download = ""; document.body.appendChild(a); a.click(); a.remove(); }
export const cx = (...a) => a.filter(Boolean).join(" ");

const LOGOS = { gmail: "gmail.png", gemini: "gemini.jpg", chatgpt: "chatgpt.png", primevideo: "primevideo.png", amazon: "amazon.jpg", chrome: "chrome.jpg",
  facebook: "facebook.png", firefox: "firefox.jpeg", hotstar: "hotstar.png", instagram: "instagram.jpg", msedge: "msedge.png", edge: "msedge.png",
  netflix: "netflix.png", snapchat: "snapchat.jpg", spotify: "spotify.png", telegram: "telegram.png", tiktok: "tiktok.png", whatsapp: "whatsapp.jpg", youtube: "youtube.png" };
export function logoFor(name) {
  const n = String(name || "").toLowerCase().replace(/^www\./, "");
  if (n === "mail.google.com") return LOGOS.gmail;
  if (n.startsWith("gemini.")) return LOGOS.gemini;
  if (n === "google.com" || n === "google") return "google.png";
  const first = n.replace(/^(web|app|m|music)\./, "").split(".")[0].replace(/[^a-z0-9]/g, "");
  if (first === "prime" || first === "primevideo") return LOGOS.primevideo;
  return LOGOS[first] || null;
}
export function hueOf(name) { let h = 0; for (const ch of String(name)) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return h % 360; }

export const tipLine = (cls, label, sec) => `<div class="tk"><i style="background:var(--${cls})"></i>${esc(label)} <b>${dur(sec)}</b></div>`;
