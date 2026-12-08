import { Logo } from "../components/Logo.jsx";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Check, Copy, Download, Eye, EyeOff, KeyRound, Loader2, Lock, Printer, ShieldCheck, Sprout, UserRound } from "lucide-react";
import { api } from "../api.js";
import { useNow } from "../hooks.js";
import { cx, greeting, longNow } from "../util.js";

const AuthCtx = createContext(null);
export const useAuth = () => useContext(AuthCtx);

export const strength = (pw) => {
  const classes = [/[a-z]/, /[A-Z]/, /\d/, /[^\w\s]/].filter((r) => r.test(pw)).length;
  return Math.min(4, (pw.length >= 8) + (pw.length >= 12) + (classes >= 3) + (pw.length >= 16 && classes >= 2));
};
const LABELS = ["Too short", "Weak", "Okay", "Good", "Strong"];

export const Splash = ({ text = "Starting Peersive…", sub }) => (
  <div className="boot" role="status" aria-live="polite">
    <div className="boot-mark"><Logo size={56} /></div>
    <div className="boot-name">Peersive</div>
    <div className="boot-bar" aria-hidden="true"><i /></div>
    <div className="boot-text">{text}</div>
    {sub && <div className="boot-sub">{sub}</div>}
  </div>
);

function Shell({ title, lead, children, foot }) {
  return (
    <main className="auth">
      <aside className="auth-art" aria-hidden="true">
        <div className="art-brand"><span className="brand-mark"><Logo size={30} /></span><b>Peersive</b></div>
        <div className="art-copy">
          <h2>Your time, kept private.</h2>
          <ul>
            <li><ShieldCheck size={18} /><span>Your data is <b>encrypted on this computer</b> with a key made from your password.</span></li>
            <li><Lock size={18} /><span>Nothing is uploaded. Nobody can open it without signing in.</span></li>
            <li><KeyRound size={18} /><span>A recovery key is the only way back in if you forget the password.</span></li>
          </ul>
        </div>
        <svg className="art-leaves" viewBox="0 0 400 300" preserveAspectRatio="xMidYMax slice"><g fill="currentColor"><path d="M60 300c0-70 30-120 110-130-4 74-40 122-110 130z" opacity=".18" /><path d="M170 300c0-90 40-160 150-170-6 96-52 160-150 170z" opacity=".13" /><path d="M300 300c0-50 24-88 90-96-3 56-30 90-90 96z" opacity=".2" /></g></svg>
      </aside>
      <section className="auth-pane">
        <div className="auth-card">
          <div className="auth-head">
            <span className="auth-mark"><Logo size={40} /></span>
            <h1>{title}</h1>
            {lead && <p>{lead}</p>}
          </div>
          {children}
        </div>
        {foot && <div className="auth-foot">{foot}</div>}
      </section>
    </main>
  );
}

function Field({ id, label, type = "text", value, onChange, autoComplete, hint, error, autoFocus, children, ...p }) {
  const [show, setShow] = useState(false);
  const pw = type === "password";
  return (
    <div className={cx("fld", error && "has-error")}>
      <label htmlFor={id}>{label}</label>
      <div className="fld-box">
        <input id={id} className="input" type={pw && show ? "text" : type} value={value} onChange={(e) => onChange(e.target.value)} autoComplete={autoComplete} autoFocus={autoFocus}
          aria-invalid={!!error} aria-describedby={hint || error ? `${id}-d` : undefined} spellCheck={false} autoCapitalize="none" autoCorrect="off" {...p} />
        {pw && <button type="button" className="fld-eye" onClick={() => setShow((s) => !s)} aria-label={show ? "Hide password" : "Show password"} aria-pressed={show} tabIndex={-1}>{show ? <EyeOff size={17} /> : <Eye size={17} />}</button>}
      </div>
      {(error || hint) && <small id={`${id}-d`} className={error ? "err" : ""}>{error || hint}</small>}
      {children}
    </div>
  );
}

function nextStep(pw) {
  if (pw.length < 8) return `Add ${8 - pw.length} more character${8 - pw.length === 1 ? "" : "s"}.`;
  const classes = [/[a-z]/, /[A-Z]/, /\d/, /[^\w\s]/].filter((r) => r.test(pw)).length;
  if (pw.length < 12) return classes >= 3 ? `${12 - pw.length} more character${12 - pw.length === 1 ? "" : "s"} for a good one.` : "Longer is better. Try a few random words.";
  if (classes < 3) return "Mix in a capital, a number or a symbol.";
  if (pw.length < 16) return "A few more characters makes it strong.";
  return "";
}

function Meter({ pw }) {
  if (!pw) return null;
  const s = strength(pw), tip = nextStep(pw);
  return (
    <div className="pw-meter" data-s={s} aria-live="polite">
      <div className="pw-segs" aria-hidden="true">{[0, 1, 2, 3].map((i) => <i key={i} className={i < Math.max(s, 1) ? "on" : ""} />)}</div>
      <div className="pw-line"><b>{LABELS[s]}</b>{tip && <span>{tip}</span>}</div>
    </div>
  );
}

