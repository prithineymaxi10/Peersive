import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Brain, Check, Droplets, Eye, Footprints, Frown, Heart, Hourglass, Laugh, Meh, PersonStanding, Smile, SmilePlus, Sparkles, Wind, BedDouble, Flame, Coffee, Trash2 } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useFetch, useLocal } from "../hooks.js";
import { Btn, Card, CardHead, Chip, Field, PageHead, Progress, Seg, Skeleton, Switch } from "../components/ui.jsx";
import { MoodLine, Ring } from "../components/Charts.jsx";
import { playWellbeing, wellbeingChanged } from "../components/Player.jsx";
import Hydration from "./Hydration.jsx";
import { cx, shortDate } from "../util.js";

const TABS = [["today", "Today", Heart], ["breaks", "Breaks", Hourglass], ["water", "Water", Droplets], ["mind", "Mood & sleep", Smile]];
const LEVEL = {
  fresh: ["good", "Fresh", "Plenty of focus left."], soon: ["info", "Break soon", "A break is coming up. Finish this thought first."], now: ["warn", "Break time", "Your focus is about to slip."],
  overdue: ["bad", "Overdue", "A long stretch. Your body will thank you for stepping away."], resting: ["good", "On a break", "Fully away from the screen is best."],
};
const MOODS = [[1, "Rough", Frown], [2, "Low", Meh], [3, "Okay", Smile], [4, "Good", SmilePlus], [5, "Great", Laugh]];
const ICON = { breathe: Wind, eyes: Eye, stretch: PersonStanding, walk: Footprints, water: Droplets, rest: Coffee };

function useWellbeing() {
  const w = useFetch("/wellbeing", { interval: 60000, silent: true });
  const b = useFetch("/breaks", { interval: 30000, silent: true });
  const reload = useCallback(() => { w.reload(); b.reload(); }, [w.reload, b.reload]);
  useEffect(() => { window.addEventListener("peersive-wellbeing", reload); return () => window.removeEventListener("peersive-wellbeing", reload); }, [reload]);
  return { w: w.data, b: b.data, reload, setW: w.setData };
}

async function logIt(body, info, toast) {
  const r = await api.post("/wellbeing/log", body);
  wellbeingChanged();
  if (info && toast) toast({ tone: "good", title: info.title, message: info.message, ms: 3000, action: { label: "Undo", onClick: async () => { await api.del(`/wellbeing/${r.id}`); wellbeingChanged(); } } });
  return r;
}

function Slip({ learned, due }) {
  const keys = Object.keys(learned.share).map(Number).filter((k) => k <= 110).sort((a, b) => a - b);
  const top = Math.max(0.25, ...keys.map((k) => learned.share[k]));
  return (
    <div className="slip" role="img" aria-label="Share of distracting time by how long you have been working without a break">
      <div className="slip-bars">
        {keys.map((k) => (
          <div key={k} className={cx("slip-col", k >= due && "past")} data-tip={`<b>${k}-${k + 10} min in</b><div>${Math.round(learned.share[k] * 100)}% distracting</div>`}>
            <i style={{ height: `${Math.max(3, (learned.share[k] / top) * 100)}%` }} />
          </div>
        ))}
        <span className="slip-base" style={{ bottom: `${(learned.base_share / top) * 100}%` }}><em>start of a stretch</em></span>
      </div>
      <div className="slip-axis">{keys.filter((_, i) => i % 2 === 0).map((k) => <span key={k}>{k}m</span>)}</div>
    </div>
  );
}

