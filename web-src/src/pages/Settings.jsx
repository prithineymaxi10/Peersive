import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BrainCircuit, Lock, Bell, Check, Copy, Database, Download, Droplets, Layers, Moon, Palette, Plug, Plus, Info, ShieldBan, Smartphone, Timer, Trash2, TriangleAlert, Upload } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useFetch, useLocal } from "../hooks.js";
import { Btn, Card, CardHead, Chip, Field, PageHead, Seg, Switch } from "../components/ui.jsx";
import { cx, download, dur } from "../util.js";
import { Dropdown } from "../components/Combo.jsx";
import { SecurityTab } from "../auth/Security.jsx";
import Connections from "../components/Connections.jsx";

const ACCENTS = { ultramarine: "#3b5bdb", teal: "#0e9f6e", violet: "#7048e8", rose: "#d6336c", graphite: "#495057" };
const CLS = [["productive", "Productive"], ["neutral", "Neutral"], ["distracting", "Distracting"]];
const TABS = [["general", "Appearance", Palette], ["tracking", "Tracking", Timer], ["blocking", "Blocking", ShieldBan], ["wellbeing", "Wellbeing", Droplets], ["categories", "Categories", Layers], ["connections", "Phone & plugins", Smartphone], ["extension", "Browser extension", Plug], ["security", "Security", Lock], ["data", "Your data", Database], ["about", "About", Info]];