const useCooldown = (seconds) => {
  const [left, setLeft] = useState(0);
  useEffect(() => { setLeft(seconds || 0); }, [seconds]);
  useEffect(() => { if (left <= 0) return; const t = setTimeout(() => setLeft((x) => x - 1), 1000); return () => clearTimeout(t); }, [left]);
  return left;
};

function Banner({ tone = "bad", children }) {
  if (!children) return null;
  return <div className={cx("auth-banner", tone)} role="alert"><AlertTriangle size={16} /><span>{children}</span></div>;
}

function SignIn({ onDone, onForgot, retry }) {
  const [u, setU] = useState(""), [p, setP] = useState(""), [busy, setBusy] = useState(false), [error, setError] = useState(""), [shake, setShake] = useState(0);
  const [cool, setCool] = useState(retry || 0);
  const left = useCooldown(cool);
  const now = useNow(15000);
  const submit = async (e) => {
    e.preventDefault(); if (busy || left > 0) return;
    setBusy(true); setError("");
    try { onDone(await api.post("/auth/login", { username: u, password: p }, { silent: true })); }
    catch (err) {
      setError(err.message); setShake((x) => x + 1); setP("");
      const m = /(\d+) seconds/.exec(err.message); if (err.status === 429 && m) setCool(+m[1]);
    } finally { setBusy(false); }
  };
  return (
    <Shell title={greeting(now)} lead={<><span className="auth-clock">{longNow(now)}</span><br />Sign in to open your Peersive data.</>} foot={<button className="linkish" onClick={onForgot}>Forgot your password?</button>}>
      <form onSubmit={submit} className={cx("auth-form", shake && "shake")} key={shake} noValidate>
        <Banner>{left > 0 ? `Too many attempts. Try again in ${left} second${left === 1 ? "" : "s"}.` : error}</Banner>
        <Field id="u" label="Username" value={u} onChange={setU} autoComplete="username" autoFocus />
        <Field id="p" label="Password" type="password" value={p} onChange={setP} autoComplete="current-password" />
        <button className="btn primary auth-go" disabled={busy || left > 0 || !u.trim() || !p}>{busy ? <><Loader2 size={17} className="spin" />Unlocking…</> : left > 0 ? `Wait ${left}s` : "Sign in"}</button>
      </form>
    </Shell>
  );
}