export function BreakCard({ b, onWater, compact }) {
  const { toast } = useApp();
  if (!b) return <Card className="keep"><Skeleton h={compact ? 160 : 220} /></Card>;
  const [tone, name, line] = LEVEL[b.level] || LEVEL.fresh;
  const working = b.state === "working";
  const pct = working ? Math.min(100, (b.stretch_min / b.due_min) * 100) : 0;
  const color = tone === "good" ? "var(--productive)" : tone === "info" ? "var(--accent)" : tone === "warn" ? "#e0a020" : "var(--bad)";
  const go = (s) => {
    if (s.kind === "breathe") playWellbeing({ mode: "breathe", pattern: s.pattern || "calm", minutes: s.minutes || 1, auto: true });
    else if (s.kind === "stretch") playWellbeing({ mode: "stretch", key: s.routine, auto: true });
    else if (s.kind === "eyes") playWellbeing({ mode: "eyes" });
    else if (s.kind === "walk") logIt({ kind: "walk", seconds: (s.minutes || 5) * 60 }, { title: "Walk logged", message: `${s.minutes || 5} minutes away from the screen.` }, toast);
    else if (s.kind === "water") onWater?.();
  };
  return (
    <Card className={cx("break-card keep", b.level)} data-level={b.level}>
      <CardHead title="Smart break" sub={b.learned.personal ? "Learned from your last 4 weeks" : "Learning how you work"}><Chip tone={tone}>{name}</Chip></CardHead>
      <div className="bk-main">
        <Ring value={working ? pct : 100} size={compact ? 92 : 112} stroke={9} color={color} fontSize={compact ? 19 : 23} label={working ? `${b.stretch_min}m` : "Rest"}>
          <span className="bk-in"><b>{working ? b.stretch_min : b.resting_min}</b><small>{working ? "min on screen" : "min away"}</small></span>
        </Ring>
        <div className="bk-text">
          <b>{working ? `${b.stretch_min} of about ${b.due_min} minutes` : "You are away from the screen"}</b>
          <p>{line}</p>
          {working && b.learned.slip_min && <small className="muted">Your focus usually slips after {b.learned.slip_min} minutes.</small>}
        </div>
      </div>
      <div className="bk-sug">
        {b.suggestions.filter((s) => s.kind !== "rest").map((s) => {
          const I = ICON[s.kind] || Sparkles;
          return (
            <div className="bk-item" key={s.kind}>
              <span className="bk-ico"><I size={17} /></span>
              <div className="grow"><b>{s.title}</b><small>{s.why}</small></div>
              <Btn size="sm" variant={s.priority <= 2 ? "primary" : undefined} onClick={() => go(s)}>{s.kind === "water" ? "Open water" : s.kind === "walk" ? "I walked" : "Start"}</Btn>
            </div>
          );
        })}
        {!b.suggestions.filter((s) => s.kind !== "rest").length && <div className="hint">{working ? "Nothing needed right now. Keep going; the next suggestion shows up on its own." : "Enjoy the break."}</div>}
      </div>
      <div className="bk-quick">
        <Btn size="sm" onClick={() => playWellbeing({ mode: "breathe", minutes: 1 })}><Wind size={14} />Breathe 1 min</Btn>
        <Btn size="sm" onClick={() => playWellbeing({ mode: "eyes" })}><Eye size={14} />Rest eyes</Btn>
        <Btn size="sm" onClick={() => playWellbeing({ mode: "stretch" })}><PersonStanding size={14} />Stretch</Btn>
      </div>
    </Card>
  );
}

