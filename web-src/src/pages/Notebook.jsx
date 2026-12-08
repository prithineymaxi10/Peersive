import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { NoteHelper } from "../components/MlCards.jsx";
import { useSearchParams } from "react-router-dom";
import { BarChart3, FileDown, Annoyed, ChevronLeft, ChevronRight, Download, Eye, Flame, Frown, Heading, LayoutTemplate, Laugh, ListChecks, Maximize2, Meh, Minimize2, PenLine, Pencil, Pin, PinOff, Plus, Quote, Search, Smile, Sparkles, Trash2, Type, X, Lightbulb, Droplets, Check, Save, Info, HardDrive, AlertCircle, Loader2, Timer, Moon } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useDebounced, useFetch, useLocal } from "../hooks.js";
import { Btn, Card, CardHead, Chip, Empty } from "../components/ui.jsx";
import { MoodLine } from "../components/Charts.jsx";
import { addDays, cx, dur, download, liters, prettyDate, shortDate } from "../util.js";
import { Dropdown } from "../components/Combo.jsx";
import { COMFORT_DEFAULT, ComfortPanel, lineHeight, paperVars } from "../components/Comfort.jsx";
import { startAmbient } from "../components/ambient.js";

const MOODS = [[Frown, "Rough"], [Annoyed, "Meh"], [Meh, "Okay"], [Smile, "Good"], [Laugh, "Great"]];
const MOOD_COLOR = ["", "#e5484d", "#f08a24", "#d9b72b", "#5cb85c", "#1fa98a"];
const TEMPLATES = [
  { k: "blank", label: "Blank page", title: "", body: "", tags: [] },
  { k: "reflect", label: "Daily reflection", title: "Today, in short", body: "## What went well\n\n\n## What pulled me off track\n\n\n## One thing to change tomorrow\n\n", tags: ["reflection"] },
  { k: "gratitude", label: "Three good things", title: "Three good things", body: "- \n- \n- \n", tags: ["gratitude"] },
  { k: "plan", label: "Plan tomorrow", title: "Tomorrow's plan", body: "## Top three\n- [ ] \n- [ ] \n- [ ] \n\n## Distractions to avoid\n\n\n## First thing in the morning\n\n", tags: ["plan"] },
  { k: "week", label: "Weekly review", title: "Weekly review", body: "## Wins\n\n\n## Misses\n\n\n## What I learned\n\n\n## Next week\n- [ ] \n", tags: ["review"] },
  { k: "dump", label: "Brain dump", title: "Brain dump", body: "Everything on my mind, no editing.\n\n", tags: [] },
];
const PROMPTS = ["What is one thing I'm proud of this week?", "What drained my energy today, and what gave it back?", "If today repeated for a year, would I be happy?", "What am I avoiding, and why?", "Who made my day better, and did I tell them?", "What would make tomorrow a 10 out of 10?", "What did I learn today that I want to remember?", "Which distraction cost me the most today?", "What am I looking forward to?", "What would I tell a friend in my position?"];
const RULINGS = [["ruled", "Ruled"], ["grid", "Grid"], ["dots", "Dotted"], ["plain", "Plain"]];
const pad = (n) => String(n).padStart(2, "0");
const blank = (day) => ({ id: null, day, title: "", body: "", mood: null, tags: [], pinned: false });

