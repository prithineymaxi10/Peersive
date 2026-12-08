import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { cx, hueOf, logoFor } from "../util.js";
import { useApp } from "../store.jsx";

export const Card = ({ className, flush, children, ...p }) => <section className={cx("card", flush && "flush", className)} {...p}>{children}</section>;
export const CardHead = ({ title, sub, children }) => (
  <div className="card-head"><h2>{title}</h2>{sub && <span className="sub">{sub}</span>}{children && <div className="right row">{children}</div>}</div>
);
export const PageHead = ({ title, sub, children }) => (
  <div className="page-head"><div><h1>{title}</h1>{sub && <p>{sub}</p>}</div>{children && <div className="actions">{children}</div>}</div>
);
export const Btn = ({ variant, size, icon, className, children, ...p }) => (
  <button className={cx("btn", variant, size, icon && "icon", className)} {...p}>{children}</button>
);
export const Switch = ({ checked, onChange, label, ...p }) => (
  <label className="switch"><input type="checkbox" checked={!!checked} onChange={(e) => onChange(e.target.checked)} aria-label={label} {...p} /><i /></label>
);
export function Seg({ value, options, onChange, size, label }) {
  return (
    <div className={cx("seg", size)} role="group" aria-label={label}>
      {options.map(([k, l]) => <button key={k} type="button" aria-pressed={value === k} onClick={() => onChange(k)}>{l}</button>)}
    </div>
  );
}
export const Chip = ({ tone, className, children, ...p }) => <span className={cx("chip", tone, className)} {...p}>{children}</span>;
export const Field = ({ label, hint, error, ok, className, children, htmlFor, style }) => (
  <div className={cx("field", className)} style={style}>
    {label && <label htmlFor={htmlFor}>{label}</label>}{children}
    {error ? <div className="field-err">{error}</div> : ok ? <div className="field-ok">{ok}</div> : hint ? <div className="hint">{hint}</div> : null}
  </div>
);
export const Progress = ({ value, tone }) => <div className={cx("progress", tone)} role="progressbar" aria-valuenow={Math.round(Math.min(100, value))} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${Math.max(0, Math.min(100, value))}%` }} /></div>;
export const Skeleton = ({ h = 120, w = "100%", r }) => <div className="skeleton" style={{ height: h, width: w, borderRadius: r }} />;

export function Empty({ icon: Icon, title, body, children }) {
  return <div className="empty">{Icon && <Icon size={34} strokeWidth={1.6} />}<strong>{title}</strong>{body && <p>{body}</p>}{children}</div>;
}

export function Avatar({ name, size }) {
  const logo = logoFor(name);
  if (logo) return <span className={cx("avatar", size)}><img src={`/assets/logos/${logo}`} alt="" loading="lazy" /></span>;
  const letter = (String(name || "?").replace(/^www\./, "").trim()[0] || "?").toUpperCase();
  return <span className={cx("avatar", size)} style={{ background: `hsl(${hueOf(name)} 42% 42%)` }}>{letter}</span>;
}

export function Modal({ onClose, wide, children, label }) {
  const ref = useRef(null);
  useEffect(() => {
    const k = (e) => e.key === "Escape" && onClose?.();
    document.addEventListener("keydown", k);
    const prev = document.activeElement;
    ref.current?.querySelector("[autofocus],input,button,select,textarea")?.focus();
    return () => { document.removeEventListener("keydown", k); prev?.focus?.(); };
  }, [onClose]);
  return createPortal(
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div className={cx("dialog", wide && "wide")} role="dialog" aria-modal="true" aria-label={label} ref={ref}>{children}</div>
    </div>, document.body);
}

export function ConfirmHost() {
  const { confirmState, setConfirmState } = useApp();
  if (!confirmState) return null;
  const done = (v) => { confirmState.resolve(v); setConfirmState(null); };
  return (
    <Modal onClose={() => done(false)} label={confirmState.title}>
      <h2>{confirmState.title}</h2>
      {confirmState.body && <p className="ink2" style={{ marginTop: 8 }}>{confirmState.body}</p>}
      <div className="actions">
        <Btn onClick={() => done(false)}>Cancel</Btn>
        <Btn variant={confirmState.danger ? "danger" : "primary"} onClick={() => done(true)} autoFocus>{confirmState.confirm || "Confirm"}</Btn>
      </div>
    </Modal>
  );
}

export function Toasts() {
  const { toasts, dismissToast } = useApp();
  return (
    <div className="toasts" role="status" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={cx("toast", t.tone)}>
          <span className="ti">{t.icon || (t.tone === "good" ? "✓" : t.tone === "bad" ? "!" : "i")}</span>
          <div className="grow"><b>{t.title}</b>{t.message && <span>{t.message}</span>}</div>
          {t.action && <button className="toast-action" onClick={() => { t.action.onClick(); dismissToast(t.id); }}>{t.action.label}</button>}
          <button className="btn quiet icon sm" style={{ color: "inherit" }} onClick={() => dismissToast(t.id)} aria-label="Dismiss"><X size={15} /></button>
        </div>
      ))}
    </div>
  );
}

export function TooltipHost() {
  const el = useRef(null);
  useEffect(() => {
    const t = el.current;
    const move = (e) => {
      const target = e.target.closest?.("[data-tip]");
      if (!target) { t.classList.remove("show"); return; }
      if (t.dataset.src !== target.dataset.tip) { t.innerHTML = target.dataset.tip; t.dataset.src = target.dataset.tip; }
      const r = t.getBoundingClientRect();
      let x = e.clientX + 14, y = e.clientY + 16;
      if (x + r.width > innerWidth - 8) x = e.clientX - r.width - 14;
      if (y + r.height > innerHeight - 8) y = e.clientY - r.height - 12;
      t.style.left = x + "px"; t.style.top = y + "px"; t.classList.add("show");
    };
    const hide = () => t.classList.remove("show");
    document.addEventListener("pointermove", move); document.addEventListener("pointerleave", hide); document.addEventListener("pointerdown", hide); window.addEventListener("hashchange", hide); window.addEventListener("scroll", hide, true);
    return () => { document.removeEventListener("pointermove", move); document.removeEventListener("pointerleave", hide); document.removeEventListener("pointerdown", hide); window.removeEventListener("hashchange", hide); window.removeEventListener("scroll", hide, true); };
  }, []);
  return <div className="tip" ref={el} role="tooltip" />;
}

export function useAutosaveStatus() {
  const [s, set] = useState("");
  return [s, set];
}