function BreaksTab({ b, w, onWater }) {
  const { settings, saveSettings, toast } = useApp();
  const [mins, setMins] = useState("10");
  if (!b || !w) return <Skeleton h={300} />;
  const L = b.learned, T = b.today;
  const weekTop = Math.max(b.due_min * 1.2, ...b.week.map((d) => d.longest), 1);
  return (
    <div className="grid">
      <div className="col-5 keep stack"><BreakCard b={b} onWater={onWater} /></div>
      <div className="col-7 keep stack">
        <Card>
          <CardHead title="When does your focus slip?" sub={L.personal ? `${L.long_stretches} long stretches, ${L.days} days` : "Needs about a week of use"} />
          {L.personal && Object.keys(L.share).length ? (
            <>
              <Slip learned={L} due={b.due_min} />
              <p className="hint" style={{ marginTop: 6 }}>{L.slip_min ? <>Bars show how much of your time goes to distracting things the longer you work without a break. From about <b>{L.slip_min} minutes</b> in it rises above where you start, so your break point is <b>{b.due_min} minutes</b>.</> : <>Your focus stays steady through long stretches, so Peersive uses the standard <b>{b.due_min} minutes</b> and checks again as you work.</>}</p>
            </>
          ) : <p className="muted">Peersive needs at least 5 long stretches (30+ minutes) over 5 days to learn your pattern. Until then it uses a break every {b.due_min} minutes and the 20-20-20 eye rule. {L.long_stretches} so far.</p>}
        </Card>
        <Card>
          <CardHead title="Today's stretches" />
          <div className="bk-stats">
            <div><small>Longest without a break</small><b>{T.longest_min} min</b></div>
            <div><small>Breaks taken</small><b>{T.natural_breaks + T.logged_breaks}</b></div>
            <div><small>Beyond your break point</small><b>{T.over_min} min</b></div>
            <div><small>Break quality</small><b>{T.quality == null ? "–" : `${T.quality}%`}</b></div>
          </div>
          <div className="bk-week" role="img" aria-label="Longest stretch without a break, last 7 days">
            <span className="bk-line" style={{ bottom: `${(b.due_min / weekTop) * 100}%` }}><em>your break point</em></span>
            {b.week.map((d) => (
              <div key={d.date} className="bk-day" data-tip={`<b>${shortDate(d.date)}</b><div>Longest: ${d.longest} min</div><div>Beyond break point: ${d.over} min</div>`}>
                <i className={d.longest > b.due_min ? "over" : ""} style={{ height: `${Math.max(2, (d.longest / weekTop) * 100)}%` }} /><small>{new Date(d.date + "T12:00").toLocaleDateString(undefined, { weekday: "narrow" })}</small>
              </div>
            ))}
          </div>
        </Card>
      </div>
      <Card className="col-6 keep">
        <CardHead title="Log something you did" sub="It counts as a break and starts the timer again" />
        <div className="wb-actions">
          <Btn onClick={() => playWellbeing({ mode: "breathe", minutes: 1 })}><Wind size={16} />Breathe</Btn>
          <Btn onClick={() => playWellbeing({ mode: "eyes" })}><Eye size={16} />Eyes 20-20-20</Btn>
          <Btn onClick={() => playWellbeing({ mode: "stretch" })}><PersonStanding size={16} />Stretch</Btn>
        </div>
        <div className="row wrap" style={{ gap: 10, marginTop: 14 }}>
          <span className="row" style={{ gap: 8 }}><Footprints size={16} className="muted" /><b style={{ fontWeight: 600 }}>I took a walk</b></span>
          <Seg size="sm" label="Walk length" value={mins} onChange={setMins} options={[["5", "5 min"], ["10", "10 min"], ["20", "20 min"], ["30", "30 min"]]} />
          <Btn size="sm" variant="primary" onClick={() => logIt({ kind: "walk", seconds: +mins * 60 }, { title: "Walk logged", message: `${mins} minutes away from the screen.` }, toast)}><Check size={14} />Log</Btn>
        </div>
        <div className="divider" />
        <div className="stack" style={{ gap: 12 }}>
          <label className="row" style={{ justifyContent: "space-between" }}><span><b style={{ fontWeight: 600 }}>Smart breaks</b><div className="hint">Suggest a break when your own pattern says it is time</div></span><Switch checked={settings.smart_breaks !== false} onChange={(v) => saveSettings({ smart_breaks: v })} label="Smart breaks" /></label>
          <label className="row" style={{ justifyContent: "space-between" }}><span><b style={{ fontWeight: 600 }}>Eye rest reminders</b><div className="hint">Every 20 minutes of screen time, look far away for 20 seconds</div></span><Switch checked={settings.eye_reminders !== false} onChange={(v) => saveSettings({ eye_reminders: v })} label="Eye rest reminders" /></label>
        </div>
      </Card>
      <Card className="col-6 keep">
        <CardHead title="Today's rest log" sub={`${w.log.length} entr${w.log.length === 1 ? "y" : "ies"}`} />
        {w.log.length ? w.log.map((e) => {
          const I = ICON[e.kind] || Coffee;
          return (
            <div className="list-row" key={e.id}><span className="avatar neutral" style={{ color: "var(--accent)" }}><I size={15} /></span>
              <div className="grow"><b style={{ fontWeight: 580 }}>{{ breathe: "Breathing", eyes: "Eye rest", stretch: "Stretch", walk: "Walk", break: "Break" }[e.kind]}{e.seconds ? ` · ${e.seconds >= 60 ? `${Math.round(e.seconds / 60)} min` : `${e.seconds} s`}` : ""}</b><div className="hint">{new Date(e.ts).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}</div></div>
              <Btn variant="quiet" icon size="sm" aria-label="Remove this entry" onClick={async () => { await api.del(`/wellbeing/${e.id}`); wellbeingChanged(); }}><Trash2 size={16} /></Btn></div>
          );
        }) : <div className="hint">Nothing yet today. Try one minute of breathing.</div>}
      </Card>
    </div>
  );
}

