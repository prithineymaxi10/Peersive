import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, Bell, Check, Droplets, Eye, Gauge, Heart, Lightbulb, Lock, Monitor, Moon, NotebookPen, Plus, ShieldBan, Sparkles, Sun, SunMoon, Timer, UserRound, X } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useAuth } from "../auth/Auth.jsx";
import { Btn, Field, Modal, Seg, Switch } from "./ui.jsx";
import { Dropdown } from "./Combo.jsx";
import { Mark } from "./Shell.jsx";
import { cx, greeting } from "../util.js";

const AREAS = [
  { id: "less_screen", icon: Monitor, title: "Spend less time on screens", hint: "See where the day goes and keep to a daily goal", next: ["/limits", "Set a daily limit"] },
  { id: "focus", icon: Timer, title: "Focus deeper", hint: "Deep-work sessions with distractions blocked", next: ["/focus", "Start a focus session"] },
  { id: "block", icon: ShieldBan, title: "Block distractions", hint: "Sites and apps that pull me away", next: ["/blocklist", "Review your blocklist"] },
  { id: "health", icon: Heart, title: "Look after my health", hint: "Breaks, water, eye rests and breathing", next: ["/wellbeing", "Open Wellbeing"] },
  { id: "journal", icon: NotebookPen, title: "Keep a journal", hint: "Write a little every day", next: ["/notebook", "Write your first page"] },
  { id: "insights", icon: Lightbulb, title: "Understand my habits", hint: "Patterns, trends and comparisons", next: ["/insights", "See your insights"] },
];
const SITES = ["youtube.com", "instagram.com", "facebook.com", "x.com", "reddit.com", "tiktok.com", "netflix.com", "twitch.tv", "snapchat.com", "pinterest.com", "9gag.com", "primevideo.com"];
const ACCENTS = ["ultramarine", "teal", "violet", "rose", "graphite"];
const hourLabel = (h) => (h === 0 || h === 24 ? "12:00 AM" : h === 12 ? "12:00 PM" : h < 12 ? `${h}:00 AM` : `${h - 12}:00 PM`);
const START_OPTS = Array.from({ length: 24 }, (_, h) => ({ value: h, label: hourLabel(h) }));
const END_OPTS = Array.from({ length: 24 }, (_, i) => ({ value: i + 1, label: hourLabel(i + 1) }));

const Choice = ({ on, onClick, icon: I, title, hint }) => (
  <button type="button" className={cx("ob-choice", on && "on")} aria-pressed={on} onClick={onClick}>
    <span className="ob-choice-ico"><I size={19} /></span>
    <span className="ob-choice-tx"><b>{title}</b>{hint && <small>{hint}</small>}</span>
    <span className="ob-tick" aria-hidden="true">{on && <Check size={14} strokeWidth={3} />}</span>
  </button>
);
const Q = ({ title, hint, children }) => <div className="ob-q"><div className="ob-q-h"><b>{title}</b>{hint && <small>{hint}</small>}</div><div className="ob-q-b">{children}</div></div>;
const Toggle = ({ title, hint, checked, onChange }) => <div className="ob-sw"><div className="grow"><b>{title}</b>{hint && <small>{hint}</small>}</div><Switch checked={checked} onChange={onChange} label={title} /></div>;