function Setup({ onCreated, encryption }) {
  const [u, setU] = useState(""), [p, setP] = useState(""), [p2, setP2] = useState(""), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const userOk = u.trim().length >= 3 && u.trim().length <= 32, pwOk = p.length >= 8, match = p && p === p2;
  const submit = async (e) => {
    e.preventDefault(); if (busy || !userOk || !pwOk || !match) return;
    setBusy(true); setError("");
    try { onCreated(await api.post("/auth/setup", { username: u, password: p }, { silent: true })); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  return (
    <Shell title="Create your account" lead="This keeps your screen-time history, notes and settings private on this computer.">
      <form onSubmit={submit} className="auth-form" noValidate>
        {!encryption && <Banner>The encryption library is not installed, so Peersive will not store your data unprotected. Run <code>pip install sqlcipher3</code> and restart.</Banner>}
        <Banner>{error}</Banner>
        <Field id="u" label="Username" value={u} onChange={setU} autoComplete="username" autoFocus hint="3 to 32 characters. Letters, numbers, spaces and . _ - @" />
        <Field id="p" label="Password" type="password" value={p} onChange={setP} autoComplete="new-password" hint="At least 8 characters. A few random words work well."><Meter pw={p} /></Field>
        <Field id="p2" label="Repeat password" type="password" value={p2} onChange={setP2} autoComplete="new-password" error={p2 && !match ? "The passwords do not match." : ""} />
        <button className="btn primary auth-go" disabled={busy || !userOk || !pwOk || !match || !encryption}>{busy ? <><Loader2 size={17} className="spin" />Encrypting…</> : "Create account"}</button>
        <p className="auth-fine">Your password is never stored. If you forget it, only the recovery key you get next can unlock your data.</p>
      </form>
    </Shell>
  );
}

export function RecoveryKey({ code, username, onDone, again }) {
  const [saved, setSaved] = useState(false), [copied, setCopied] = useState(false);
  const text = `Peersive recovery key\nAccount: ${username}\nCreated: ${new Date().toLocaleString()}\n\n${code}\n\nKeep this somewhere safe and private. Anyone with this key and your data folder can open your data.\nIt is the only way back in if you forget your password.\n`;
  const copy = async () => { try { await navigator.clipboard.writeText(code); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch {  } };
  const download = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" })); a.download = "peersive-recovery-key.txt"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); };
  const printIt = () => { const w = window.open("", "_blank", "width=520,height=420"); if (!w) return; w.document.write(`<pre style="font:16px/1.6 ui-monospace,monospace;padding:24px;white-space:pre-wrap">${text.replace(/</g, "&lt;")}</pre>`); w.document.close(); w.focus(); w.print(); };
  return (
    <Shell title="Save your recovery key" lead={again ? "Your old recovery key no longer works. Keep this new one safe." : "This is shown once. It is the only way back in if you forget your password."}>
      <div className="auth-form">
        <div className="rk" aria-label="Recovery key"><code data-testid="recovery-code" tabIndex={0}>{code}</code></div>
        <div className="rk-actions">
          <button className="btn" onClick={copy}>{copied ? <><Check size={16} />Copied</> : <><Copy size={16} />Copy</>}</button>
          <button className="btn" onClick={download}><Download size={16} />Download</button>
          <button className="btn hide-sm" onClick={printIt}><Printer size={16} />Print</button>
        </div>
        <Banner tone="warn">Store it away from this computer, like a password manager or a printed copy. Without your password or this key, nobody, including us, can recover your data.</Banner>
        <label className="auth-check"><input type="checkbox" checked={saved} onChange={(e) => setSaved(e.target.checked)} /><span>I saved my recovery key somewhere safe</span></label>
        <button className="btn primary auth-go" disabled={!saved} onClick={onDone}>Continue</button>
      </div>
    </Shell>
  );
}

const dashed = (s) => s.toUpperCase().replace(/[^A-Z2-7]/g, "").slice(0, 24).replace(/(.{4})(?=.)/g, "$1-");
function Recover({ onDone, onBack }) {
  const [k, setK] = useState(""), [p, setP] = useState(""), [p2, setP2] = useState(""), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const keyOk = k.replace(/-/g, "").length === 24, pwOk = p.length >= 8, match = p && p === p2;
  const submit = async (e) => {
    e.preventDefault(); if (busy || !keyOk || !pwOk || !match) return;
    setBusy(true); setError("");
    try { onDone(await api.post("/auth/recover", { recovery_code: k, new_password: p }, { silent: true })); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  return (
    <Shell title="Reset your password" lead="Enter the recovery key you saved when you made your account." foot={<button className="linkish" onClick={onBack}>Back to sign in</button>}>
      <form onSubmit={submit} className="auth-form" noValidate>
        <Banner>{error}</Banner>
        <Field id="k" label="Recovery key" value={k} onChange={(v) => setK(dashed(v))} autoComplete="off" autoFocus placeholder="XXXX-XXXX-XXXX-XXXX-XXXX-XXXX" className="mono" />
        <Field id="p" label="New password" type="password" value={p} onChange={setP} autoComplete="new-password"><Meter pw={p} /></Field>
        <Field id="p2" label="Repeat new password" type="password" value={p2} onChange={setP2} autoComplete="new-password" error={p2 && !match ? "The passwords do not match." : ""} />
        <button className="btn primary auth-go" disabled={busy || !keyOk || !pwOk || !match}>{busy ? <><Loader2 size={17} className="spin" />Checking…</> : "Reset and sign in"}</button>
      </form>
    </Shell>
  );
}

export default function AuthGate({ children }) {
  const [st, setSt] = useState(null);
  const [view, setView] = useState("login");
  const [recovery, setRecovery] = useState(null);
  const [offline, setOffline] = useState(false);
  const lastPing = useRef(0);

  const load = useCallback(async () => {
    try { setSt(await api.get("/auth/status", { silent: true })); setOffline(false); }
    catch { setOffline(true); }
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (!offline) return; const t = setInterval(load, 900); return () => clearInterval(t); }, [offline, load]);
  useEffect(() => { const f = () => { setView("login"); load(); }; window.addEventListener("peersive-locked", f); return () => window.removeEventListener("peersive-locked", f); }, [load]);

  const signedIn = !!st?.signed_in;
  useEffect(() => {
    if (!signedIn) return;
    const ping = () => { const now = Date.now(); if (now - lastPing.current > 45000) { lastPing.current = now; api.post("/auth/ping", {}, { silent: true }).catch(() => {}); } };
    const ev = ["pointerdown", "keydown", "wheel", "touchstart"];
    ev.forEach((e) => addEventListener(e, ping, { passive: true }));
    return () => ev.forEach((e) => removeEventListener(e, ping));
  }, [signedIn]);

  const signOut = useCallback(async () => { try { await api.post("/auth/logout", {}, { silent: true }); } catch {  } setView("login"); await load(); }, [load]);
  const ctx = useMemo(() => ({ user: st?.username, signOut, idleMinutes: st?.idle_minutes, encryption: st?.encryption, refresh: load }), [st, signOut, load]);

  if (offline) return <Splash text="Starting Peersive…" sub="Waiting for the app to come up" />;
  if (!st) return <Splash />;
  if (recovery) return <RecoveryKey code={recovery.code} username={recovery.username} onDone={() => { setRecovery(null); setSt(recovery.status); }} />;
  if (signedIn) return <AuthCtx.Provider value={ctx}>{children}</AuthCtx.Provider>;
  if (!st.configured) return <Setup encryption={st.encryption} onCreated={(r) => { setRecovery({ code: r.recovery_code, username: r.username, status: { ...r, recovery_code: undefined } }); }} />;
  if (view === "recover") return <Recover onBack={() => setView("login")} onDone={(r) => { setSt(r); setView("login"); }} />;
  return <SignIn retry={st.retry_after} onForgot={() => setView("recover")} onDone={(r) => setSt(r)} />;
}
