import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import * as Lucide from "lucide-react";
import { useDebounced, useFetch } from "../hooks.js";
import { Avatar } from "./ui.jsx";
import { cx } from "../util.js";

export const HINTS = {
  website: ["Website", "youtube.com"],
  app: ["App", "Start typing, e.g. whatsapp"],
  keyword: ["Keyword", "fifa"],
};

export function useAnchor(open, ref) {
  const [rect, setRect] = useState(null);
  useLayoutEffect(() => {
    if (!open || !ref.current) { setRect(null); return; }
    const upd = () => ref.current && setRect(ref.current.getBoundingClientRect());
    upd();
    window.addEventListener("scroll", upd, true); window.addEventListener("resize", upd);
    return () => { window.removeEventListener("scroll", upd, true); window.removeEventListener("resize", upd); };
  }, [open, ref]);
  return rect;
}
export function Floating({ rect, children, id, minWidth = 0, maxH = 320, role = "listbox", className }) {
  if (!rect) return null;
  const below = window.innerHeight - rect.bottom - 14, above = rect.top - 14, up = below < 200 && above > below;
  const style = { position: "fixed", left: Math.max(8, Math.min(rect.left, window.innerWidth - Math.max(rect.width, minWidth) - 8)), width: Math.max(rect.width, minWidth),
    maxHeight: Math.max(120, Math.min(maxH, up ? above : below)), ...(up ? { bottom: window.innerHeight - rect.top + 6 } : { top: rect.bottom + 6 }) };
  return createPortal(<div className={cx("floating", up && "up", className)} id={id} role={role} style={style} onMouseDown={(e) => e.preventDefault()}>{children}</div>, document.body);
}
export const mark = (text, q) => {
  const i = q ? text.toLowerCase().indexOf(q.toLowerCase()) : -1;
  return i < 0 ? text : <>{text.slice(0, i)}<mark>{text.slice(i, i + q.length)}</mark>{text.slice(i + q.length)}</>;
};

export function Dropdown({ value, options, onChange, label, id, className, style }) {
  const [open, setOpen] = useState(false), [sel, setSel] = useState(0);
  const btn = useRef(null), rect = useAnchor(open, btn);
  const cur = options.find((o) => o.value === value) || options[0];
  const idx = Math.max(0, options.findIndex((o) => o.value === value));
  useEffect(() => { if (!open) return; setSel(idx); const f = (e) => !btn.current?.contains(e.target) && !e.target.closest?.(".floating") && setOpen(false); document.addEventListener("mousedown", f); return () => document.removeEventListener("mousedown", f); }, [open]);
  const pick = (o) => { onChange(o.value); setOpen(false); btn.current?.focus(); };
  const key = (e) => {
    if (!open && ["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); setOpen(true); return; }
    if (!open) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setSel((n) => (n + 1) % options.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setSel((n) => (n - 1 + options.length) % options.length); }
    else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(options[sel]); }
    else if (e.key === "Escape" || e.key === "Tab") setOpen(false);
  };
  const I = cur?.icon;
  return (
    <>
      <button type="button" ref={btn} id={id} className={cx("dd-btn", open && "open", className)} style={style} role="combobox" aria-haspopup="listbox" aria-expanded={open} aria-label={label}
        aria-controls={`${id || "dd"}-list`} onClick={() => setOpen((o) => !o)} onKeyDown={key}>
        {I && <span className="dd-ico"><I size={15} /></span>}<span className="grow ellipsis">{cur?.label}</span><Lucide.ChevronDown size={16} className="dd-chev" />
      </button>
      {open && <Floating rect={rect} id={`${id || "dd"}-list`} minWidth={240}>
        {options.map((o, i) => { const OI = o.icon; return (
          <button key={o.value} type="button" role="option" aria-selected={o.value === value} className={cx("combo-item", i === sel && "hot", o.value === value && "cur")} onMouseEnter={() => setSel(i)} onClick={() => pick(o)}>
            {OI && <span className="dd-ico"><OI size={15} /></span>}
            <span className="dd-text"><b>{o.label}</b>{o.hint && <small>{o.hint}</small>}</span>
            {o.value === value && <Lucide.Check size={16} className="dd-check" />}
          </button>); })}
      </Floating>}
    </>
  );
}

export function BlockInput({ kind, value, onChange, status = { state: "idle" }, onEnter = () => {}, id = "bv" }) {
  const [open, setOpen] = useState(false), [sel, setSel] = useState(-1);
  const dv = useDebounced(value, 160);
  const sug = useFetch(kind !== "keyword" && open ? `/suggest?kind=${kind}&q=${encodeURIComponent(dv)}` : null, { silent: true });
  const items = kind === "keyword" ? [] : sug.data?.items || [];
  const box = useRef(null), rect = useAnchor(open, box);
  useEffect(() => { const f = (e) => !box.current?.contains(e.target) && !e.target.closest?.(".floating") && setOpen(false); document.addEventListener("mousedown", f); return () => document.removeEventListener("mousedown", f); }, []);
  useEffect(() => setSel(-1), [kind, dv]);
  const pick = (v) => { onChange(v); setOpen(false); };
  const key = (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setOpen(true); setSel((s) => Math.min(items.length - 1, s + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(-1, s - 1)); }
    else if (e.key === "Enter") { if (open && sel >= 0 && items[sel]) { e.preventDefault(); pick(items[sel].value); } else onEnter(); }
    else if (e.key === "Escape") setOpen(false);
  };
  const [label, ph] = HINTS[kind];
  return (
    <div className="combo" ref={box}>
      <input className={cx("input", status.state === "bad" && "bad", status.state === "ok" && "ok")} id={id} placeholder={ph} value={value} autoComplete="off" spellCheck={false}
        role="combobox" aria-expanded={open} aria-controls={`${id}-list`} aria-label={label}
        onChange={(e) => { onChange(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)} onKeyDown={key} />
      {open && (items.length > 0 || (kind !== "keyword" && !sug.loading && value.trim().length > 1 && sug.data)) && (
        <Floating rect={rect} id={`${id}-list`} maxH={340}>
          {items.length === 0 && <div className="combo-empty">No matches. {kind === "website" ? "Type the full address, like example.com." : "Type the program's name exactly."}</div>}
          {items.map((it, i) => (
            <button key={it.value} type="button" role="option" aria-selected={i === sel} className={cx("combo-item", i === sel && "hot")} onMouseEnter={() => setSel(i)} onMouseDown={(e) => { e.preventDefault(); pick(it.value); }}>
              {kind === "website" ? <Avatar name={it.value} size="sm" /> : <span className="avatar sm neutral"><Lucide.AppWindow size={13} /></span>}
              <span className="grow ellipsis">{mark(it.value, value.trim())}</span><span className={cx("combo-tag", /running/i.test(it.hint || "") && "live")}>{it.hint}</span>
            </button>
          ))}
        </Floating>
      )}
    </div>
  );
}

