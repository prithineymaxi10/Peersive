import { useEffect, useState } from "react";
import { FocusFitCard } from "../components/MlCards.jsx";
import { Coffee, GlassWater, Lock, PartyPopper, Play, ShieldCheck, SkipForward, Square, Timer } from "lucide-react";
import { api } from "../api.js";
import { useApp, useEvent } from "../store.jsx";
import { useFetch, useLocal } from "../hooks.js";
import { Btn, Card, CardHead, Chip, Empty, Field, PageHead, Switch } from "../components/ui.jsx";
import { Ring } from "../components/Charts.jsx";
import { clock, dur, shortDT } from "../util.js";

const SIZE = 300, STROKE = 11, R = (SIZE - STROKE) / 2, C = 2 * Math.PI * R;
function Face({ frac, big, small }) {
  return (
    <div className="timer-face">
      <svg viewBox={`0 0 ${SIZE} ${SIZE}`} aria-hidden="true"><circle cx={SIZE / 2} cy={SIZE / 2} r={R} fill="none" stroke="var(--surface-3)" strokeWidth={STROKE} />
        <circle cx={SIZE / 2} cy={SIZE / 2} r={R} fill="none" stroke="url(#fg)" strokeWidth={STROKE} strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - Math.max(0, Math.min(1, frac)))} style={{ transition: "stroke-dashoffset 1s linear" }} />
        <defs><linearGradient id="fg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="var(--accent)" /><stop offset="1" stopColor="var(--accent-2)" /></linearGradient></defs></svg>
      <div className="timer-read"><div className="big">{big}</div><div className="sm">{small}</div></div>
    </div>
  );
}
const Option = ({ title, hint, checked, onChange }) => <div className="option"><div className="grow"><b>{title}</b><div className="hint">{hint}</div></div><Switch checked={checked} onChange={onChange} label={title} /></div>;

