import { useEffect, useMemo, useRef, useState } from "react";
import { CalendarDays, ChevronLeft, ChevronRight, Clock } from "lucide-react";
import { Floating, useAnchor, mark } from "./Combo.jsx";
import { cx } from "../util.js";

const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const parse = (s) => { const [y, m, d] = (s || "").split("-").map(Number); return y ? new Date(y, m - 1, d) : new Date(); };
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DOW = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];

function useClose(open, setOpen, ref) {
  useEffect(() => {
    if (!open) return;
    const f = (e) => !ref.current?.contains(e.target) && !e.target.closest?.(".floating") && setOpen(false);
    const k = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k);
    return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); };
  }, [open]);
}

export function DateField({ value, onChange, min, max, id, label, style, className, long = false }) {
  const [open, setOpen] = useState(false), [view, setView] = useState(() => parse(value));
  const btn = useRef(null), rect = useAnchor(open, btn);
  useClose(open, setOpen, btn);
  useEffect(() => { if (open) setView(parse(value)); }, [open]);
  const sel = parse(value), todayS = ymd(new Date());
  const cells = useMemo(() => {
    const first = new Date(view.getFullYear(), view.getMonth(), 1);
    const lead = (first.getDay() + 6) % 7, start = new Date(first); start.setDate(1 - lead);
    return Array.from({ length: 42 }, (_, i) => { const d = new Date(start); d.setDate(start.getDate() + i); return d; });
  }, [view]);
  const dis = (s) => (min && s < min) || (max && s > max);
  const pick = (s) => { if (dis(s)) return; onChange(s); setOpen(false); btn.current?.focus(); };
  const nav = (n) => setView((v) => new Date(v.getFullYear(), v.getMonth() + n, 1));
  const text = value ? sel.toLocaleDateString(undefined, long ? { weekday: "short", day: "numeric", month: "short", year: "numeric" } : { day: "numeric", month: "short", year: "numeric" }) : "Pick a date";
  const yest = ymd(new Date(Date.now() - 864e5));
  return (
    <>
      <button type="button" ref={btn} id={id} className={cx("dd-btn", open && "open", className)} style={style} aria-haspopup="dialog" aria-expanded={open} aria-label={label} onClick={() => setOpen((o) => !o)}>
        <span className="dd-ico"><CalendarDays size={15} /></span><span className="grow ellipsis">{text}</span>
      </button>
      {open && <Floating rect={rect} minWidth={286} maxH={420} role="dialog" className="cal">
        <div className="cal-head">
          <button type="button" className="icon-btn" aria-label="Previous month" onClick={() => nav(-1)}><ChevronLeft size={16} /></button>
          <b>{MONTHS[view.getMonth()]} {view.getFullYear()}</b>
          <button type="button" className="icon-btn" aria-label="Next month" onClick={() => nav(1)} disabled={max && ymd(new Date(view.getFullYear(), view.getMonth() + 1, 1)) > max}><ChevronRight size={16} /></button>
        </div>
        <div className="cal-grid">
          {DOW.map((d) => <span key={d} className="cal-dow">{d}</span>)}
          {cells.map((d) => { const s = ymd(d); return (
            <button key={s} type="button" disabled={dis(s)} className={cx("cal-day", d.getMonth() !== view.getMonth() && "out", s === todayS && "today", s === value && "sel")} onClick={() => pick(s)} aria-label={d.toDateString()}>{d.getDate()}</button>); })}
        </div>
        <div className="cal-foot">
          <button type="button" className="btn sm ghost" disabled={dis(yest)} onClick={() => pick(yest)}>Yesterday</button>
          <button type="button" className="btn sm ghost" disabled={dis(todayS)} onClick={() => pick(todayS)}>Today</button>
        </div>
      </Floating>}
    </>
  );
}