function Inline({ text }) {
  return text.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)/g).map((p, i) =>
    p.startsWith("**") && p.endsWith("**") && p.length > 4 ? <strong key={i}>{p.slice(2, -2)}</strong>
      : p.startsWith("`") && p.endsWith("`") && p.length > 2 ? <code key={i}>{p.slice(1, -1)}</code>
        : p.startsWith("*") && p.endsWith("*") && p.length > 2 ? <em key={i}>{p.slice(1, -1)}</em> : p);
}
function Reader({ body, onToggle }) {
  const lines = body.split("\n");
  if (!body.trim()) return <p className="ln muted">Nothing written yet.</p>;
  return lines.map((ln, i) => {
    let m;
    if (!ln.trim()) return <div className="ln gap" key={i} />;
    if ((m = ln.match(/^\s*- \[( |x|X)\] ?(.*)$/))) {
      const done = m[1] !== " ";
      return <label className={cx("ln check", done && "done")} key={i}><input type="checkbox" checked={done} onChange={() => onToggle(i)} /><span><Inline text={m[2] || " "} /></span></label>;
    }
    if ((m = ln.match(/^##+ (.*)$/))) return <div className="ln h2" key={i}><Inline text={m[1]} /></div>;
    if ((m = ln.match(/^# (.*)$/))) return <div className="ln h1" key={i}><Inline text={m[1]} /></div>;
    if ((m = ln.match(/^\s*[-*] (.*)$/))) return <div className="ln li" key={i}><i />{<Inline text={m[1]} />}</div>;
    if ((m = ln.match(/^\s*(\d+)\. (.*)$/))) return <div className="ln li num" key={i}><b>{m[1]}.</b><Inline text={m[2]} /></div>;
    if ((m = ln.match(/^> ?(.*)$/))) return <div className="ln quote" key={i}><Inline text={m[1]} /></div>;
    return <div className="ln" key={i}><Inline text={ln} /></div>;
  });
}

function Calendar({ month, setMonth, day, setDay, days, today }) {
  const [y, m] = month.split("-").map(Number);
  const first = new Date(y, m - 1, 1), lead = (first.getDay() + 6) % 7, count = new Date(y, m, 0).getDate();
  const info = Object.fromEntries((days || []).map((d) => [d.day, d]));
  const shift = (n) => { const d = new Date(y, m - 1 + n, 1); setMonth(`${d.getFullYear()}-${pad(d.getMonth() + 1)}`); };
  const cells = [...Array(lead).fill(null), ...Array.from({ length: count }, (_, i) => `${month}-${pad(i + 1)}`)];
  return (
    <div className="cal">
      <div className="cal-head"><b>{first.toLocaleDateString(undefined, { month: "long", year: "numeric" })}</b>
        <div className="right row" style={{ gap: 2 }}><Btn icon size="sm" variant="quiet" aria-label="Previous month" onClick={() => shift(-1)}><ChevronLeft size={16} /></Btn>
          <Btn icon size="sm" variant="quiet" aria-label="Next month" onClick={() => shift(1)} disabled={month >= today.slice(0, 7)}><ChevronRight size={16} /></Btn></div></div>
      <div className="cal-grid">
        {"MTWTFSS".split("").map((d, i) => <span className="dow" key={i}>{d}</span>)}
        {cells.map((d, i) => {
          if (!d) return <span key={i} />;
          const inf = info[d], future = d > today;
          return <button key={d} disabled={future} className={cx("cd", d === day && "sel", d === today && "today", inf && "has")} onClick={() => setDay(d)} aria-label={`${prettyDate(d)}${inf ? `, ${inf.n} page${inf.n > 1 ? "s" : ""}` : ""}`} aria-pressed={d === day}>
            {+d.slice(8)}{inf && <i style={{ background: inf.mood ? MOOD_COLOR[Math.round(inf.mood)] : "var(--accent)" }} />}</button>;
        })}
      </div>
    </div>
  );
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function groupLabel(e, today) {
  if (e.pinned) return "Pinned";
  if (e.day === today) return "Today";
  if (e.day === addDays(today, -1)) return "Yesterday";
  if (e.day > addDays(today, -7)) return "This week";
  const [y, m] = e.day.split("-").map(Number);
  return `${MONTHS[m - 1]} ${y}`;
}
function RecentPages({ list, draft, today, onOpen, searching, empty }) {
  const groups = [];
  list.forEach((e) => { const g = groupLabel(e, today); const last = groups[groups.length - 1]; if (last && last.g === g) last.items.push(e); else groups.push({ g, items: [e] }); });
  return (
    <div className="pg-list">
      {groups.map(({ g, items }) => (
        <section key={g}>
          <h4 className="pg-group">{g === "Pinned" && <Pin size={11} />}{g}<span>{items.length}</span></h4>
          {items.map((e) => {
            const live = e.id === draft.id, M = e.mood ? MOODS[e.mood - 1][0] : null, [, mm, dd] = e.day.split("-");
            return (
              <button key={e.id} className={cx("pg-card", live && "on")} style={{ "--mc": e.mood ? MOOD_COLOR[e.mood] : "var(--line-strong, var(--line))" }} onClick={() => onOpen(e)} aria-current={live ? "page" : undefined}>
                <span className="pg-date" aria-hidden="true"><b>{+dd}</b><small>{MONTHS[+mm - 1]}</small></span>
                <span className="pg-main">
                  <span className="pg-title"><span className="ellipsis">{(live ? draft.title : e.title) || "Untitled page"}</span>{M && <M size={14} color={MOOD_COLOR[e.mood]} aria-label="mood" />}</span>
                  <span className="pg-prev">{e.preview || "No text yet"}</span>
                  <span className="pg-meta"><span>{e.words} word{e.words === 1 ? "" : "s"}</span>{e.tags.slice(0, 2).map((t) => <i key={t}>#{t}</i>)}{e.tags.length > 2 && <i>+{e.tags.length - 2}</i>}</span>
                </span>
              </button>
            );
          })}
        </section>
      ))}
      {!list.length && empty}
    </div>
  );
}

function SaveStatus({ status, savedAt, draft, storage, open, setOpen, onSave }) {
  const at = savedAt || (draft.updated_at ? new Date(draft.updated_at) : null);
  const clock = at && !isNaN(at) ? at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "";
  const state = status === "saving" ? "saving" : status === "error" ? "error" : draft.id ? "saved" : "new";
  const text = { saving: "Saving…", error: "Not saved. Check that Peersive is still running", saved: `Saved on this computer${clock ? " · " + clock : ""}`, new: "New page. Saves as you type" }[state];
  const Icon = { saving: Loader2, error: AlertCircle, saved: Check, new: PenLine }[state];
  return (
    <span className="savebox">
      <span className={cx("save", state)} role="status" aria-live="polite"><Icon size={13} className={state === "saving" ? "spin" : ""} />{text}</span>
      {state === "error" && <button className="save-link" onClick={onSave}>Retry</button>}
      <button className="save-info" aria-label="How saving works" aria-expanded={open} data-tip="Where are my notes saved?" onClick={() => setOpen(!open)}><Info size={14} /></button>
      {open && (
        <div className="save-pop" role="dialog" aria-label="How your notes are saved">
          <b><HardDrive size={14} />Your notes live on this computer</b>
          <p>Every change is saved automatically about a second after you stop typing, when you switch pages, and when you press <kbd>Ctrl</kbd>+<kbd>S</kbd>. Nothing is uploaded anywhere.</p>
          {storage?.path && <p className="muted">Stored in <code>{storage.path}</code></p>}
          <p className="muted">Back up or move everything with Settings → Data, or export one page or the whole notebook as Markdown.</p>
        </div>
      )}
    </span>
  );
}

export default function Notebook() {
  const { today, toast, confirm } = useApp();
  const [params, setParams] = useSearchParams();
  const [day, setDay] = useState(today);
  const [month, setMonth] = useState(today.slice(0, 7));
  const [pages, setPages] = useState([]);
  const [draft, setDraft] = useState(() => blank(today));
  const [status, setStatus] = useState("");
  const [savedAt, setSavedAt] = useState(null);
  const [saveInfo, setSaveInfo] = useState(false);
  const [mode, setMode] = useState("write");
  const [flip, setFlip] = useState(0);
  const [wide, setWide] = useState(false);
  const [q, setQ] = useState(""), [tag, setTag] = useState(""), [tagIn, setTagIn] = useState("");
  const [ruling, setRuling] = useLocal("peersive-nb-ruling", "ruled");
  const [comfortRaw, setComfort] = useLocal("peersive-nb-comfort", COMFORT_DEFAULT);
  const cf = { ...COMFORT_DEFAULT, ...comfortRaw };
  const [zen, setZen] = useState(false);
  const [sound, setSound] = useState("off");
  const [sprint, setSprint] = useState(null);
  const [now, setNow] = useState(Date.now());
  const amb = useRef(null);
  const [tplOpen, setTplOpen] = useState(false);
  const dq = useDebounced(q, 250);
  const searching = !!(dq.trim() || tag);

  const draftRef = useRef(draft); draftRef.current = draft;
  const dirty = useRef(false), timer = useRef(null), chain = useRef(Promise.resolve()), area = useRef(null);

  const overview = useFetch(`/journal/overview?month=${month}`, { silent: true });
  const recent = useFetch(searching ? `/journal/entries?limit=40${dq.trim() ? `&q=${encodeURIComponent(dq.trim())}` : ""}${tag ? `&tag=${encodeURIComponent(tag)}` : ""}` : "/journal/entries?limit=14", { silent: true });
  const ctx = useFetch(`/journal/context?date=${day}`, { silent: true });
  const ov = overview.data;
  const reloadRef = useRef(); reloadRef.current = () => { overview.reload(); recent.reload(); };

  const persist = useCallback(() => {
    chain.current = chain.current.then(async () => {
      if (!dirty.current) return;
      dirty.current = false;
      const d = draftRef.current, payload = { day: d.day, title: d.title, body: d.body, mood: d.mood, tags: d.tags, pinned: d.pinned };
      try {
        if (d.id == null) {
          if (!d.title.trim() && !d.body.trim() && !d.mood && !d.tags.length) { setStatus(""); return; }
          const r = await api.post("/journal/entries", payload, { silent: true });
          draftRef.current = { ...draftRef.current, id: r.id }; setDraft(draftRef.current);
        } else await api.patch(`/journal/entries/${d.id}`, payload, { silent: true });
        setStatus("saved"); setSavedAt(new Date());
        reloadRef.current(); loadDayList(d.day, false);
      } catch { setStatus("error"); dirty.current = true; }
    });
    return chain.current;
  }, []);
  const flush = useCallback(() => { clearTimeout(timer.current); return persist(); }, [persist]);
  const change = (patch) => {
    const n = { ...draftRef.current, ...patch }; draftRef.current = n; setDraft(n);
    dirty.current = true; setStatus("saving");
    clearTimeout(timer.current); timer.current = setTimeout(persist, 800);
  };
  useEffect(() => () => { clearTimeout(timer.current); persist(); }, [persist]);
  useEffect(() => {
    const k = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); flush(); } };
    document.addEventListener("keydown", k); return () => document.removeEventListener("keydown", k);
  }, [flush]);

  const saveNow = async () => {
    await flush();
    if (dirty.current) return;
    setSavedAt(new Date()); setStatus("saved");
    toast({ tone: "good", title: "Saved to this computer", ms: 1600 });
  };
  useEffect(() => {
    const hide = () => { if (document.visibilityState === "hidden") { clearTimeout(timer.current); persist(); } };
    const warn = (e) => { if (dirty.current) { e.preventDefault(); e.returnValue = ""; } };
    document.addEventListener("visibilitychange", hide); window.addEventListener("beforeunload", warn);
    return () => { document.removeEventListener("visibilitychange", hide); window.removeEventListener("beforeunload", warn); };
  }, [persist]);

  async function loadDayList(d, select, pickId) {
    const { entries } = await api.get(`/journal/entries?day=${d}&limit=50`, { silent: true });
    if (draftRef.current.day === d || select) setPages(entries);
    if (!select) return;
    const target = pickId ? entries.find((e) => e.id === pickId) : entries[0];
    if (target) { const full = await api.get(`/journal/entries/${target.id}`, { silent: true }); draftRef.current = { ...full }; setDraft(draftRef.current); }
    else { draftRef.current = blank(d); setDraft(draftRef.current); }
    dirty.current = false; setStatus(""); setSavedAt(null); setMode("write"); setFlip((x) => x + 1);
  }
  const goDay = async (d, pickId) => { await flush(); setDay(d); setMonth(d.slice(0, 7)); await loadDayList(d, true, pickId); };
  useEffect(() => { if (!params.get("open")) loadDayList(today, true); }, []);

  const openPage = async (id) => { await flush(); const full = await api.get(`/journal/entries/${id}`); draftRef.current = full; setDraft(full); dirty.current = false; setStatus(""); setMode("write"); setFlip((x) => x + 1); };
  const newPage = async (tpl = TEMPLATES[0]) => {
    await flush();
    const d = { ...blank(day), title: tpl.title, body: tpl.body, tags: tpl.tags }; draftRef.current = d; setDraft(d);
    setPages((p) => (p.some((x) => x.id == null) ? p : [...p, { id: null, title: tpl.title || "", day }]));
    setMode("write"); setFlip((x) => x + 1); setTplOpen(false);
    if (tpl.body || tpl.title) { dirty.current = true; persist(); }
    setTimeout(() => area.current?.focus(), 60);
  };
  useEffect(() => { const id = +params.get("open"), d = params.get("day"); if (id && d) { setParams({}, { replace: true }); setTimeout(() => goDay(d, id), 150); } }, []);
  useEffect(() => { if (params.get("new")) { setParams({}, { replace: true }); setTimeout(() => newPage(), 200); } }, []);

  const remove = async () => {
    if (!draft.id) { draftRef.current = blank(day); setDraft(draftRef.current); return; }
    if (!(await confirm({ title: "Tear out this page?", body: "This can't be undone.", confirm: "Delete page", danger: true }))) return;
    dirty.current = false; await api.del(`/journal/entries/${draft.id}`); toast({ tone: "good", title: "Page deleted", ms: 1800 });
    reloadRef.current(); await loadDayList(day, true);
  };

  const lineOp = (prefix) => {
    const ta = area.current; if (!ta) return;
    const v = ta.value, s = ta.selectionStart, a = v.lastIndexOf("\n", s - 1) + 1; let b = v.indexOf("\n", s); if (b < 0) b = v.length;
    const line = v.slice(a, b), has = line.startsWith(prefix);
    const nl = has ? line.slice(prefix.length) : prefix + line.replace(/^(#+ |- \[[ xX]\] |- |> )/, "");
    change({ body: v.slice(0, a) + nl + v.slice(b) });
    requestAnimationFrame(() => { ta.focus(); const p = a + nl.length; ta.setSelectionRange(p, p); });
  };
  const toggleLine = (i) => { const L = draftRef.current.body.split("\n"); L[i] = L[i].replace(/\[( |x|X)\]/, (_, c) => (c === " " ? "[x]" : "[ ]")); change({ body: L.join("\n") }); };
  const onKey = (e) => {
    const ta = e.target;
    if (e.key === "Enter" && !e.shiftKey && !e.ctrlKey && !e.metaKey) {
      const v = ta.value, s = ta.selectionStart, a = v.lastIndexOf("\n", s - 1) + 1, line = v.slice(a, s);
      const m = line.match(/^(\s*)(- \[[ xX]\] |- |\d+\. )(.*)$/);
      if (m && s === ta.selectionEnd) {
        e.preventDefault();
        if (!m[3].trim()) { change({ body: v.slice(0, a) + v.slice(s) }); return; }
        const next = m[2].startsWith("- [") ? "- [ ] " : /^\d/.test(m[2]) ? `${parseInt(m[2], 10) + 1}. ` : m[2];
        const ins = "\n" + m[1] + next; change({ body: v.slice(0, s) + ins + v.slice(s) });
        requestAnimationFrame(() => { const p = s + ins.length; ta.setSelectionRange(p, p); });
      }
    }
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); const v = ta.value, s = ta.selectionStart, a = v.lastIndexOf("\n", s - 1) + 1; let b = v.indexOf("\n", s); if (b < 0) b = v.length; const line = v.slice(a, b); if (/- \[[ xX]\]/.test(line)) change({ body: v.slice(0, a) + line.replace(/\[( |x|X)\]/, (_, c) => (c === " " ? "[x]" : "[ ]")) + v.slice(b) }); }
  };
  useEffect(() => { const ta = area.current; if (ta) { ta.style.height = "auto"; ta.style.height = Math.max(ta.scrollHeight, 640) + "px"; } }, [draft.body, draft.id, mode, cf.font, cf.size, cf.space, wide, zen]);
  const addTag = (t) => { t = t.toLowerCase().replace(/[^a-z0-9\- ]/g, "").trim().slice(0, 24); if (t && !draft.tags.includes(t) && draft.tags.length < 12) change({ tags: [...draft.tags, t] }); setTagIn(""); };
  const insertStats = () => {
    const c = ctx.data; if (!c) return;
    const bits = [c.seconds ? `Screen time ${dur(c.seconds)}` : null, c.score ? `Focus score ${c.score.value}` : null, c.seconds ? `Distracting ${dur(c.distracting)}` : null, `Water ${liters(c.water_ml || 0)}`, c.blocks ? `${c.blocks} blocked` : null].filter(Boolean);
    change({ body: (draft.body ? draft.body.replace(/\s*$/, "\n\n") : "") + "> Today's numbers: " + bits.join(" · ") + "\n\n" }); setMode("write");
  };
  const exportPage = () => {
    const md = `# ${draft.title || "Untitled"}\n\n${draft.day}${draft.tags.length ? "  " + draft.tags.map((t) => "#" + t).join(" ") : ""}\n\n${draft.body}\n`;
    const url = URL.createObjectURL(new Blob([md], { type: "text/markdown" })); const a = document.createElement("a"); a.href = url; a.download = `${draft.day}-${(draft.title || "page").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "")}.md`; a.click(); URL.revokeObjectURL(url);
  };
  const prompt = () => { const p = PROMPTS[Math.floor(Math.random() * PROMPTS.length)]; change({ body: (draft.body ? draft.body.replace(/\s*$/, "\n\n") : "") + "> " + p + "\n\n" }); setMode("write"); setTimeout(() => { const ta = area.current; if (ta) { ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length); } }, 30); };

  useEffect(() => {
    if (!zen) return;
    document.documentElement.dataset.zen = "1"; document.body.style.background = paperVars(cf.paper)["--desk"];
    const k = (e) => e.key === "Escape" && setZen(false);
    document.addEventListener("keydown", k);
    return () => { delete document.documentElement.dataset.zen; document.body.style.background = ""; document.removeEventListener("keydown", k); };
  }, [zen, cf.paper]);
  const pickSound = (k) => { amb.current?.stop(); amb.current = startAmbient(k, cf.vol); setSound(k); };
  useEffect(() => { amb.current?.setVol(cf.vol); }, [cf.vol]);
  useEffect(() => () => amb.current?.stop(), []);
  const startSprint = (mins) => { if (!mins) { setSprint(null); return; } setSprint({ mins, end: Date.now() + mins * 60000, startWords: draftRef.current.body.trim() ? draftRef.current.body.trim().split(/\s+/).length : 0 }); setMode("write"); setTimeout(() => area.current?.focus(), 50); };
  useEffect(() => {
    if (!sprint) return;
    const t = setInterval(() => {
      const n = Date.now(); setNow(n);
      if (n >= sprint.end) {
        const w = draftRef.current.body.trim() ? draftRef.current.body.trim().split(/\s+/).length : 0, added = Math.max(0, w - sprint.startWords);
        toast({ tone: "good", title: `Sprint done. ${added} new word${added === 1 ? "" : "s"} in ${sprint.mins} minutes`, ms: 6000 }); setSprint(null);
      }
    }, 1000);
    return () => clearInterval(t);
  }, [sprint, toast]);
  const centerCaret = (ta) => {
    if (!cf.typewriter || !ta) return;
    const cs = getComputedStyle(ta), m = document.createElement("div");
    m.style.cssText = `position:absolute;visibility:hidden;white-space:pre-wrap;word-wrap:break-word;top:0;left:-9999px;width:${ta.clientWidth}px;font:${cs.font};line-height:${cs.lineHeight};letter-spacing:${cs.letterSpacing}`;
    m.textContent = ta.value.slice(0, ta.selectionStart); const sp = document.createElement("span"); sp.textContent = "\u200b"; m.appendChild(sp); document.body.appendChild(m);
    const y = sp.offsetTop; m.remove();
    const top = ta.getBoundingClientRect().top + window.scrollY + y - window.innerHeight * 0.42;
    window.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
  };
  const sprintLeft = sprint ? Math.max(0, Math.ceil((sprint.end - now) / 1000)) : 0;
  const tagHints = (ov?.tags || []).map((t) => t.tag).filter((t) => !draft.tags.includes(t) && t.startsWith(tagIn.toLowerCase().trim())).slice(0, 6);

  const words = draft.body.trim() ? draft.body.trim().split(/\s+/).length : 0;
  const pinned = pages.filter((p) => p.pinned).length;
  const c = ctx.data;
  const list = recent.data?.entries || [];

  return (
    <div className={cx("page nb-page", (wide || zen) && "nb-wide", zen && "nb-zen", cf.typewriter && "nb-tw")} data-paper={cf.paper} style={paperVars(cf.paper)}>
      {zen && <button className="zen-exit" onClick={() => setZen(false)}><Moon size={14} />Leave zen mode<kbd>Esc</kbd></button>}
      <div className="nb-layout">
        {!wide && !zen && (
          <aside className="nb-side">
            <Card>
              <div className="nb-search"><Search size={15} /><input className="bare" placeholder="Search your pages" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search pages" />{(q || tag) && <button className="x" aria-label="Clear search" onClick={() => { setQ(""); setTag(""); }}><X size={14} /></button>}</div>
              {tag && <div style={{ marginTop: 8 }}><Chip tone="accent">#{tag}<button className="chip-x" aria-label="Remove tag filter" onClick={() => setTag("")}><X size={11} /></button></Chip></div>}
            </Card>
            {!searching && <Card><Calendar month={month} setMonth={setMonth} day={day} setDay={goDay} days={ov?.days} today={today} />
              <div className="mood-key">{MOODS.map(([, l], i) => <span key={l}><i style={{ background: MOOD_COLOR[i + 1] }} />{l}</span>)}</div></Card>}
            <Card flush>
              <div className="nb-list-head">{searching ? `${list.length} result${list.length === 1 ? "" : "s"}` : "Recent pages"}</div>
              <RecentPages list={list} draft={draft} today={today} searching={searching} onOpen={(e) => goDay(e.day, e.id)}
                empty={recent.data && <Empty icon={PenLine} title={searching ? "No pages found" : "Your notebook is empty"} body={searching ? "Try a different word or tag." : "Write your first page. It saves as you type."} />} />
            </Card>
            {ov && <Card><CardHead title="Your notebook" />
              <div className="nb-stats"><div><b>{ov.streak}</b><span><Flame size={12} />day streak</span></div><div><b>{ov.entries}</b><span>pages</span></div><div><b>{ov.words > 999 ? `${(ov.words / 1000).toFixed(1)}k` : ov.words}</b><span>words</span></div></div>
              {ov.mood_trend.length > 1 && <div style={{ marginTop: 14 }}><div className="hint" style={{ marginBottom: 4 }}>Mood, last 30 days</div><MoodLine points={ov.mood_trend} /></div>}
              {ov.tags.length > 0 && <div className="tagcloud">{ov.tags.slice(0, 14).map((t) => <button key={t.tag} className={cx("chip chip-btn", tag === t.tag && "on")} aria-pressed={tag === t.tag} onClick={() => setTag(tag === t.tag ? "" : t.tag)}>#{t.tag}<small>{t.count}</small></button>)}</div>}
              <div style={{ marginTop: 14 }}><Btn size="sm" onClick={() => download("/api/journal/export.md")}><Download size={15} />Export as Markdown</Btn></div></Card>}
          </aside>
        )}

        <main className="nb-main">
          <div className="nb-toolbar">
            <div className="row" style={{ gap: 4 }}>
              <Btn icon size="sm" aria-label="Previous day" onClick={() => goDay(addDays(day, -1))}><ChevronLeft size={16} /></Btn>
              <Btn icon size="sm" aria-label="Next day" onClick={() => goDay(addDays(day, 1))} disabled={day >= today}><ChevronRight size={16} /></Btn>
              {day !== today && <Btn size="sm" variant="quiet" onClick={() => goDay(today)}>Today</Btn>}
            </div>
            <div className="right row wrap" style={{ gap: 6 }}>
              <div className="seg sm" role="group" aria-label="Mode"><button aria-pressed={mode === "write"} onClick={() => setMode("write")}><Pencil size={13} />Write</button><button aria-pressed={mode === "read"} onClick={() => setMode("read")}><Eye size={13} />Read</button></div>
              <Btn size="sm" variant={status === "saving" || status === "error" ? "primary" : "default"} onClick={saveNow} data-tip="Save now (Ctrl+S)" aria-label="Save now">
                {status === "saving" ? <Loader2 size={15} className="spin" /> : status === "error" ? <AlertCircle size={15} /> : <Save size={15} />}{status === "saving" ? "Saving" : status === "error" ? "Retry save" : "Save"}</Btn>
              <div className="menu-wrap">
                <Btn size="sm" onClick={() => setTplOpen((o) => !o)} aria-expanded={tplOpen}><LayoutTemplate size={15} />New page</Btn>
                {tplOpen && <div className="menu" role="menu" onMouseLeave={() => setTplOpen(false)}>{TEMPLATES.map((t) => <button key={t.k} role="menuitem" onClick={() => newPage(t)}>{t.label}</button>)}</div>}
              </div>
              <ComfortPanel c={cf} set={setComfort} zen={zen} setZen={setZen} sound={sound} setSound={pickSound} sprint={sprint} startSprint={startSprint} />
              <Btn icon size="sm" variant="quiet" aria-label={wide ? "Show sidebar" : "Focus mode"} data-tip={wide ? "Show sidebar" : "Focus mode"} onClick={() => setWide((w) => !w)}>{wide ? <Minimize2 size={16} /> : <Maximize2 size={16} />}</Btn>
            </div>
          </div>

          <div className="leaf-tabs" role="tablist" aria-label="Pages on this day">
            {pages.map((p, i) => <button key={p.id ?? "new"} role="tab" aria-selected={p.id === draft.id} className={cx("leaf", p.id === draft.id && "on")} onClick={() => p.id != null && openPage(p.id)}>{p.pinned && <Pin size={11} />}{(p.id === draft.id ? draft.title : p.title) || `Page ${i + 1}`}</button>)}
            {!pages.length && <button role="tab" aria-selected className="leaf on">New page</button>}
            <button className="leaf add" onClick={() => newPage()} aria-label="Add a page"><Plus size={14} /></button>
          </div>

          <div className={cx("paper-wrap")}>
            <div className="paper" key={flip} data-ruling={ruling} data-font={cf.font} style={{ "--fs": cf.size + "px", "--lh": lineHeight(cf) + "px" }}>
              <div className="spiral" aria-hidden="true" /><div className="margin-line" aria-hidden="true" />
              <div className="paper-head">
                <div className="paper-date"><span>{prettyDate(day)}</span><small>{day.slice(0, 4)}</small></div>
                <div className="moods" role="group" aria-label="How did it feel?">
                  {MOODS.map(([I, l], i) => <button key={l} className={cx("mood-s", draft.mood === i + 1 && "on")} style={{ "--mc": MOOD_COLOR[i + 1] }} aria-pressed={draft.mood === i + 1} data-tip={l} aria-label={l} onClick={() => change({ mood: draft.mood === i + 1 ? null : i + 1 })}><I size={20} strokeWidth={1.8} /></button>)}
                </div>
              </div>
              <input className="paper-title" placeholder="Give this page a title" maxLength={120} value={draft.title} onChange={(e) => change({ title: e.target.value })} aria-label="Page title" />
              <div className="paper-tags">
                {draft.tags.map((t) => <span className="tag" key={t}>#{t}<button aria-label={`Remove tag ${t}`} onClick={() => change({ tags: draft.tags.filter((x) => x !== t) })}><X size={11} /></button></span>)}
                <input className="tag-in" placeholder={draft.tags.length ? "add tag" : "Add tags, press Enter"} value={tagIn} maxLength={24} aria-label="Add a tag"
                  onChange={(e) => setTagIn(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addTag(tagIn); } else if (e.key === "Backspace" && !tagIn && draft.tags.length) change({ tags: draft.tags.slice(0, -1) }); }} onBlur={() => tagIn && addTag(tagIn)} />
                {tagHints.length > 0 && <span className="tag-hints" aria-label="Tags you have used before">{tagHints.map((t) => <button key={t} type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => addTag(t)}>+ {t}</button>)}</span>}
              </div>
              {mode === "write" && (
                <div className="fmt" role="toolbar" aria-label="Formatting">
                  <button onClick={() => lineOp("## ")} data-tip="Heading" aria-label="Heading"><Heading size={16} /></button>
                  <button onClick={() => lineOp("- [ ] ")} data-tip="Checklist (Ctrl+Enter ticks)" aria-label="Checklist"><ListChecks size={16} /></button>
                  <button onClick={() => lineOp("- ")} data-tip="Bullet" aria-label="Bullet"><span className="bul">•</span></button>
                  <button onClick={() => lineOp("> ")} data-tip="Quote" aria-label="Quote"><Quote size={15} /></button>
                  <span className="sep" />
                  <button onClick={prompt} data-tip="Give me a prompt" aria-label="Writing prompt"><Lightbulb size={16} /></button>
                  <button onClick={insertStats} data-tip="Insert that day's numbers" aria-label="Insert numbers"><BarChart3 size={16} /></button>
                  <span className="sep" />
                  <Dropdown id="nb-paper" label="Paper style" className="paper-sel" value={ruling} onChange={setRuling} options={RULINGS.map(([k, l]) => ({ value: k, label: l }))} />
                </div>
              )}
              <div className="paper-body">
                {mode === "write"
                  ? <textarea ref={area} className="paper-text" value={draft.body} onChange={(e) => { change({ body: e.target.value }); centerCaret(e.target); }} onKeyDown={onKey} onKeyUp={(e) => { if (e.key.startsWith("Arrow") || e.key === "Enter") centerCaret(e.target); }} spellCheck placeholder={"Write anything. What went well? What pulled you off track?\n\nTip: start a line with - [ ] for a checklist."} aria-label="Page text" maxLength={30000} />
                  : <div className="paper-read"><Reader body={draft.body} onToggle={toggleLine} /></div>}
              </div>
              <div className="paper-foot">
                <SaveStatus status={status} savedAt={savedAt} draft={draft} storage={ov?.storage} open={saveInfo} setOpen={setSaveInfo} onSave={saveNow} />
                <span>{words} word{words === 1 ? "" : "s"}{words > 0 && ` · ${Math.max(1, Math.round(words / 200))} min read`}</span>
                <span className="goalbar" data-tip={`Daily writing goal: 150 words`} aria-label={`${Math.min(100, Math.round(words / 1.5))} percent of a 150-word goal`}><i style={{ width: `${Math.min(100, words / 1.5)}%` }} /></span>
                {sprint && <span className="sprint-pill" role="timer" aria-label="Writing sprint"><Timer size={13} />{String(Math.floor(sprintLeft / 60)).padStart(2, "0")}:{String(sprintLeft % 60).padStart(2, "0")}<i style={{ width: `${100 - (sprintLeft / (sprint.mins * 60)) * 100}%` }} /></span>}
                <span className="right row" style={{ gap: 4 }}>
                  <Btn size="sm" variant="quiet" onClick={() => change({ pinned: !draft.pinned })} disabled={!draft.id && !draft.body}>{draft.pinned ? <PinOff size={14} /> : <Pin size={14} />}{draft.pinned ? "Unpin" : "Pin"}</Btn>
                  <Btn size="sm" variant="quiet" onClick={exportPage} disabled={!draft.body}><FileDown size={14} />Export</Btn>
                  <Btn size="sm" variant="quiet" onClick={remove}><Trash2 size={14} />Delete</Btn>
                </span>
              </div>
            </div>

            {!zen && <div className="nb-aside">
            {cf.note && <div className="sticky-note" aria-label="That day in numbers">
              <b>That day in numbers</b>
              {c && c.seconds ? <>
                <div className="sn-row"><span>Screen time</span><b>{dur(c.seconds)}</b></div>
                <div className="sn-row"><span>Focus score</span><b>{c.score ? c.score.value : "–"}</b></div>
                <div className="sn-row"><span>Productive</span><b>{dur(c.productive)}</b></div>
                <div className="sn-row"><span>Distracting</span><b>{dur(c.distracting)}</b></div>
                <div className="sn-row"><span><Droplets size={12} /> Water</span><b>{liters(c.water_ml || 0)}</b></div>
                {c.top_apps.length > 0 && <small>Most used: {c.top_apps.map((a) => a.name).join(", ")}</small>}
              </> : <small>{c ? "No tracked activity this day." : ""}{c && c.water_ml ? ` Water: ${liters(c.water_ml)}.` : ""}</small>}
            </div>}
            <NoteHelper title={draft.title} body={draft.body} day={draft.day} id={draft.id} tags={draft.tags} onTag={addTag} onOpen={openPage} />
            </div>}
          </div>
        </main>
      </div>
    </div>
  );
}
