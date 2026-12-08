import { useState } from "react";
import { Database, KeyRound, LogOut, ShieldCheck, TimerReset } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { Btn, Card, CardHead, Chip, Field, Seg } from "../components/ui.jsx";
import { RecoveryKey, strength, useAuth } from "./Auth.jsx";

const LABELS = ["Too short", "Weak", "Okay", "Good", "Strong"];
function Pw({ id, label, value, onChange, auto, error }) {
  return (
    <Field label={label} htmlFor={id} error={error}>
      <input id={id} className="input" type="password" value={value} onChange={(e) => onChange(e.target.value)} autoComplete={auto} />
    </Field>
  );
}

export function SecurityTab() {
  const { user, signOut } = useAuth();
  const { settings, saveSettings, toast } = useApp();
  const [cur, setCur] = useState(""), [n1, setN1] = useState(""), [n2, setN2] = useState(""), [busy, setBusy] = useState(false);
  const [rkPw, setRkPw] = useState(""), [newKey, setNewKey] = useState(null);
  const ok = cur && n1.length >= 8 && n1 === n2;
  const change = async (e) => {
    e.preventDefault(); if (!ok || busy) return; setBusy(true);
    try { await api.post("/auth/password", { current: cur, new: n1 }); setCur(""); setN1(""); setN2(""); toast({ tone: "good", title: "Password changed", message: "Use the new one next time you sign in." }); }
    catch {  } finally { setBusy(false); }
  };
  const regen = async (e) => {
    e.preventDefault(); if (!rkPw || busy) return; setBusy(true);
    try { const r = await api.post("/auth/recovery-key", { password: rkPw }); setRkPw(""); setNewKey(r.recovery_code); } catch {  } finally { setBusy(false); }
  };
  if (newKey) return <RecoveryKey again code={newKey} username={user} onDone={() => setNewKey(null)} />;
  const idle = settings.auto_lock_minutes ?? 60;
  return (
    <>
      <Card><CardHead title="Your account"><Chip tone="good"><ShieldCheck size={13} />Encrypted</Chip></CardHead>
        <div className="row wrap" style={{ gap: 12, marginBottom: 14 }}><span className="user-av" style={{ width: 40, height: 40, fontSize: 17 }}>{(user || "?")[0].toUpperCase()}</span><div className="grow"><b>{user}</b><div className="hint">Signed in on this computer</div></div><Btn onClick={signOut}><LogOut size={15} />Sign out</Btn></div>
        <ul className="sec-facts">
          <li><Database size={16} /><span>Your database is encrypted on disk with AES-256 (SQLCipher). Pictures are encrypted too.</span></li>
          <li><KeyRound size={16} /><span>The key comes from your password and is only held in memory while Peersive runs. Your password is never stored.</span></li>
          <li><ShieldCheck size={16} /><span>After a restart, tracking resumes as soon as you sign in. Until then nothing can be read.</span></li>
        </ul>
      </Card>
      <Card style={{ marginTop: 18 }}><CardHead title="Sign out automatically" />
        <div className="row wrap" style={{ gap: 12 }}><TimerReset size={18} className="muted" /><div className="grow" style={{ minWidth: 200 }}><b>After no activity for</b><div className="hint">Tracking and blocking keep running; only this window is signed out.</div></div>
          <Seg size="sm" label="Sign out after" value={String(idle)} options={[["0", "Never"], ["15", "15 min"], ["60", "1 hour"], ["240", "4 hours"]]} onChange={(v) => saveSettings({ auto_lock_minutes: +v })} /></div>
      </Card>
      <div className="sec-grid" style={{ marginTop: 18 }}>
        <form className="sec-box" onSubmit={change}><h3>Change password</h3>
          <Pw id="cp" label="Current password" value={cur} onChange={setCur} auto="current-password" />
          <Pw id="np" label="New password" value={n1} onChange={setN1} auto="new-password" />
          {n1 && <div className="hint">Strength: {LABELS[strength(n1)]}</div>}
          <Pw id="np2" label="Repeat new password" value={n2} onChange={setN2} auto="new-password" error={n2 && n1 !== n2 ? "The passwords do not match." : ""} />
          <Btn variant="primary" disabled={!ok || busy}>Change password</Btn></form>
        <form className="sec-box" onSubmit={regen}><h3>New recovery key</h3>
          <p className="hint">Makes a new key and cancels the old one. Do this if you lost it or someone else might have seen it.</p>
          <Pw id="rp" label="Your password" value={rkPw} onChange={setRkPw} auto="current-password" />
          <Btn disabled={!rkPw || busy}><KeyRound size={15} />Make a new key</Btn></form>
      </div>
    </>
  );
}