export function TimeField({ value, onChange, max, step = 5, id, label, style, className }) {
  const [open, setOpen] = useState(false);
  const btn = useRef(null), rect = useAnchor(open, btn), hCol = useRef(null), mCol = useRef(null);
  useClose(open, setOpen, btn);
  const [h, m] = (value || "09:00").split(":").map(Number);
  const [mh, mm] = max ? max.split(":").map(Number) : [23, 59];
  const over = (hh, mi) => hh > mh || (hh === mh && mi > mm);
  const set = (hh, mi) => { if (!over(hh, mi)) onChange(`${pad(hh)}:${pad(mi)}`); };
  useEffect(() => { if (!open) return; requestAnimationFrame(() => { hCol.current?.querySelector(".sel")?.scrollIntoView({ block: "center" }); mCol.current?.querySelector(".sel")?.scrollIntoView({ block: "center" }); }); }, [open]);
  const mins = Array.from({ length: Math.ceil(60 / step) }, (_, i) => i * step);
  const label12 = (hh, mi) => `${hh % 12 || 12}:${pad(mi)} ${hh < 12 ? "AM" : "PM"}`;
  const now = new Date();
  return (
    <>
      <button type="button" ref={btn} id={id} className={cx("dd-btn", open && "open", className)} style={style} aria-haspopup="dialog" aria-expanded={open} aria-label={label} onClick={() => setOpen((o) => !o)}>
        <span className="dd-ico"><Clock size={15} /></span><span className="grow ellipsis">{value ? label12(h, m) : "Pick a time"}</span>
      </button>
      {open && <Floating rect={rect} minWidth={236} maxH={330} role="dialog" className="tp">
        <div className="tp-cols">
          <div className="tp-col" ref={hCol} role="listbox" aria-label="Hour">{Array.from({ length: 24 }, (_, i) => i).map((i) => <button key={i} type="button" disabled={over(i, 0)} className={cx("tp-i", i === h && "sel")} onClick={() => set(i, over(i, m) ? 0 : m)}>{pad(i)}</button>)}</div>
          <div className="tp-col" ref={mCol} role="listbox" aria-label="Minute">{mins.map((i) => <button key={i} type="button" disabled={over(h, i)} className={cx("tp-i", Math.floor(m / step) * step === i && "sel")} onClick={() => set(h, i)}>{pad(i)}</button>)}</div>
        </div>
        <div className="cal-foot">
          <button type="button" className="btn sm ghost" disabled={over(now.getHours(), now.getMinutes())} onClick={() => { set(now.getHours(), Math.floor(now.getMinutes() / step) * step); }}>Now</button>
          <button type="button" className="btn sm primary" onClick={() => setOpen(false)}>Done</button>
        </div>
      </Floating>}
    </>
  );
}

export function ComboField({ value, onChange, options = [], placeholder, id, label, className, onEnter }) {
  const [open, setOpen] = useState(false), [sel, setSel] = useState(-1);
  const box = useRef(null), rect = useAnchor(open, box);
  useClose(open, setOpen, box);
  const q = (value || "").trim().toLowerCase();
  const items = options.filter((o) => o.toLowerCase().includes(q) && o.toLowerCase() !== q).slice(0, 8);
  useEffect(() => setSel(-1), [value]);
  const pick = (v) => { onChange(v); setOpen(false); };
  const key = (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setOpen(true); setSel((s) => Math.min(items.length - 1, s + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(-1, s - 1)); }
    else if (e.key === "Enter") { if (open && sel >= 0 && items[sel]) { e.preventDefault(); pick(items[sel]); } else onEnter?.(); }
    else if (e.key === "Escape") setOpen(false);
  };
  return (
    <div className="combo" ref={box}>
      <input id={id} className={cx("input", className)} placeholder={placeholder} value={value} autoComplete="off" aria-label={label} role="combobox" aria-expanded={open}
        onChange={(e) => { onChange(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)} onKeyDown={key} />
      {open && items.length > 0 && <Floating rect={rect} maxH={260}>
        {items.map((o, i) => <button key={o} type="button" role="option" aria-selected={i === sel} className={cx("combo-item", i === sel && "hot")} onMouseEnter={() => setSel(i)} onMouseDown={(e) => { e.preventDefault(); pick(o); }}><span className="grow ellipsis">{mark(o, value.trim())}</span></button>)}
      </Floating>}
    </div>
  );
}