const Option = ({ title, hint, children }) => <div className="option"><div className="grow"><b>{title}</b>{hint && <div className="hint">{hint}</div>}</div>{children}</div>;
function Num({ value, min, max, unit, onSave, step = 1, float }) {
  const [v, setV] = useState(String(value));
  useEffect(() => setV(String(value)), [value]);
  const commit = () => { const n = float ? parseFloat(v) : parseInt(v, 10); if (Number.isFinite(n) && n !== value) onSave(Math.max(min, Math.min(max, n))); else setV(String(value)); };
  return <span className="row" style={{ gap: 8 }}><input className="input" type="number" min={min} max={max} step={step} value={v} onChange={(e) => setV(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} style={{ width: 88, height: 32 }} /><span className="muted">{unit}</span></span>;
}

function Where() {
  const { data } = useFetch("/data-location");
  const { toast } = useApp();
  const open = (which) => api.post("/data-location/open", { which }).catch((e) => toast({ tone: "warn", title: "Could not open the folder", message: e.message }));
  if (!data) return null;
  const Row = ({ title, hint, path, which }) => (
    <Option title={title} hint={hint}>
      <span className="row" style={{ gap: 8, minWidth: 0 }}><code className="kbd" style={{ wordBreak: "break-all", maxWidth: 340, textAlign: "left" }}>{path}</code>
        <Btn size="sm" onClick={() => open(which)}>Open</Btn>
        <Btn size="sm" onClick={() => navigator.clipboard?.writeText(path).then(() => toast({ tone: "good", title: "Path copied" }))}><Copy size={14} />Copy</Btn></span>
    </Option>);
  return <><Row title="Your data" hint="Database (encrypted), notes, pictures, settings." path={data.data} which="data" />
    <Row title={data.installed ? "The program" : "The source folder"} hint="Where Peersive itself is installed." path={data.program} which="program" /></>;
}

const hourLabel = (h) => (h === 0 || h === 24 ? "12:00 AM" : h === 12 ? "12:00 PM" : h < 12 ? `${h}:00 AM` : `${h - 12}:00 PM`);
const HOURS = Array.from({ length: 25 }, (_, h) => ({ value: h, label: hourLabel(h) }));
function Autostart() {
  const { toast } = useApp();
  const a = useFetch("/autostart");
  return <Switch checked={!!a.data?.enabled} label="Start Peersive when I sign in" onChange={async (v) => { const r = await api.post("/autostart", { enabled: v }); a.reload(); if (!r.ok) toast({ tone: "warn", title: "Couldn't change it", message: "Your system did not allow Peersive to add a start-up entry." }); }} />;
}

function NameField({ value, onSave }) {
  const [v, setV] = useState(value);
  useEffect(() => setV(value), [value]);
  const commit = () => { const t = v.trim(); if (t !== value) onSave(t); };
  return <input className="input" value={v} maxLength={40} placeholder="Your first name" aria-label="Your name" onChange={(e) => setV(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} style={{ width: 200, height: 32 }} />;
}

function Categories() {
  const { saveSettings, toast } = useApp();
  const { data, reload, setData } = useFetch("/categories");
  const [name, setName] = useState(""), [cat, setCat] = useState("");
  const list = (data?.categories || []).filter((c) => c !== "Uncategorized");
  useEffect(() => { if (!cat && list.length) setCat(list[0]); }, [list.length]);
  if (!data) return null;
  const clsOf = (c) => data.classes.productive.includes(c) ? "productive" : data.classes.distracting.includes(c) ? "distracting" : "neutral";
  const setClass = async (c, to) => {
    const p = new Set(data.classes.productive), d = new Set(data.classes.distracting); p.delete(c); d.delete(c);
    if (to === "productive") p.add(c); if (to === "distracting") d.add(c);
    const classes = { productive: [...p], distracting: [...d] };
    setData({ ...data, classes }); await saveSettings({ category_classes: classes }); toast({ tone: "good", title: "Saved", ms: 1300 });
  };
  const add = async () => { if (!name.trim()) return; try { await api.post("/categories/custom", { name: name.trim(), category: cat }); setName(""); toast({ tone: "good", title: "Rule added", message: "New activity will use it." }); reload(); } catch {  } };
  return (
    <Card><CardHead title="Categories" sub="Decide which kinds of activity count as productive or distracting. It drives your focus score." />
      {list.map((c) => <div className="list-row" style={{ padding: "7px 0" }} key={c}><div className="grow">{c}</div><Seg size="sm" label={c} value={clsOf(c)} options={CLS} onChange={(k) => setClass(c, k)} /></div>)}
      <div className="divider" />
      <Field label="Custom rules" hint="Your own rules win over the built-in list. Use a site (notion.so) or an app name.">
        <div className="row wrap"><input className="input grow" placeholder="notion.so" style={{ minWidth: 140 }} autoComplete="off" value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && add()} aria-label="Site or app" />
          <Dropdown id="set-cat" label="Category" style={{ width: 230 }} value={cat} onChange={setCat} options={list.map((c) => ({ value: c, label: c }))} />
          <Btn onClick={add} disabled={!name.trim()}><Plus size={16} />Add</Btn></div>
      </Field>
      {data.custom.map((c) => <div className="list-row" key={c.id}><div className="grow"><b style={{ fontWeight: 580 }}>{c.name}</b></div><Chip>{c.category}</Chip><Btn variant="quiet" icon size="sm" aria-label={`Remove rule for ${c.name}`} onClick={async () => { await api.del(`/categories/custom/${c.id}`); reload(); }}><Trash2 size={16} /></Btn></div>)}
    </Card>
  );
}

export default function Settings() {
  const { settings, saveSettings, toast, confirm, boot, refresh, caps, live } = useApp();
  const [tab, setTab] = useLocal("peersive-settings-tab", "general");
  const setDay = (a, b) => (b - a < 4 ? toast({ tone: "warn", title: "Your day needs to be at least four hours long" }) : save({ day_start_hour: a, day_end_hour: b, hydration_start_hour: a, hydration_end_hour: b }));
  const save = async (patch, msg = "Saved") => { try { await saveSettings(patch); toast({ tone: "good", title: msg, ms: 1400 }); } catch {  } };
  const s = settings;
  const mlOn = s.ml_enabled !== false;
  const copy = async () => { try { await navigator.clipboard.writeText(s.bridge_token || ""); toast({ tone: "good", title: "Token copied", ms: 1600 }); } catch { toast({ title: "Select the token and press Ctrl+C", ms: 2600 }); } };
  const restore = async (e) => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    let data; try { data = JSON.parse(await f.text()); } catch { return toast({ tone: "bad", title: "That isn't a valid backup file." }); }
    if (!(await confirm({ title: "Restore this backup?", body: "It replaces your current history, blocklist, limits, goals, notebook and water log.", confirm: "Restore", danger: true }))) return;
    try { await api.post("/restore", data); toast({ tone: "good", title: "Backup restored" }); await refresh(); setTimeout(() => location.reload(), 400); } catch {  }
  };
  const reset = (scope, title, body) => async () => {
    if (!(await confirm({ title, body, confirm: "Delete", danger: true }))) return;
    try { await api.post("/reset", { confirm: true, scope }); await refresh(); toast({ tone: "good", title: "Done" }); } catch {  }
  };
  const [testing, setTesting] = useState(false), [testMsg, setTestMsg] = useState(null);
  const testNotify = async () => {
    setTesting(true); setTestMsg(null);
    try {
      const r = await api.post("/notify/test", {});
      const text = r.simulated ? "Demo mode: the popup is only logged here. On your own computer you'll see it in the corner of the screen."
        : r.shown.popup ? "Sent. Look at the bottom-right corner of your screen."
        : r.shown.system ? `On-screen popups aren't available here${r.reason ? ` (${r.reason})` : ""}, so a system notification was sent instead.`
        : "Nothing could be shown. Check your system's notification settings.";
      setTestMsg({ text, bad: !r.simulated && !r.shown.popup && !r.shown.system });
    } catch { setTestMsg({ text: "Couldn't reach Peersive.", bad: true }); }
    setTesting(false);
  };
  const demo = async () => { const had = boot.has_demo; try { await api.post("/demo", { action: had ? "clear" : "load" }); await refresh(); toast({ tone: "good", title: had ? "Sample data removed" : "Sample data loaded" }); } catch {  } };

  const body = {
    general: (<><Card><CardHead title="You and your day" sub="Greetings and quiet hours." />
      <Option title="Your name" hint="What Peersive calls you. Stays on this computer."><NameField value={s.display_name || ""} onSave={(v) => save({ display_name: v })} /></Option>
      <Option title="Your day" hint="Break and water nudges only happen between these hours.">
        <span className="row" style={{ gap: 8 }}>
          <Dropdown id="day-start" label="Day starts" style={{ width: 130 }} value={s.day_start_hour ?? 6} options={HOURS.slice(0, 24)} onChange={(v) => setDay(v, s.day_end_hour ?? 23)} />
          <span className="muted">to</span>
          <Dropdown id="day-end" label="Day ends" style={{ width: 130 }} value={s.day_end_hour ?? 23} options={HOURS.slice(1)} onChange={(v) => setDay(s.day_start_hour ?? 6, v)} />
        </span>
      </Option>
      <Option title="Set-up questions" hint="Go through the first-run questions again. Your current answers are filled in."><Btn onClick={() => save({ onboarded: false })}>Run set-up again</Btn></Option></Card>
      <Card style={{ marginTop: 18 }}><CardHead title="Appearance" />
      <Field label="Theme"><Seg value={s.theme} label="Theme" options={[["auto", "System"], ["light", "Light"], ["dark", "Dark"]]} onChange={(k) => save({ theme: k })} /></Field>
      <Field label="Accent colour" style={{ marginTop: 18 }}><div className="row wrap" role="group" aria-label="Accent colour">
        {Object.entries(ACCENTS).map(([k, c]) => <button key={k} className="chip chip-btn" aria-pressed={s.accent === k} onClick={() => save({ accent: k })}><i style={{ width: 10, height: 10, borderRadius: "50%", background: c, display: "inline-block" }} />{k[0].toUpperCase() + k.slice(1)}</button>)}</div></Field>
      <div className="hint" style={{ marginTop: 18 }}>Shortcut: <span className="kbd">Ctrl</span> + <span className="kbd">K</span> opens the command palette from anywhere.</div></Card></>),
    tracking: (<><Card><CardHead title="Tracking" />
      <Option title="Track my activity" hint="Turn off to stop recording. Blocking keeps working."><Switch checked={s.tracking_enabled} label="Track my activity" onChange={(v) => save({ tracking_enabled: v })} /></Option>
      <Option title="Remind me to take a break" hint="A gentle nudge after this long without a break. 0 turns it off."><Num value={s.break_interval_minutes} min={0} max={480} unit="min" onSave={(v) => save({ break_interval_minutes: v })} /></Option>
      <Option title="Start Peersive when I sign in" hint="Starts quietly in the tray (or menu bar) so tracking and blocking are on from the moment you log in."><Autostart /></Option>
      <Option title="Remember window titles" hint="Needed for activity details and keyword blocking. Turn off to store only app and site names."><Switch checked={s.store_titles} label="Remember window titles" onChange={(v) => save({ store_titles: v })} /></Option>
      <Option title="Daily screen-time goal" hint="Used for streaks and the daily ring."><Num value={+(s.daily_goal_minutes / 60).toFixed(1)} min={0.5} max={24} step={0.5} float unit="hours" onSave={(v) => save({ daily_goal_minutes: Math.round(v * 60) })} /></Option></Card>
      <Card style={{ marginTop: 18 }}><CardHead title="Predictions"><Chip tone={mlOn ? "good" : ""}>{mlOn ? "On" : "Off"}</Chip></CardHead>
        <Option title="Learn from my history" hint="Each tab gets its own on-device model: forecasts, unusual days, best focus times and more. Everything is trained and kept on this computer. See how each one is doing in the Model Lab."><Switch checked={mlOn} label="Learn from my history" onChange={(v) => save({ ml_enabled: v })} /></Option>
        <div style={{ marginTop: 10 }}><Link className="btn sm" to="/lab"><BrainCircuit size={14} />Open the Model Lab</Link></div></Card>
      <Card style={{ marginTop: 18 }}><CardHead title="Idle detection"><Chip tone={caps.idle ? "good" : "warn"}>{caps.idle ? "Available" : "Needs a helper"}</Chip></CardHead>
        {!caps.idle && <div className="alert warn" style={{ marginBottom: 12 }}><TriangleAlert size={16} /><div>Peersive can't read keyboard and mouse activity on this system yet. {caps.platform === "linux" ? "Install xprintidle (sudo apt install xprintidle), or use GNOME, then restart Peersive." : ""}</div></div>}
        <div className={cx("idle-live", live?.state === "idle" && "away")}><span className="il-ico"><Moon size={18} /></span>
          <div className="grow"><b>{live?.state === "idle" ? `Away for ${dur(live.idle?.away_sec || 0)}` : "You're here"}</b><small>{live?.idle?.today_count ? `${live.idle.today_count} break${live.idle.today_count === 1 ? "" : "s"} today, ${dur(live.idle.today_sec)} away in total` : "No breaks recorded today yet"}</small></div></div>
        <Option title="Detect when I'm away" hint="Stops the clock when there's no keyboard or mouse activity, and saves the gap as a break."><Switch checked={s.idle_detection !== false} label="Detect when I'm away" onChange={(v) => save({ idle_detection: v })} /></Option>
        {s.idle_detection !== false && <>
          <Option title="Count me as away after" hint="Reading or watching a video? Pick a longer time so you're not marked away.">
            <Dropdown id="idle-min" label="Away after" style={{ width: 150 }} value={s.idle_pause_minutes || 5} onChange={(v) => save({ idle_pause_minutes: +v })} options={[1, 2, 3, 5, 10, 15, 20, 30, 45, 60].map((m) => ({ value: m, label: `${m} minute${m === 1 ? "" : "s"}` }))} /></Option>
          <Option title="Tell me when I leave and when I'm back" hint="A notification when you go idle, and a welcome back with how long you were away."><Switch checked={s.idle_alerts !== false} label="Idle notifications" onChange={(v) => save({ idle_alerts: v })} /></Option>
          {s.idle_alerts !== false && <Option title="See what it looks like" hint="Shows both notifications now, using your notification style."><Btn onClick={async () => { await api.post("/idle/test", {}); toast({ tone: "good", title: "Sent two sample notifications", quiet: true }); }}><Bell size={15} />Preview</Btn></Option>}
        </>}</Card></>),
    blocking: (<Card><CardHead title="Blocking" />
      <Option title="Blocking is on" hint="The master switch for the blocklist, limits and focus sessions."><Switch checked={s.blocking_enabled} label="Blocking is on" onChange={(v) => save({ blocking_enabled: v })} /></Option>
      <Option title="Desktop notifications" hint="Shown the moment something is blocked, a limit is close, or an animal arrives."><Switch checked={s.desktop_notifications} label="Desktop notifications" onChange={(v) => save({ desktop_notifications: v })} /></Option>
      {s.desktop_notifications && <Option title="Notification style" hint="The popup is a small always-on-top card in the corner of your screen with your block message, picture and a countdown. System uses your computer's own notification centre.">
        <div className="stack" style={{ alignItems: "flex-end", gap: 10 }}>
          <Seg value={s.notify_style || "popup"} label="Notification style" options={[["popup", "On-screen popup"], ["system", "System"], ["both", "Both"]]} onChange={(k) => save({ notify_style: k })} />
          <Btn onClick={testNotify} disabled={testing}><Bell size={15} />{testing ? "Sending…" : "Send a test"}</Btn>
          {testMsg && <div className={cx("hint", testMsg.bad && "bad")} style={{ maxWidth: 300, textAlign: "right" }}>{testMsg.text}</div>}
        </div></Option>}
      <Option title="Warning before closing" hint="Seconds you see the notice before a blocked tab or app is closed. 0 closes immediately."><Num value={s.block_grace_seconds} min={0} max={15} unit="sec" onSave={(v) => save({ block_grace_seconds: v })} /></Option>
      <div className="hint" style={{ paddingTop: 10 }}>Choose what happens to blocked apps and tabs, and edit the block message, on the <a href="#/blocklist">Blocklist</a> page.</div></Card>),
    wellbeing: (<Card><CardHead title="Wellbeing" />
      <Option title="Daily water goal" hint="Drives your forest's weather."><Num value={s.hydration_goal_ml} min={500} max={6000} step={100} unit="ml" onSave={(v) => save({ hydration_goal_ml: v })} /></Option>
      <Option title="Glass size"><Num value={s.hydration_glass_ml} min={50} max={1000} step={10} unit="ml" onSave={(v) => save({ hydration_glass_ml: v })} /></Option>
      <Option title="Daily quote and story" hint="Greets you with a quote and a short story the first time you open Peersive each day."><Switch checked={s.daily_popup !== false} label="Daily quote and story" onChange={(v) => save({ daily_popup: v })} /></Option>
      <Option title="Water reminders" hint="A nudge when you're behind pace."><Switch checked={s.hydration_reminders} label="Water reminders" onChange={(v) => save({ hydration_reminders: v })} /></Option>
      <Option title="Reminder spacing" hint="At least this long between reminders."><Num value={s.hydration_interval_minutes} min={15} max={240} unit="min" onSave={(v) => save({ hydration_interval_minutes: v })} /></Option></Card>),
    categories: <Categories />,
    connections: <Connections />,
    extension: (<Card><CardHead title="Browser extension"><Chip tone={live?.bridge ? "good" : ""}>{live?.bridge ? "Connected" : "Not connected"}</Chip></CardHead>
      <p className="ink2">Without it, Peersive guesses the website from the window title. With it you get exact sites, and a warning that appears <b>on the blocked page itself</b> before the tab moves to the block screen.</p>
      <ol className="ink2 steps"><li>Open <span className="kbd">chrome://extensions</span> (or <span className="kbd">edge://extensions</span>) and turn on Developer mode.</li><li>Choose <b>Load unpacked</b> and pick the <span className="kbd">browser-bridge</span> folder{s.extension_dir ? <>: <span className="kbd" style={{ wordBreak: "break-all" }}>{s.extension_dir}</span></> : null}.</li><li>Open the extension's options, set the address to where Peersive is running, and paste this token.</li></ol>
      <div className="row" style={{ marginTop: 14 }}><input className="input grow mono" readOnly value={s.bridge_token || ""} aria-label="Bridge token" onFocus={(e) => e.target.select()} /><Btn onClick={copy}><Copy size={15} />Copy</Btn></div></Card>),
    security: <SecurityTab />,
    data: (<><Card><CardHead title="Where your files are" sub="Everything Peersive stores stays in these folders." />
      <Where />
      <div className="hint" style={{ paddingTop: 10 }}>To remove all of it, quit Peersive from the tray icon and delete the data folder. Uninstalling Peersive asks whether to delete it too.</div></Card>
      <Card style={{ marginTop: 18 }}><CardHead title="Your data" />
      <p className="ink2">Everything lives in one encrypted file on this computer. Nothing is uploaded. Exports and backups you download are <b>not</b> encrypted, so keep them somewhere safe.</p>
      <div className="row wrap" style={{ margin: "14px 0" }}><Btn onClick={() => download("/api/export.csv")}><Download size={15} />Export usage (CSV)</Btn><Btn onClick={() => download("/api/backup")}><Download size={15} />Back up everything</Btn>
        <label className="btn"><Upload size={15} />Restore backup<input type="file" accept="application/json,.json" className="sr" onChange={restore} /></label></div>
      <div className="divider" />
      <Option title="Sample data" hint="45 days of example activity, a sample notebook and water log, for trying things out."><Btn onClick={demo}>{boot.has_demo ? "Remove sample data" : "Load sample data"}</Btn></Option>
      <Option title="Delete tracked history" hint="Removes usage, events and focus sessions. Keeps your blocklist, limits, goals, notebook and forest."><Btn variant="danger" onClick={reset("usage", "Delete all tracked history?", "This can't be undone. Back up first if you might want it.")}>Delete history</Btn></Option>
      <Option title="Reset everything" hint="Also removes your blocklist, limits, goals, notebook, water log and forest."><Btn variant="danger" onClick={reset("all", "Reset everything?", "History, blocklist, limits, goals, notebook, water log and forest will be deleted. This can't be undone.")}>Reset all</Btn></Option></Card></>),
    about: (<Card><CardHead title="About Peersive" />
      <div className="live-kv"><div><div className="l">Version</div><div className="v" style={{ fontSize: 16 }}>{boot.version}</div></div><div><div className="l">Platform</div><div className="v" style={{ fontSize: 16, textTransform: "capitalize" }}>{caps.platform || "unknown"}{caps.simulated ? " (demo feed)" : ""}</div></div></div>
      <div className="row wrap" style={{ marginTop: 14 }}>{[["tracking", "Window tracking"], ["idle", "Idle detection"], ["close_tab", "Close tabs"], ["terminate", "End apps"]].map(([k, l]) => <Chip key={k} tone={caps[k] ? "good" : "warn"}>{caps[k] ? <Check size={12} /> : <TriangleAlert size={12} />}{l}</Chip>)}</div>
      {caps.notes && <div className="hint" style={{ marginTop: 12 }}>{caps.notes}</div>}</Card>),
  };

  return (
    <div className="page">
      <PageHead title="Settings" sub="Appearance, tracking, blocking and your data." />
      <div className="set-layout">
        <nav className="set-nav" aria-label="Settings sections">{TABS.map(([k, l, I]) => <button key={k} aria-current={tab === k ? "page" : undefined} className={cx(tab === k && "on")} onClick={() => setTab(k)}><I size={16} />{l}</button>)}</nav>
        <div className="set-body">{body[tab] || body.general}</div>
      </div>
    </div>
  );
}