function Check_({ icon: I, label, now, target, unit, action, tone }) {
  const done = now >= target;
  return (
    <div className={cx("wb-check", done && "done")} style={{ "--tone": tone }}>
      <span className="wb-ico">{done ? <Check size={16} strokeWidth={3} /> : <I size={16} />}</span>
      <div className="grow"><b>{label}</b><small>{unit ? `${now} of ${target} ${unit}` : done ? "Done today" : "Not yet"}</small><Progress value={Math.min(100, (now / target) * 100)} /></div>
      {action}
    </div>
  );
}

function TodayTab({ w, b, goWater }) {
  const { toast } = useApp();
  const { data: h } = useFetch("/hydration", { interval: 60000, silent: true });
  if (!w) return <Skeleton h={300} />;
  const t = w.today, sc = w.score, tg = w.targets;
  const days = w.week;
  const top = Math.max(4, ...days.map((d) => d.eyes + d.stretch + d.breathe + d.walk));
  return (
    <div className="grid">
      <Card className="col-7 keep">
        <CardHead title="How you looked after yourself today" sub="Water, breaks, breathing, movement and a mood check-in"><Chip tone="warn"><Flame size={12} />{w.streak} day streak</Chip></CardHead>
        <div className="wb-score">
          <Ring value={sc.value} size={120} stroke={10} color="var(--accent-2)" fontSize={30} label={sc.value} />
          <div className="grow">
            <b style={{ fontSize: 15 }}>{sc.value >= 85 ? "A day well looked after" : sc.value >= 55 ? "A good start" : sc.value >= 25 ? "Room for a few small things" : "Today is open"}</b>
            <p className="muted" style={{ margin: "4px 0 0" }}>Each part counts up to its goal, so a little of everything beats a lot of one thing.</p>
          </div>
        </div>
        <div className="wb-checks">
          <Check_ icon={Droplets} label="Water" now={h ? Math.round(h.today.ml / 100) / 10 : 0} target={h ? Math.round(h.goal_ml / 100) / 10 : 2.5} unit="L" tone="var(--water)" action={<Btn size="sm" onClick={goWater}>Add</Btn>} />
          <Check_ icon={Eye} label="Eye rests" now={t.eyes.n} target={tg.eyes} unit="times" tone="#06b6d4" action={<Btn size="sm" onClick={() => playWellbeing({ mode: "eyes" })}>20 s</Btn>} />
          <Check_ icon={PersonStanding} label="Stretches" now={t.stretch.n} target={tg.stretch} unit="times" tone="#8b5cf6" action={<Btn size="sm" onClick={() => playWellbeing({ mode: "stretch" })}>Start</Btn>} />
          <Check_ icon={Wind} label="Breathing" now={t.breathe.n} target={tg.breathe} unit="times" tone="#10b981" action={<Btn size="sm" onClick={() => playWellbeing({ mode: "breathe", minutes: 1 })}>1 min</Btn>} />
          <Check_ icon={Footprints} label="A walk" now={t.walk.n} target={tg.walk} unit="walk" tone="#f59e0b" action={<Btn size="sm" onClick={() => logIt({ kind: "walk", seconds: 600 }, { title: "Walk logged", message: "10 minutes away from the screen." }, toast)}>10 min</Btn>} />
          <Check_ icon={Smile} label="Mood check-in" now={w.mood_today != null ? 1 : 0} target={1} tone="#ec4899" action={w.mood_today == null ? <Btn size="sm" onClick={() => document.dispatchEvent(new CustomEvent("peersive-wb-tab", { detail: "mind" }))}>Check in</Btn> : null} />
        </div>
      </Card>
      <div className="col-5 keep stack"><BreakCard b={b} onWater={goWater} compact /></div>
      <Card className="col-12 keep">
        <CardHead title="Last 14 days" sub="Deliberate breaks per day" />
        <div className="wb-hist" role="img" aria-label="Eye rests, stretches, breathing sessions and walks per day">
          {days.map((d) => {
            const n = d.eyes + d.stretch + d.breathe + d.walk;
            return (
              <div key={d.date} className="wb-hcol" data-tip={`<b>${shortDate(d.date)}</b><div>Eye rests ${d.eyes}</div><div>Stretches ${d.stretch}</div><div>Breathing ${d.breathe}</div><div>Walks ${d.walk}</div>`}>
                <div className="wb-hbar" style={{ height: `${(n / top) * 100}%` }}>
                  {[["walk", "#f59e0b"], ["breathe", "#10b981"], ["stretch", "#8b5cf6"], ["eyes", "#06b6d4"]].map(([k, c]) => d[k] > 0 && <i key={k} style={{ flex: d[k], background: c }} />)}
                </div>
                <small>{new Date(d.date + "T12:00").toLocaleDateString(undefined, { weekday: "narrow" })}</small>
              </div>
            );
          })}
        </div>
        <div className="hc-legend"><span><i className="sw" style={{ background: "#06b6d4" }} />Eyes</span><span><i className="sw" style={{ background: "#8b5cf6" }} />Stretch</span><span><i className="sw" style={{ background: "#10b981" }} />Breathe</span><span><i className="sw" style={{ background: "#f59e0b" }} />Walk</span></div>
      </Card>
    </div>
  );
}