export function Onboarding() {
  const { settings, saveSettings, toast, refresh } = useApp();
  const { user } = useAuth();
  const nav = useNavigate();
  const [step, setStep] = useState(0), [busy, setBusy] = useState(false), [custom, setCustom] = useState(""), [customErr, setCustomErr] = useState("");
  const [added, setAdded] = useState([]);
  const [a, setA] = useState(() => ({
    name: settings.display_name || (user ? user[0].toUpperCase() + user.slice(1) : ""), areas: settings.focus_areas || [],
    goal: (settings.daily_goal_minutes || 480) / 60, start: settings.day_start_hour ?? 6, end: settings.day_end_hour ?? 23,
    sites: [], enforcement: settings.enforcement === "notify" ? "notify" : "close", grace: settings.block_grace_seconds ?? 5,
    smart: settings.smart_breaks !== false, eyes: settings.eye_reminders !== false, water: settings.hydration_goal_ml || 2500, waterRem: settings.hydration_reminders !== false,
    notify: settings.notify_style || "popup", idle: settings.idle_detection === false ? 0 : settings.idle_pause_minutes || 5, quote: settings.daily_popup !== false,
    titles: settings.store_titles !== false, ml: settings.ml_enabled !== false, lock: settings.auto_lock_minutes ?? 60,
    theme: settings.theme || "auto", accent: settings.accent || "ultramarine",
  }));
  const set = (k, v) => setA((x) => ({ ...x, [k]: v }));
  const has = (id) => a.areas.includes(id);
  const toggleArea = (id) => set("areas", has(id) ? a.areas.filter((x) => x !== id) : [...a.areas, id]);
  const toggleSite = (s) => set("sites", a.sites.includes(s) ? a.sites.filter((x) => x !== s) : [...a.sites, s]);
  const dayLen = a.end - a.start;

  const addCustom = async () => {
    const v = custom.trim();
    if (!v) return;
    try {
      const r = await api.post("/validate-block", { kind: "website", value: v }, { silent: true });
      if (!r.ok) { setCustomErr(r.error || "That doesn't look like a website."); return; }
      if (!a.sites.includes(r.value)) set("sites", [...a.sites, r.value]);
      setCustom(""); setCustomErr("");
    } catch (e) { setCustomErr(e.message || "Could not check that website."); }
  };

  const steps = useMemo(() => [
    { key: "you", icon: UserRound, title: "Let's get to know you", lead: "A few questions so Peersive fits your day from the start. You can change every answer later in Settings." },
    { key: "day", icon: Gauge, title: "Your day", lead: "Peersive keeps quiet outside your waking hours and spreads your water goal across them." },
    { key: "block", icon: ShieldBan, title: "What pulls you away?", lead: "Pick the sites that cost you time. They go on your blocklist now; you can edit or pause it any time." },
    { key: "well", icon: Heart, title: "Breaks and water", lead: "Peersive learns when your focus tends to slip and suggests the right kind of break." },
    { key: "alerts", icon: Bell, title: "How should Peersive reach you?", lead: "" },
    { key: "privacy", icon: Lock, title: "Privacy, in plain words", lead: "Before anything is recorded, here is exactly what happens to your data." },
    { key: "look", icon: Sparkles, title: "Make it yours", lead: "Pick a look. It changes right away." },
  ], []);
  const last = steps.length - 1;
  const cur = steps[step];

  const apply = async () => {
    setBusy(true);
    try {
      await saveSettings({
        display_name: a.name.trim(), focus_areas: a.areas, daily_goal_minutes: Math.round(a.goal * 60),
        day_start_hour: a.start, day_end_hour: a.end, hydration_start_hour: a.start, hydration_end_hour: Math.min(24, a.end),
        enforcement: a.enforcement, block_grace_seconds: a.grace, smart_breaks: a.smart, eye_reminders: a.eyes,
        hydration_goal_ml: Number(a.water), hydration_reminders: a.waterRem, notify_style: a.notify,
        idle_detection: a.idle > 0, ...(a.idle > 0 ? { idle_pause_minutes: a.idle } : {}), daily_popup: a.quote,
        store_titles: a.titles, ml_enabled: a.ml, auto_lock_minutes: a.lock, theme: a.theme, accent: a.accent,
      });
      const ok = [];
      for (const s of a.sites) { try { await api.post("/blocklist", { kind: "website", value: s }, { silent: true }); ok.push(s); } catch {  } }
      setAdded(ok);
      setStep(steps.length);
    } catch {  } finally { setBusy(false); }
  };
  const finish = async (to) => {
    try { await saveSettings({ onboarded: true }); await refresh(); if (to) nav(to); }
    catch {  }
  };
  const next = () => (step === last ? apply() : setStep(step + 1));
  const blocked = step === 1 && dayLen < 4;

  if (step === steps.length) {
    const hello = a.name.trim() ? `, ${a.name.trim()}` : "";
    const tips = [...AREAS.filter((x) => has(x.id)).map((x) => x.next), ["/settings", "Connect the browser extension"]].slice(0, 4);
    return (
      <Modal wide label="You're all set">
        <div className="ob ob-done">
          <div className="ob-burst"><span className="brand-mark"><Mark size={44} /></span></div>
          <h2>You're all set{hello}</h2>
          <p className="ink2">{greeting()}. Peersive is tracking now. Here is what it set up for you:</p>
          <ul className="ob-sum">
            <li><Check size={15} /><span>Daily screen-time goal of <b>{+a.goal.toFixed(1)} h</b>, waking day <b>{hourLabel(a.start)} to {hourLabel(a.end)}</b></span></li>
            <li><Check size={15} /><span>{added.length ? <><b>{added.length}</b> site{added.length === 1 ? "" : "s"} on your blocklist ({a.enforcement === "close" ? `closed after ${a.grace}s` : "warning only"})</> : "Blocklist is empty. Add sites any time"}</span></li>
            <li><Check size={15} /><span>{a.smart ? "Smart breaks on" : "Smart breaks off"}{a.eyes ? ", eye rests on" : ""}, water goal <b>{a.water} ml</b></span></li>
            <li><Check size={15} /><span>Alerts as <b>{{ popup: "on-screen popups", system: "system notifications", both: "popups and system notifications" }[a.notify]}</b>{a.idle ? `, away after ${a.idle} min` : ", away detection off"}</span></li>
            <li><Check size={15} /><span>Window titles {a.titles ? "remembered" : "not stored"}, predictions {a.ml ? "on" : "off"}</span></li>
          </ul>
          <div className="ob-next-h">Good first steps</div>
          <div className="ob-next">{tips.map(([to, label]) => <button key={to} type="button" className="ob-next-b" onClick={() => finish(to)}>{label}<ArrowRight size={15} /></button>)}</div>
          <div className="actions"><Btn variant="primary" onClick={() => finish()}>Open Peersive</Btn></div>
        </div>
      </Modal>
    );
  }

  const Icon = cur.icon;
  return (
    <Modal wide label="Set up Peersive">
      <div className="ob">
        <div className="ob-top">
          <span className="brand-mark"><Mark size={30} /></span>
          <div className="grow"><div className="ob-kicker">{step === 0 ? `${greeting()}, welcome to Peersive` : "Set up Peersive"}</div><div className="ob-count">Step {step + 1} of {steps.length}</div></div>
          <button type="button" className="ob-skip" onClick={() => finish()}>Skip set-up</button>
        </div>
        <div className="ob-bar" role="progressbar" aria-valuemin={1} aria-valuemax={steps.length} aria-valuenow={step + 1} aria-label="Set-up progress">
          {steps.map((s, i) => <i key={s.key} className={cx(i < step && "done", i === step && "now")} />)}
        </div>
        <div className="ob-head"><span className="ob-ico"><Icon size={22} /></span><div><h2>{cur.title}</h2>{cur.lead && <p className="ink2">{cur.lead}</p>}</div></div>

        <div className="ob-body" key={cur.key}>
          {cur.key === "you" && <>
            <Q title="What should Peersive call you?" hint="Used in greetings. Stays on this computer.">
              <input className="input" value={a.name} maxLength={40} onChange={(e) => set("name", e.target.value)} placeholder="Your first name" aria-label="Your name" autoFocus onKeyDown={(e) => e.key === "Enter" && next()} />
            </Q>
            <Q title="What brings you here?" hint="Pick any. It decides what Peersive suggests first.">
              <div className="ob-grid">{AREAS.map((x) => <Choice key={x.id} on={has(x.id)} onClick={() => toggleArea(x.id)} icon={x.icon} title={x.title} hint={x.hint} />)}</div>
            </Q>
          </>}

          {cur.key === "day" && <>
            <Q title="When does your day start and end?" hint="Break and water nudges stay quiet outside these hours.">
              <div className="ob-row"><Dropdown id="ob-start" label="Day starts" value={a.start} options={START_OPTS} onChange={(v) => set("start", v)} /><span className="muted">to</span><Dropdown id="ob-end" label="Day ends" value={a.end} options={END_OPTS} onChange={(v) => set("end", v)} /></div>
              {dayLen < 4 && <div className="field-err">Your day needs to be at least four hours long.</div>}
            </Q>
            <Q title="How much screen time a day feels right?" hint="Used for the daily ring and streaks. It is a goal, not a lock.">
              <div className="ob-row wrap">
                {[4, 6, 8, 10].map((h) => <button key={h} type="button" className="chip chip-btn" aria-pressed={a.goal === h} onClick={() => set("goal", h)}>{h} hours</button>)}
                <input className="input ob-num" type="number" min="0.5" max="24" step="0.5" value={a.goal} aria-label="Daily screen-time goal in hours" onChange={(e) => set("goal", Math.max(0.5, Math.min(24, Number(e.target.value) || 0.5)))} /><span className="muted">hours</span>
              </div>
            </Q>
          </>}

          {cur.key === "block" && <>
            <Q title="Sites to block" hint={a.sites.length ? `${a.sites.length} selected` : "None yet. You can skip this."}>
              <div className="ob-sites">
                {SITES.map((s) => <button key={s} type="button" className="chip chip-btn" aria-pressed={a.sites.includes(s)} onClick={() => toggleSite(s)}>{a.sites.includes(s) && <Check size={13} />}{s}</button>)}
                {a.sites.filter((s) => !SITES.includes(s)).map((s) => <button key={s} type="button" className="chip chip-btn" aria-pressed onClick={() => toggleSite(s)}><Check size={13} />{s}<X size={12} /></button>)}
              </div>
              <div className="ob-row" style={{ marginTop: 10 }}>
                <input className="input grow" value={custom} placeholder="Another website, e.g. news.ycombinator.com" aria-label="Another website to block" onChange={(e) => { setCustom(e.target.value); setCustomErr(""); }} onKeyDown={(e) => e.key === "Enter" && addCustom()} />
                <Btn onClick={addCustom} disabled={!custom.trim()}><Plus size={15} />Add</Btn>
              </div>
              {customErr && <div className="field-err">{customErr}</div>}
            </Q>
            <Q title="When a blocked site opens" hint="With the browser extension you see a countdown on the page itself.">
              <Seg label="What to do" value={a.enforcement} onChange={(v) => set("enforcement", v)} options={[["notify", "Just warn me"], ["close", "Close it after a countdown"]]} />
              {a.enforcement === "close" && <div className="ob-row" style={{ marginTop: 10 }}><span className="muted">Countdown</span><Seg label="Countdown seconds" size="sm" value={a.grace} onChange={(v) => set("grace", v)} options={[[0, "None"], [5, "5 s"], [10, "10 s"], [15, "15 s"]]} /></div>}
            </Q>
          </>}

          {cur.key === "well" && <>
            <Toggle title="Smart breaks" hint="Learns from your last four weeks when you slip, instead of ringing every 50 minutes. Until then it uses 50." checked={a.smart} onChange={(v) => set("smart", v)} />
            <Toggle title="Eye rests (20-20-20)" hint="Every 20 minutes, look 20 feet away for 20 seconds." checked={a.eyes} onChange={(v) => set("eyes", v)} />
            <Q title="Daily water goal" hint="You can log drinks from the sidebar in one tap.">
              <div className="ob-row wrap">
                {[1500, 2000, 2500, 3000].map((ml) => <button key={ml} type="button" className="chip chip-btn" aria-pressed={Number(a.water) === ml}  onClick={() => set("water", ml)}><Droplets size={13} />{ml / 1000} L</button>)}
                <input className="input ob-num" type="number" min="500" max="6000" step="250" value={a.water} aria-label="Daily water goal in millilitres" onChange={(e) => set("water", e.target.value)} /><span className="muted">ml</span>
              </div>
            </Q>
            <Toggle title="Remind me to drink" hint="Only when you are behind pace, within your waking hours." checked={a.waterRem} onChange={(v) => set("waterRem", v)} />
          </>}

          {cur.key === "alerts" && <>
            <Q title="How should alerts appear?" hint="Blocks, limits, breaks and finished focus sessions.">
              <Seg label="Alert style" value={a.notify} onChange={(v) => set("notify", v)} options={[["popup", "On-screen popup"], ["system", "System notification"], ["both", "Both"]]} />
            </Q>
            <Q title="When should I count you as away?" hint="After this long without keyboard or mouse, the clock pauses.">
              <Seg label="Away after" value={a.idle} onChange={(v) => set("idle", v)} options={[[0, "Never"], [5, "5 min"], [10, "10 min"], [15, "15 min"]]} />
            </Q>
            <Toggle title="Daily quote or story" hint="A small card the first time you open Peersive each day." checked={a.quote} onChange={(v) => set("quote", v)} />
          </>}

          {cur.key === "privacy" && <>
            <div className="ob-note">
              <div><b>What Peersive records</b><span>Which app or website is in front, for how long, and when. Plus your own entries: notes, water, mood, sleep.</span></div>
              <div><b>Where it goes</b><span>Into a database on this computer, encrypted with a key made from your password. Nothing is uploaded. There is no analytics and no cloud account.</span></div>
              <div><b>What it cannot do</b><span>Peersive cannot reset a forgotten password. Your recovery key is the only way back in.</span></div>
            </div>
            <Toggle title="Remember window titles" hint="Gives richer activity details and lets keyword blocking work. Off stores only app and site names." checked={a.titles} onChange={(v) => set("titles", v)} />
            <Toggle title="On-device predictions" hint="Small models learn from your history, here on this computer, and say honestly when they cannot beat a simple guess." checked={a.ml} onChange={(v) => set("ml", v)} />
            <Q title="Sign out the window after" hint="Tracking and blocking keep running; this only locks the screen.">
              <Seg label="Automatic sign-out" value={a.lock} onChange={(v) => set("lock", v)} options={[[15, "15 min"], [60, "1 hour"], [240, "4 hours"], [0, "Never"]]} />
            </Q>
          </>}

          {cur.key === "look" && <>
            <Q title="Theme">
              <div className="ob-themes">
                {[["auto", "Match my computer", SunMoon], ["light", "Light", Sun], ["dark", "Dark", Moon]].map(([k, l, I]) => (
                  <button key={k} type="button" className={cx("ob-theme", a.theme === k && "on")} aria-pressed={a.theme === k} onClick={() => { set("theme", k); saveSettings({ theme: k }); }}><I size={20} />{l}</button>))}
              </div>
            </Q>
            <Q title="Accent colour">
              <div className="ob-row wrap">{ACCENTS.map((c) => <button key={c} type="button" className={cx("ob-swatch", a.accent === c && "on")} data-accent={c} aria-pressed={a.accent === c} aria-label={c} title={c[0].toUpperCase() + c.slice(1)} onClick={() => { set("accent", c); saveSettings({ accent: c }); }}><i />{a.accent === c && <Check size={14} strokeWidth={3} />}</button>)}</div>
            </Q>
            <p className="hint">That's everything. Nothing is recorded until you press Finish.</p>
          </>}
        </div>

        <div className="ob-foot">
          <Btn onClick={() => setStep(step - 1)} disabled={step === 0 || busy} style={{ visibility: step === 0 ? "hidden" : "visible" }}><ArrowLeft size={16} />Back</Btn>
          <Btn variant="primary" onClick={next} disabled={busy || blocked}>{step === last ? (busy ? "Setting up…" : "Finish") : "Next"}{step !== last && <ArrowRight size={16} />}</Btn>
        </div>
      </div>
    </Modal>
  );
}
