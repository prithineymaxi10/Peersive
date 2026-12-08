import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api, setErrorHandler } from "./api.js";

const Ctx = createContext(null);
export const useApp = () => useContext(Ctx);

export function useEvent(type, fn) {
  const { subscribe } = useApp();
  const ref = useRef(fn);
  ref.current = fn;
  useEffect(() => subscribe(type, (d) => ref.current(d)), [type, subscribe]);
}

export function applyTheme(s) {
  const t = s.theme || "auto";
  const dark = t === "dark" || (t === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  document.documentElement.dataset.accent = s.accent || "ultramarine";
  try { localStorage.setItem("peersive-theme", t); localStorage.setItem("peersive-accent", s.accent || "ultramarine"); } catch {  }
}

export function AppProvider({ children }) {
  const [boot, setBoot] = useState(null);
  const [failed, setFailed] = useState(false);
  const [settings, setSettings] = useState(null);
  const [live, setLive] = useState(null);
  const [connected, setConnected] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [overlay, setOverlay] = useState(null);
  const [confirmState, setConfirmState] = useState(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [dailyOpen, setDailyOpen] = useState(false);
  const [notes, setNotes] = useState([]);
  const [unread, setUnread] = useState(0);
  const listeners = useRef({});

  const subscribe = useCallback((type, fn) => {
    (listeners.current[type] ||= new Set()).add(fn);
    return () => listeners.current[type].delete(fn);
  }, []);
  const emit = useCallback((type, d) => listeners.current[type]?.forEach((f) => f(d)), []);

  const toast = useCallback((t) => {
    const id = Math.random().toString(36).slice(2);
    setToasts((x) => [...x.slice(-3), { id, ...t }]);
    if (t.title && !t.quiet) { setNotes((n) => [{ id, ts: Date.now(), tone: t.tone, title: t.title, message: t.message }, ...n].slice(0, 30)); setUnread((u) => u + 1); }
    setTimeout(() => setToasts((x) => x.filter((y) => y.id !== id)), t.ms || 4800);
  }, []);
  const dismissToast = useCallback((id) => setToasts((x) => x.filter((y) => y.id !== id)), []);

  const confirm = useCallback((opts) => new Promise((resolve) => setConfirmState({ ...opts, resolve })), []);

  const refresh = useCallback(async () => {
    const s = await api.get("/state");
    setBoot(s); setSettings(s.settings); setLive(s.live); applyTheme(s.settings);
    return s;
  }, []);

  const saveSettings = useCallback(async (patch) => {
    const s = await api.put("/settings", patch);
    setSettings(s); applyTheme(s);
    return s;
  }, []);

  useEffect(() => {
    let t = 0;
    const f = () => { clearTimeout(t); t = setTimeout(() => refresh().catch(() => {}), 400); };
    window.addEventListener("peersive-data", f);
    return () => { window.removeEventListener("peersive-data", f); clearTimeout(t); };
  }, [refresh]);
  useEffect(() => { setErrorHandler((m) => toast({ tone: "bad", title: m })); }, [toast]);
  useEffect(() => { refresh().catch(() => setFailed(true)); }, [refresh]);

  useEffect(() => {
    const es = new EventSource("/api/stream");
    es.addEventListener("open", () => setConnected(true));
    es.addEventListener("live", (e) => { const d = JSON.parse(e.data); setLive(d); setConnected(true); emit("live", d); });
    es.addEventListener("block", (e) => { const d = JSON.parse(e.data); emit("block", d); setNotes((n) => [{ id: Math.random().toString(36).slice(2), ts: Date.now(), tone: "warn", title: `Blocked: ${d.name}`, message: d.message }, ...n].slice(0, 30)); setUnread((u) => u + 1); if (!d.quiet) setOverlay({ ev: d }); });
    es.addEventListener("data", () => window.dispatchEvent(new Event("peersive-data")));
    es.addEventListener("toast", (e) => toast(JSON.parse(e.data)));
    es.addEventListener("focus", (e) => { const d = JSON.parse(e.data); setLive((l) => (l ? { ...l, focus: d.status } : l)); emit("focus", d); });
    es.onerror = () => setConnected(false);
    return () => es.close();
  }, [emit, toast]);

  useEffect(() => {
    if (!settings) return;
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const f = () => applyTheme(settings);
    mq.addEventListener("change", f);
    return () => mq.removeEventListener("change", f);
  }, [settings]);

  useEffect(() => {
    const k = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPaletteOpen((o) => !o); } };
    document.addEventListener("keydown", k);
    return () => document.removeEventListener("keydown", k);
  }, []);

  const value = useMemo(() => ({
    boot, settings, live, connected, failed, toasts, overlay, confirmState, paletteOpen, helpOpen, notes, unread,
    dailyOpen, setDailyOpen, setHelpOpen, markRead: () => setUnread(0), clearNotes: () => { setNotes([]); setUnread(0); }, setOverlay, setConfirmState, setPaletteOpen, toast, dismissToast, confirm, refresh, saveSettings, subscribe,
    today: boot?.today, caps: boot?.capabilities || {}, categories: boot?.categories || [],
  }), [boot, settings, live, connected, failed, toasts, overlay, confirmState, paletteOpen, helpOpen, dailyOpen, notes, unread, toast, dismissToast, confirm, refresh, saveSettings, subscribe]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
