import { useEffect, useMemo, useRef, useState } from "react";
import { useFetch, useDebounced } from "../hooks.js";
import { useNavigate } from "react-router-dom";
import { createPortal } from "react-dom";
import { ArrowRight, Droplets, Eye, FileDown, FileText, History, Moon, PersonStanding, Wind, NotebookPen, Pause, Play, ShieldBan, Timer, TreePine } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { ALL_PAGES } from "../nav.js";
import { Btn, Field, Modal, Switch } from "./ui.jsx";
import { Mark } from "./Shell.jsx";
import { cx, download, todayISO } from "../util.js";
import { playWellbeing } from "./Player.jsx";

const WHY = { focus: "During your focus session", blocklist: "On your blocklist", schedule: "Blocked on your schedule", limit: "Limit reached", session: "Session limit reached" };

export function BlockOverlay() {
  const { overlay, setOverlay } = useApp();
  const ev = overlay?.ev;
  const [left, setLeft] = useState(0);
  useEffect(() => {
    if (!ev) return;
    setLeft(ev.action === "closing" || ev.action === "redirected" ? ev.grace || 0 : 0);
    const k = (e) => e.key === "Escape" && setOverlay(null);
    document.addEventListener("keydown", k);
    return () => document.removeEventListener("keydown", k);
  }, [ev, setOverlay]);
  useEffect(() => {
    if (left <= 0) return;
    const t = setTimeout(() => setLeft((x) => x - 1), 1000);
    return () => clearTimeout(t);
  }, [left]);
  if (!ev) return null;
  const name = ev.name || "this";
  return createPortal(
    <div className="block-overlay" role="alertdialog" aria-labelledby="bo-t">
      <div className="block-card">
        <div className="breath" aria-hidden="true"><Mark size={26} /></div>
        <h1 id="bo-t">{name} is blocked</h1>
        {WHY[ev.source] && <span className="chip why">{WHY[ev.source]}</span>}
        <p>{ev.message || "Back to what matters."}</p>
        {ev.image && <img src={ev.image} alt="" />}
        {ev.hobby && <p style={{ fontSize: 15 }}>Instead, {ev.hobby}.</p>}
        {left > 0 && <div className="grace"><b>{left}</b> Closing in {left}s</div>}
        <Btn size="lg" onClick={() => setOverlay(null)} autoFocus>{overlay.preview ? "Close preview" : "Got it"}</Btn>
      </div>
    </div>, document.body);
}