function MindTab({ w }) {
  const { toast } = useApp();
  const [note, setNote] = useState(""), [sleep, setSleep] = useState("");
  if (!w) return <Skeleton h={300} />;
  const pts = w.week.filter((d) => d.mood != null).map((d) => ({ day: shortDate(d.date), mood: d.mood }));
  const sleeps = w.week.filter((d) => d.sleep != null);
  const sleepTop = Math.max(9, ...sleeps.map((d) => d.sleep));
  const setMood = async (v) => { await logIt({ kind: "mood", value: v, note }, { title: `Mood: ${MOODS[v - 1][1]}`, message: "Saved for today. Tap another to change it." }, toast); setNote(""); };
  const saveSleep = async (v) => { const n = parseFloat(v); if (!(n >= 0 && n <= 16)) return; await logIt({ kind: "sleep", value: n }, { title: `${n} hours of sleep`, message: "Saved for last night." }, toast); setSleep(""); };
  return (
    <div className="grid">
      <Card className="col-6 keep">
        <CardHead title="How are you feeling?" sub={w.mood_today != null ? `Today: ${MOODS[w.mood_today - 1][1]}` : "One tap, any time"} />
        <div className="moods" role="radiogroup" aria-label="Mood today">
          {MOODS.map(([v, name, I]) => <button key={v} role="radio" aria-checked={w.mood_today === v} className={cx("mood-btn", w.mood_today === v && "on")} onClick={() => setMood(v)}><I size={26} strokeWidth={1.7} /><span>{name}</span></button>)}
        </div>
        <Field label="A note (optional)" htmlFor="mn"><input id="mn" className="input" maxLength={160} placeholder="What is on your mind?" value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        {pts.length > 1 ? <div style={{ marginTop: 12 }}><MoodLine points={pts} /><div className="hint">Mood over the last 14 days{w.mood_avg ? `, average ${w.mood_avg} of 5` : ""}</div></div> : <div className="hint" style={{ marginTop: 10 }}>Check in on a few days and the trend appears here.</div>}
      </Card>
      <Card className="col-6 keep">
        <CardHead title="Last night's sleep" sub={w.sleep_today != null ? `Logged today: ${w.sleep_today} hours` : w.sleep_last ? `Last logged: ${w.sleep_last.hours} hours` : "Hours slept"} />
        <div className="row wrap" style={{ gap: 8 }}>
          {[5, 6, 7, 8, 9].map((n) => <Btn key={n} size="sm" variant={w.sleep_today === n ? "primary" : undefined} onClick={() => saveSleep(n)}><BedDouble size={14} />{n} h</Btn>)}
        </div>
        <form className="row" style={{ marginTop: 10, gap: 8 }} onSubmit={(e) => { e.preventDefault(); saveSleep(sleep); }}>
          <input className="input grow" type="number" min="0" max="16" step="0.25" inputMode="decimal" placeholder="Another amount, e.g. 6.5" value={sleep} onChange={(e) => setSleep(e.target.value)} aria-label="Hours slept" />
          <Btn type="submit" disabled={!sleep}>Save</Btn>
        </form>
        {sleeps.length > 0 ? (
          <div className="sleep-bars" role="img" aria-label="Hours slept, last 14 days">
            <span className="bk-line" style={{ bottom: `${(7 / sleepTop) * 100}%` }}><em>7 h</em></span>
            {w.week.map((d) => <div key={d.date} className="sleep-col" data-tip={d.sleep != null ? `<b>${shortDate(d.date)}</b><div>${d.sleep} hours</div>` : undefined}><i className={d.sleep != null && d.sleep >= 7 ? "ok" : ""} style={{ height: d.sleep != null ? `${(d.sleep / sleepTop) * 100}%` : 0 }} /></div>)}
          </div>
        ) : null}
        {w.sleep_avg != null && <div className="hint" style={{ marginTop: 6 }}>Average {w.sleep_avg} hours over the last 14 days. Most adults do best with 7 to 9.</div>}
      </Card>
    </div>
  );
}

