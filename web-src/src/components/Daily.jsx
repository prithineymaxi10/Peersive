import { useEffect, useRef, useState } from "react";
import { BookOpenText, Check, Copy, Flame, Heart, Quote, RefreshCw, Sparkles, Sunrise, X } from "lucide-react";
import { useApp } from "../store.jsx";
import { useFetch } from "../hooks.js";
import { api } from "../api.js";
import { Modal } from "./ui.jsx";
import { cx, greeting } from "../util.js";

export const THEME_HUE = {
  focus: ["#6366f1", "#8b5cf6"], calm: ["#06b6d4", "#3b82f6"], rest: ["#8b5cf6", "#ec4899"], health: ["#0ea5e9", "#14b8a6"],
  growth: ["#10b981", "#84cc16"], time: ["#f59e0b", "#f97316"], nature: ["#22c55e", "#0d9488"], resilience: ["#ef4444", "#f97316"],
};
export const hueStyle = (t) => { const [a, b] = THEME_HUE[t] || THEME_HUE.growth; return { "--t1": a, "--t2": b }; };

export function useSaved(kind, item, onChange) {
  const [saved, setSaved] = useState(!!item?.saved);
  useEffect(() => setSaved(!!item?.saved), [item?.id, item?.saved]);
  const toggle = async () => { const v = !saved; setSaved(v); try { await api.post("/daily/save", { kind, id: item.id, saved: v }); onChange?.(v); } catch { setSaved(!v); } };
  return [saved, toggle];
}

const paragraphs = (text) => { const s = text.split(/(?<=[.!?])\s+(?=[A-Z"“])/); const out = []; for (let i = 0; i < s.length; i += 2) out.push(s.slice(i, i + 2).join(" ")); return out; };

export function QuoteArt({ q, big, onSaved, onAnother, busy, children }) {
  const [saved, toggle] = useSaved("quote", q, onSaved);
  const [copied, setCopied] = useState(false);
  const copy = async () => { try { await navigator.clipboard.writeText(`“${q.text}” — ${q.author}`); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch {  } };
  return (
    <figure className={cx("quote-art", big && "big")} style={hueStyle(q.theme)}>
      <span className="qa-orb a" /><span className="qa-orb b" /><span className="qa-orb c" />
      <Quote className="qa-mark" size={big ? 64 : 44} strokeWidth={1.4} />
      <div className="qa-tag">{q.theme_name}</div>
      <blockquote key={q.id}>{q.text}</blockquote>
      <figcaption>{q.author}</figcaption>
      <div className="qa-actions">
        <button className={cx("qa-btn", saved && "on")} onClick={toggle} aria-pressed={saved} aria-label={saved ? "Remove from saved" : "Save this quote"}><Heart size={16} fill={saved ? "currentColor" : "none"} />{saved ? "Saved" : "Save"}</button>
        <button className="qa-btn" onClick={copy}>{copied ? <Check size={16} /> : <Copy size={16} />}{copied ? "Copied" : "Copy"}</button>
        {onAnother && <button className="qa-btn" onClick={onAnother} disabled={busy}><RefreshCw size={16} className={busy ? "spin" : ""} />Another</button>}
        {children}
      </div>
    </figure>
  );
}

export function StoryReader({ s, onSaved, onAnother, busy, compact }) {
  const [saved, toggle] = useSaved("story", s, onSaved);
  return (
    <article className={cx("story", compact && "compact")} style={hueStyle(s.theme)}>
      <header>
        <span className="story-ico"><BookOpenText size={20} /></span>
        <div className="grow"><span className="qa-tag dark">{s.theme_name} · {s.minutes} min read</span><h3 key={s.id}>{s.title}</h3></div>
        <button className={cx("qa-btn light", saved && "on")} onClick={toggle} aria-pressed={saved} aria-label={saved ? "Remove from saved" : "Save this story"}><Heart size={16} fill={saved ? "currentColor" : "none"} />{saved ? "Saved" : "Save"}</button>
      </header>
      <div className="story-body">{paragraphs(s.text).map((p, i) => <p key={i} className={i === 0 ? "drop" : ""}>{p}</p>)}</div>
      <footer><Sparkles size={16} /><span><b>The point</b>{s.moral}</span></footer>
      {onAnother && <button className="qa-btn light" onClick={onAnother} disabled={busy}><RefreshCw size={16} className={busy ? "spin" : ""} />Another story</button>}
    </article>
  );
}

export function WeekDots({ week = [] }) {
  return <div className="week-dots" aria-label="Last seven days">{week.map((d) => <span key={d.date} className={cx(d.seen && "on")} title={new Date(d.date + "T12:00").toLocaleDateString(undefined, { weekday: "long" })}>{new Date(d.date + "T12:00").toLocaleDateString(undefined, { weekday: "narrow" })}</span>)}</div>;
}

export function DailyHost() {
  const { settings, dailyOpen, setDailyOpen } = useApp();
  const { data, reload } = useFetch("/daily", { silent: true });
  const [tab, setTab] = useState("quote"), [q, setQ] = useState(null), [s, setS] = useState(null), [busy, setBusy] = useState(false);
  const auto = useRef(false);
  useEffect(() => { if (data) { setQ(data.quote); setS(data.story); } }, [data]);
  useEffect(() => { if (data && !auto.current && settings?.onboarded && settings?.daily_popup && !data.seen) { auto.current = true; setDailyOpen(true); } }, [data, settings, setDailyOpen]);
  const close = async () => { setDailyOpen(false); if (data && !data.seen) { try { await api.post("/daily/seen", {}); reload(); } catch {  } } };
  const another = async (kind) => { setBusy(true); try { const it = await api.get(`/daily/random?kind=${kind}&exclude=${(kind === "quote" ? q : s).id}`, { silent: true }); kind === "quote" ? setQ(it) : setS(it); } finally { setBusy(false); } };
  useEffect(() => { if (dailyOpen) setTab("quote"); }, [dailyOpen]);
  if (!dailyOpen || !q || !s) return null;
  const greet = greeting();
  return (
    <Modal onClose={close} wide label="Your daily quote and story">
      <div className="daily-modal">
        <div className="dm-top">
          <span className="dm-greet"><Sunrise size={18} />{greet}</span>
          {data.streak > 0 && <span className="chip warn"><Flame size={13} />{data.streak}-day streak</span>}
          <button className="dm-x" onClick={close} aria-label="Close" data-tip="Close (Esc)"><X size={19} strokeWidth={2.4} /></button>
        </div>
        <p className="dm-reason">{data.reason}</p>
        <div className="dm-tabs" role="tablist"><button role="tab" aria-selected={tab === "quote"} onClick={() => setTab("quote")}><Quote size={15} />Quote</button><button role="tab" aria-selected={tab === "story"} onClick={() => setTab("story")}><BookOpenText size={15} />Story · {s.minutes} min</button></div>
        {tab === "quote" ? <QuoteArt q={q} big busy={busy} onAnother={() => another("quote")} /> : <StoryReader s={s} compact busy={busy} onAnother={() => another("story")} />}
        <div className="dm-foot"><WeekDots week={data.week} /><button className="btn primary" onClick={close}><Sunrise size={16} />Start my day</button></div>
      </div>
    </Modal>
  );
}