export function CommandPalette() {
  const { paletteOpen, setPaletteOpen, live, settings, saveSettings, toast } = useApp();
  const nav = useNavigate();
  const [q, setQ] = useState(""), [sel, setSel] = useState(0);
  const input = useRef(null);
  const dq = useDebounced(q.trim(), 220);
  const pages = useFetch(paletteOpen && dq.length >= 2 ? `/journal/entries?q=${encodeURIComponent(dq)}&limit=5` : null, { silent: true });
  const items = useMemo(() => {
    const go = ALL_PAGES.map((p) => ({ group: "Go to", label: p.title, icon: p.icon, run: () => nav(`/${p.id}`) }));
    const acts = [
      { group: "Actions", label: "Start a 25-minute focus session", icon: Timer, run: async () => { await api.post("/focus/start", { minutes: 25, block_distracting: true, use_blocklist: true }); nav("/focus"); } },
      { group: "Actions", label: "Log a glass of water", icon: Droplets, run: async () => { await api.post("/hydration", { ml: settings?.hydration_glass_ml || 250 }); toast({ tone: "good", title: "Water logged", message: "The forest says thanks." }); } },
      { group: "Actions", label: "Log a bottle of water (500 ml)", icon: Droplets, run: async () => { await api.post("/hydration", { ml: 500 }); toast({ tone: "good", title: "Water logged", message: "+500 ml" }); } },
      { group: "Actions", label: "Block a website or app…", icon: ShieldBan, run: () => nav("/blocklist?add=1") },
      { group: "Actions", label: "Start a 50-minute focus session", icon: Timer, run: async () => { await api.post("/focus/start", { minutes: 50, block_distracting: true, use_blocklist: true }); nav("/focus"); } },
      { group: "Actions", label: "Quick breathe (1 minute)", icon: Wind, run: () => playWellbeing({ mode: "breathe", minutes: 1 }) },
      { group: "Actions", label: "Rest your eyes (20-20-20)", icon: Eye, run: () => playWellbeing({ mode: "eyes" }) },
      { group: "Actions", label: "Stretch break", icon: PersonStanding, run: () => playWellbeing({ mode: "stretch" }) },
      { group: "Actions", label: "Compare today with yesterday", icon: History, run: () => nav("/timemachine") },
      { group: "Actions", label: "Download this week's report (PDF)", icon: FileDown, run: () => download(`/api/reports/weekly.pdf?date=${todayISO()}`) },
      { group: "Actions", label: "Visit your forest", icon: TreePine, run: () => nav("/forest") },
      { group: "Actions", label: "Write a new notebook page", icon: NotebookPen, run: () => nav("/notebook?new=1") },
      { group: "Actions", label: live?.paused ? "Resume tracking" : "Pause tracking", icon: live?.paused ? Play : Pause, run: () => api.post("/control", { action: live?.paused ? "resume" : "pause" }) },
      { group: "Actions", label: "Toggle dark mode", icon: Moon, run: () => saveSettings({ theme: document.documentElement.dataset.theme === "dark" ? "light" : "dark" }) },
    ];
    const found = (pages.data?.entries || []).map((e) => ({ group: "Notebook pages", label: `${e.title || "Untitled"} · ${e.day}`, icon: FileText, run: () => nav(`/notebook?open=${e.id}&day=${e.day}`) }));
    return [...found, ...acts, ...go];
  }, [nav, live, settings, saveSettings, toast, pages.data]);
  const shown = items.filter((i) => i.group === "Notebook pages" || i.label.toLowerCase().includes(q.trim().toLowerCase()));
  useEffect(() => { if (paletteOpen) { setQ(""); setSel(0); setTimeout(() => input.current?.focus(), 20); } }, [paletteOpen]);
  useEffect(() => setSel(0), [q]);
  if (!paletteOpen) return null;
  const run = (it) => { setPaletteOpen(false); it?.run(); };
  const onKey = (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(shown.length - 1, s + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(0, s - 1)); }
    else if (e.key === "Enter") run(shown[sel]);
    else if (e.key === "Escape") setPaletteOpen(false);
  };
  let last = "";
  return createPortal(
    <div className="scrim palette" onMouseDown={(e) => e.target === e.currentTarget && setPaletteOpen(false)}>
      <div className="dialog" role="dialog" aria-label="Command palette">
        <input ref={input} className="palette-input" placeholder="Type a command or page name…" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onKey} aria-label="Search" />
        <div className="palette-list" role="listbox">
          {shown.map((it, i) => {
            const head = it.group !== last ? <div className="palette-group" key={`g${it.group}`}>{it.group}</div> : null; last = it.group;
            return [head, <button key={it.label} role="option" className="palette-item" aria-selected={i === sel} onMouseEnter={() => setSel(i)} onClick={() => run(it)}><it.icon size={18} />{it.label}<ArrowRight size={15} style={{ marginLeft: "auto", opacity: .5 }} /></button>];
          })}
          {!shown.length && <div className="empty">Nothing matches “{q}”.</div>}
        </div>
      </div>
    </div>, document.body);
}

const KEYS = [["g o", "Overview"], ["g a", "Activity"], ["g i", "Insights"], ["g f", "Focus"], ["g b", "Blocklist"], ["g l", "Limits & goals"], ["g e", "Forest"], ["g h", "Wellbeing"], ["g t", "Time Machine"], ["g n", "Notebook"], ["g s", "Settings"]];
const GO = { o: "overview", a: "activity", i: "insights", f: "focus", b: "blocklist", l: "limits", e: "forest", h: "wellbeing", t: "timemachine", n: "notebook", s: "settings" };
export function Shortcuts() {
  const { helpOpen, setHelpOpen } = useApp();
  const nav = useNavigate();
  useEffect(() => {
    let armed = 0;
    const k = (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable) return;
      if (e.key === "?") { e.preventDefault(); setHelpOpen((o) => !o); return; }
      if (e.key === "g") { armed = Date.now(); return; }
      if (armed && Date.now() - armed < 1200 && GO[e.key]) { nav(`/${GO[e.key]}`); }
      armed = 0;
    };
    document.addEventListener("keydown", k); return () => document.removeEventListener("keydown", k);
  }, [nav, setHelpOpen]);
  if (!helpOpen) return null;
  return (
    <Modal onClose={() => setHelpOpen(false)} label="Keyboard shortcuts">
      <h2>Keyboard shortcuts</h2>
      <div className="keys">
        <div><span><span className="kbd">Ctrl</span> <span className="kbd">K</span></span>Search and commands</div>
        <div><span className="kbd">?</span>This list</div>
        {KEYS.map(([k, l]) => <div key={k}><span>{k.split(" ").map((x) => <span key={x} className="kbd" style={{ marginRight: 4 }}>{x}</span>)}</span>{l}</div>)}
        <div><span><span className="kbd">Ctrl</span> <span className="kbd">S</span></span>Save the notebook page now</div>
        <div><span><span className="kbd">Ctrl</span> <span className="kbd">Enter</span></span>Tick a checklist line</div>
      </div>
      <div className="actions"><Btn variant="primary" onClick={() => setHelpOpen(false)}>Done</Btn></div>
    </Modal>
  );
}