export default function Wellbeing() {
  const [sp, setSp] = useSearchParams();
  const [saved, setSaved] = useLocal("peersive-wb-tab", "today");
  const tab = TABS.some(([k]) => k === sp.get("tab")) ? sp.get("tab") : saved;
  const { w, b } = useWellbeing();
  const set = useCallback((k) => { setSaved(k); setSp(k === "today" ? {} : { tab: k }, { replace: true }); }, [setSaved, setSp]);
  useEffect(() => { const f = (e) => set(e.detail); document.addEventListener("peersive-wb-tab", f); return () => document.removeEventListener("peersive-wb-tab", f); }, [set]);
  const goWater = () => set("water");
  const body = useMemo(() => tab === "water" ? <Hydration embedded /> : tab === "breaks" ? <BreaksTab b={b} w={w} onWater={goWater} /> : tab === "mind" ? <MindTab w={w} /> : <TodayTab w={w} b={b} goWater={goWater} />, [tab, w, b]);
  return (
    <div className="page">
      <PageHead title="Wellbeing" sub="Water, breaks, breathing, movement and how you feel. A good day is more than a good score.">
        <Btn onClick={() => playWellbeing({ mode: "breathe", minutes: 1 })}><Wind size={16} />Quick breathe</Btn>
      </PageHead>
      <div className="wb-tabs" role="tablist" aria-label="Wellbeing sections">
        {TABS.map(([k, l, I]) => <button key={k} role="tab" aria-selected={tab === k} className={cx(tab === k && "on")} onClick={() => set(k)}><I size={16} />{l}</button>)}
      </div>
      {body}
    </div>
  );
}