export default function Focus() {
  const { live, toast, confirm, settings } = useApp();
  const info = useFetch("/focus");
  const [minutes, setMinutes] = useState(25);
  const [o, setO] = useState({ label: "", dist: true, list: true, quiet: false, strict: false, extra: "" });
  const f = live?.focus?.active ? live.focus : null;
  const [breakEnd, setBreakEnd] = useLocal("peersive-break-end", 0);
  const [breakLen, setBreakLen] = useLocal("peersive-break-len", 5);
  const [offer, setOffer] = useState(false);
  const [now, setNow] = useState(Date.now());
  useEffect(() => { if (breakEnd <= Date.now()) return; const t = setInterval(() => setNow(Date.now()), 500); return () => clearInterval(t); }, [breakEnd]);
  const breakLeft = Math.max(0, Math.round((breakEnd - now) / 1000));
  useEffect(() => { if (breakEnd && breakLeft === 0 && now >= breakEnd) { setBreakEnd(0); toast({ tone: "good", title: "Break over", message: "Ready for another round?" }); } }, [breakLeft, breakEnd, now]);
  const startBreak = (m) => { setBreakLen(m); setBreakEnd(Date.now() + m * 60000); setNow(Date.now()); setOffer(false); };
  const drinkGlass = async () => { const ml = settings.hydration_glass_ml || 250; await api.post("/hydration", { ml }); toast({ tone: "good", title: `+${ml} ml`, message: "Good break habit." }); };
  useEvent("focus", (d) => { if (d.finished) { info.reload(); if (d.finished.completed) { setOffer(true); toast({ tone: "good", title: "Session complete", message: `${Math.round(d.finished.minutes)} minutes of focus. Nicely done.` }); } } });
  const wasActive = useState({ v: false })[0];
  useEffect(() => { if (wasActive.v && !f) info.reload(); wasActive.v = !!f; });

  const start = async () => {
    const items = o.extra.split(",").map((s) => s.trim().toLowerCase()).filter(Boolean).map((v) => ({ kind: "keyword", value: v }));
    try {
      await api.post("/focus/start", { minutes, label: o.label, quiet: o.quiet, strict: o.strict, block_distracting: o.dist, use_blocklist: o.list, items });
      toast({ tone: "good", title: "Focus session started", message: `${minutes} minutes. You've got this.` });
    } catch {  }
  };
  const stop = async () => {
    if (!(await confirm({ title: "End this session early?", body: "It's saved to your history as incomplete.", confirm: "End session", danger: true }))) return;
    try { await api.post("/focus/stop"); info.reload(); } catch {  }
  };
  const d = info.data;
  return (
    <div className="page">
      <PageHead title="Focus" sub="Deep-work sessions that block what pulls you away." />
      <div className="grid">
        <Card className="col-7 focus-stage" aria-live="polite">
          {f ? <>
            <Face frac={f.remaining_sec / (f.planned_min * 60)} big={clock(f.remaining_sec)} small={f.label || "Stay with it"} />
            <div className="row wrap" style={{ justifyContent: "center" }}>
              <Chip tone="accent"><ShieldCheck size={14} />{f.blocks} blocked</Chip>
              {f.strict && <Chip tone="warn"><Lock size={14} />Strict</Chip>}{f.quiet && <Chip>Quiet</Chip>}
              {f.block_distracting && <Chip>Distracting categories</Chip>}{f.use_blocklist && <Chip>Blocklist</Chip>}
            </div>
            <Btn size="lg" variant={f.strict ? "" : "danger"} disabled={f.strict} onClick={stop}>{f.strict ? <Lock size={16} /> : <Square size={16} />}{f.strict ? "Locked until the timer ends" : "End session"}</Btn>
          </> : breakLeft > 0 ? <>
            <Face frac={breakLeft / (breakLen * 60)} big={clock(breakLeft)} small="Break time" />
            <div className="break-tips"><div><Coffee size={16} />Stand up and stretch your back and neck</div><div><GlassWater size={16} />Have a glass of water. The forest likes it</div><div><Timer size={16} />Look at something far away for 20 seconds</div></div>
            <div className="row wrap" style={{ justifyContent: "center" }}><Btn onClick={drinkGlass}><GlassWater size={16} />Log a glass</Btn><Btn variant="primary" onClick={() => setBreakEnd(0)}><SkipForward size={16} />End break</Btn></div>
          </> : <>
            {offer && <div className="offer" role="status"><PartyPopper size={20} /><div className="grow"><b>Session complete. Take a break?</b><div className="hint">Short breaks keep your focus sharp.</div></div>{[5, 10, 15].map((m) => <Btn key={m} size="sm" onClick={() => startBreak(m)}>{m} min</Btn>)}<Btn size="sm" variant="quiet" onClick={() => setOffer(false)}>Skip</Btn></div>}
            <Face frac={minutes / 120} big={`${minutes}:00`} small="Ready when you are" />
            <div className="row wrap" style={{ justifyContent: "center" }} role="group" aria-label="Duration">
              {[15, 25, 50, 90].map((m) => <button key={m} className="chip chip-btn" aria-pressed={m === minutes} onClick={() => setMinutes(m)}>{m} min</button>)}
              <input className="input" type="number" min="1" max="720" placeholder="Custom" style={{ width: 96, height: 30 }} aria-label="Custom minutes" onChange={(e) => e.target.value && setMinutes(Math.max(1, Math.min(720, +e.target.value)))} />
            </div>
            <div className="stack" style={{ width: "100%", maxWidth: 540 }}>
              <Field label="What are you working on?" htmlFor="fl"><input id="fl" className="input" maxLength={80} placeholder="e.g. Finish the quarterly report" value={o.label} onChange={(e) => setO({ ...o, label: e.target.value })} /></Field>
              <div>
                <Option title="Block distracting categories" hint="Social media, games, streaming and shopping, using your category settings." checked={o.dist} onChange={(v) => setO({ ...o, dist: v })} />
                <Option title="Also block my blocklist" hint="Everything on your blocklist, even outside its schedule." checked={o.list} onChange={(v) => setO({ ...o, list: v })} />
                <Option title="Quiet mode" hint="No pop-ups. Blocks are still logged and the app or tab still closes." checked={o.quiet} onChange={(v) => setO({ ...o, quiet: v })} />
                <Option title="Strict mode" hint="You can't end the session early. Use it when you don't trust yourself." checked={o.strict} onChange={(v) => setO({ ...o, strict: v })} />
              </div>
              <Field label="Block these too (optional)" hint="Separate with commas. Whole words only." htmlFor="fx"><input id="fx" className="input" placeholder="slack, standup, newsletter" value={o.extra} onChange={(e) => setO({ ...o, extra: e.target.value })} /></Field>
              <Btn size="lg" variant="primary" onClick={start}><Play size={18} />Start {minutes}-minute session</Btn>
            </div>
          </>}
        </Card>
        <div className="col-5 stack">
          <FocusFitCard />
          <Card><CardHead title="Your focus" />
            {d && <div className="live-kv"><div><span>Today</span><b>{dur(d.today.minutes * 60)}</b></div><div><span>Sessions today</span><b>{d.today.sessions}</b></div><div><span>Last 7 days</span><b>{dur(d.week.minutes * 60)}</b></div><div><span>Completed</span><b>{d.week.completed}/{d.week.sessions}</b></div></div>}</Card>
          <Card><CardHead title="History" />
            {d?.history.length ? d.history.slice(0, 10).map((s) => (
              <div className="list-row" key={s.id}><Ring value={s.completed ? 100 : Math.min(99, s.actual_sec / (s.planned_min * 60) * 100)} size={38} stroke={4.5} color={s.completed ? "var(--productive)" : "var(--neutral)"} label=" " />
                <div className="grow"><b style={{ fontWeight: 580 }}>{s.label || "Focus session"}</b><div className="hint">{shortDT(s.start_ts)} · {dur(s.actual_sec)} of {s.planned_min}m</div></div><Chip tone={s.completed ? "good" : ""}>{s.completed ? "Done" : "Ended early"}</Chip></div>
            )) : <Empty icon={Timer} title="No sessions yet" body="Start one and it shows up here." />}</Card>
        </div>
      </div>
    </div>
  );
}
