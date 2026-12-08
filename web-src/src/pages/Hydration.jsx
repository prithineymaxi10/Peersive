import { useMemo, useState } from "react";
import { HydroForecastCard } from "../components/MlCards.jsx";
import { CloudDrizzle, CloudRain, CloudSun, Coffee, Citrus, CupSoda, Droplet, Droplets, Flame, GlassWater, Leaf, Milk, Plus, Sprout, Sun, Sunrise, Trash2, TrendingUp, Trophy, Blend, Clock, CalendarDays, Target, Waves, Award, Medal, Moon, Zap, Check, Clock3, Sparkles } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useFetch, useLocal } from "../hooks.js";
import { Btn, Card, CardHead, Chip, Empty, Field, PageHead, Progress, Switch } from "../components/ui.jsx";
import { GoalBars, HourChart } from "../components/Charts.jsx";
import { cx, hourLabel, liters, shortDate, timeHM } from "../util.js";
import { Dropdown } from "../components/Combo.jsx";
import { TimeField } from "../components/Pickers.jsx";

export const WEATHER_ICON = { rain: CloudRain, mist: CloudDrizzle, sun: CloudSun, dry: Sun, drought: Flame, unplanted: Sprout };
const STATE_NAME = { rain: "Rain", mist: "Drizzle", sun: "Clear skies", dry: "Dry", drought: "Drought" };
const DRINK_ICON = { water: Droplet, sparkling: Waves, tea: Leaf, milk: Milk, juice: CupSoda, smoothie: Blend, coffee: Coffee };

function Glass({ pct, pace, goal }) {
  const fill = Math.min(100, pct), p = Math.min(100, Math.round(pace * 100)), done = pct >= 100;
  const marks = []; for (let ml = 500; ml < goal; ml += 500) marks.push(ml);
  return (
    <div className={cx("glass", done && "done")} role="img" aria-label={`${Math.round(pct)} percent of today's water goal`}>
      <div className="glass-body">
        <div className="glass-water" style={{ height: `${fill}%` }}><i className="wave w1" /><i className="wave w2" />
          {fill > 6 && [0, 1, 2, 3, 4, 5].map((i) => <b key={i} className="bub" style={{ left: `${12 + i * 14}%`, animationDelay: `${i * 0.9}s`, width: 5 + (i % 3) * 3, height: 5 + (i % 3) * 3 }} />)}
        </div>
        {marks.map((ml) => <div className="glass-tick" key={ml} style={{ bottom: `${(ml / goal) * 100}%` }}><span>{ml >= 1000 ? `${ml / 1000}L` : `${ml}`}</span></div>)}
        {p > 0 && p < 100 && <div className="glass-pace" style={{ bottom: `${p}%` }}><span>on pace</span></div>}
        <div className="glass-shine" aria-hidden="true" />
      </div>
      <div className="glass-pct">{done ? <><Sparkles size={14} /> Goal reached</> : `${Math.round(pct)}% of goal`}</div>
    </div>
  );
}

function GlassRow({ goal, glass, ml, onAdd }) {
  const n = Math.min(16, Math.max(1, Math.ceil(goal / glass))), filled = ml / glass;
  return (
    <div className="glass-row" role="group" aria-label={`${Math.min(n, Math.floor(filled))} of ${n} glasses today`}>
      {Array.from({ length: n }, (_, i) => {
        const f = Math.max(0, Math.min(1, filled - i)), next = i === Math.floor(filled);
        return (
          <button key={i} type="button" className={cx("gl", f >= 1 && "full", next && f < 1 && "next")} disabled={f >= 1} onClick={() => onAdd()} aria-label={f >= 1 ? `Glass ${i + 1} done` : next ? `Log glass ${i + 1}` : `Glass ${i + 1}`} data-tip={next ? "Tap to log this glass" : undefined}>
            <span className="gl-in" style={{ height: `${f * 100}%` }} /><span className="gl-n">{f >= 1 ? <Check size={12} strokeWidth={3} /> : i + 1}</span>
          </button>
        );
      })}
    </div>
  );
}

function Rhythm({ goal, glass, ml, win, nowHour }) {
  const n = Math.min(14, Math.max(2, Math.ceil(goal / glass))), span = win.end - win.start;
  const steps = Array.from({ length: n }, (_, i) => { const hr = win.start + (span * (i + 1)) / n; return { i, hr, done: ml >= (i + 1) * glass * 0.98 }; });
  const next = steps.find((x) => !x.done), now = nowHour + new Date().getMinutes() / 60;
  const fmt = (hr) => { const h = Math.floor(hr), m = Math.round((hr - h) * 60); return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; };
  return (
    <div className="rhythm" role="list" aria-label="Suggested drinking times">
      {steps.map((x) => {
        const late = !x.done && now > x.hr + 0.25, isNext = next && next.i === x.i;
        return (
          <div role="listitem" key={x.i} className={cx("rh", x.done && "done", late && "late", isNext && "next")}>
            <span className="rh-dot">{x.done ? <Check size={13} strokeWidth={3} /> : isNext ? <Droplet size={13} /> : x.i + 1}</span>
            <b>{fmt(x.hr)}</b><small>{x.done ? "Done" : isNext ? (late ? "Due now" : "Next up") : late ? "Overdue" : "Later"}</small>
          </div>
        );
      })}
    </div>
  );
}

function Badge({ icon: I, name, desc, have, now, target, tone }) {
  const pct = Math.min(100, Math.round((100 * now) / target));
  return (
    <div className={cx("badge", have && "have")} style={{ "--bc": tone }}>
      <span className="badge-ico"><I size={20} /></span>
      <b>{name}</b><small>{desc}</small>
      {!have && <span className="badge-bar" aria-label={`${pct} percent`}><i style={{ width: `${pct}%` }} /></span>}
      {have && <em><Check size={12} strokeWidth={3} /> Earned</em>}
    </div>
  );
}

const Stat = ({ icon: I, label, value, sub }) => (
  <div className="hstat"><span className="hstat-ico"><I size={16} /></span><div><small>{label}</small><b>{value}</b>{sub && <em>{sub}</em>}</div></div>
);

export default function Hydration({ embedded = false }) {
  const { settings, saveSettings, toast, refresh } = useApp();
  const { data: h, setData, reload } = useFetch("/hydration", { interval: 30000, silent: true });
  const [custom, setCustom] = useState("");
  const [drink, setDrink] = useLocal("peersive-drink", "water");
  const [earlier, setEarlier] = useState(false), [when, setWhen] = useState("");
  const glass = h?.glass_ml || 250;

  const del = async (id, quiet) => { const r = await api.del(`/hydration/${id}`); setData(r.summary); if (!quiet) toast({ tone: "info", title: "Entry removed", ms: 1600 }); };
  const add = async (ml, kind = drink) => {
    try {
      const r = await api.post("/hydration", { ml, drink: kind, ...(earlier && when ? { time: when } : {}) });
      setData(r.summary);
      const k = r.summary.drinks.find((d) => d.key === kind), credit = Math.round(ml * (k?.factor || 1));
      toast({ tone: "good", title: `+${liters(ml)} ${k?.label.toLowerCase() || "water"}`, message: kind === "water" || (k && k.factor === 1) ? r.summary.weather.label : `Counts as ${liters(credit)} of hydration. ${r.summary.weather.label}.`, ms: 5200,
        action: { label: "Undo", onClick: () => del(r.id, true) } });
      r.unlocked?.forEach((a) => toast({ tone: "good", title: `${a.name} arrived`, message: "Open the Forest to meet it.", ms: 6000 }));
      setEarlier(false); setWhen("");
    } catch {  }
  };
  const save = async (patch) => { await saveSettings(patch); await reload(); toast({ tone: "good", title: "Saved", ms: 1400 }); };

  const bars = useMemo(() => (h?.week || []).map((d) => ({ label: new Date(d.date + "T12:00").toLocaleDateString(undefined, { weekday: "narrow" }), value: d.ml, tip: shortDate(d.date) })), [h]);
  if (!h) return <div className={embedded ? undefined : "page"} />;
  const w = h.weather, WIcon = WEATHER_ICON[w.state] || Sun, st = h.stats, fc = h.forecast;
  const left = Math.max(0, h.goal_ml - h.today.ml);
  const behind = Math.max(0, Math.round((h.goal_ml * (w.expected_pct / 100) - h.today.ml) / 10) * 10);
  const nowHour = new Date().getHours();
  const dInfo = h.drinks.find((d) => d.key === drink) || h.drinks[0];
  const topDrink = h.drinks.find((d) => d.key === st.top_drink);
  const goalDays = Math.max(h.full_days || 0, st.days_met || 0), bs = st.best_streak || 0;
  const badges = [
    { icon: Droplet, name: "First sip", desc: "Log your first drink", have: h.today.ml > 0 || goalDays > 0 || st.average_ml > 0, now: h.today.ml > 0 ? 1 : 0, target: 1, tone: "#0ea5e9" },
    { icon: Target, name: "Goal day", desc: "Reach your daily goal", have: goalDays >= 1, now: Math.min(1, h.today.pct / 100), target: 1, tone: "#10b981" },
    { icon: Zap, name: "Three in a row", desc: "3 goal days in a row", have: bs >= 3, now: bs, target: 3, tone: "#f59e0b" },
    { icon: Flame, name: "Week of water", desc: "7 goal days in a row", have: bs >= 7, now: bs, target: 7, tone: "#ef4444" },
    { icon: Medal, name: "Two weeks strong", desc: "14 goal days in a row", have: bs >= 14, now: bs, target: 14, tone: "#8b5cf6" },
    { icon: Trophy, name: "Ten goal days", desc: "Reach your goal 10 times", have: goalDays >= 10, now: goalDays, target: 10, tone: "#ec4899" },
    { icon: CloudRain, name: "Rainmaker", desc: "Make it rain in the forest", have: w.state === "rain" || bs >= 3, now: w.score, target: 80, tone: "#3b82f6" },
    { icon: Award, name: "Hydration hero", desc: "30 goal days", have: goalDays >= 30, now: goalDays, target: 30, tone: "#14b8a6" },
  ];
  const FcIcon = (state) => WEATHER_ICON[state] || Sun;

  return (
    <div className={embedded ? "wb-embed" : "page"}>
      {!embedded && <PageHead title="Hydration" sub="Keep the rain coming." />}
      <div className="grid">
        <Card className="col-5 keep">
          <div className="hydro">
            <Glass pct={h.today.pct} pace={w.expected_pct / 100} goal={h.goal_ml} />
            <div className="hydro-side">
              <div className="big-num">{liters(h.today.ml)}</div>
              <div className="muted">of {liters(h.goal_ml)} today</div>
              <div className="hydro-left">{left > 0 ? <><b>{h.today.glasses_left}</b> glass{h.today.glasses_left === 1 ? "" : "es"} to go</> : <><b>Goal reached.</b> Lovely.</>}</div>
              {w.state !== "unplanted" && <div className={`nudge ${behind > 0 ? "behind" : "ok"}`}>{h.today.pct >= 100 ? "Goal reached. The land is happy." : behind > 0 ? `${liters(behind)} behind pace. A glass now keeps the rain coming.` : "On pace. Keep sipping."}</div>}
              <div className="row wrap" style={{ marginTop: 14 }}>
                <Chip tone="info"><Flame size={12} />{h.streak} day streak</Chip><Chip>{h.full_days} goal days</Chip>
              </div>
            </div>
          </div>
          <GlassRow goal={h.goal_ml} glass={glass} ml={h.today.ml} onAdd={() => add(glass)} />
          <div className="divider" />
          <div className="drinks" role="radiogroup" aria-label="What are you drinking?">
            {h.drinks.map((d) => { const I = DRINK_ICON[d.key] || Droplet; return (
              <button key={d.key} role="radio" aria-checked={drink === d.key} className={cx("drink", drink === d.key && "on")} onClick={() => setDrink(d.key)} data-tip={d.factor < 1 ? `Counts ${Math.round(d.factor * 100)}% toward your goal` : "Counts fully"}>
                <I size={16} />{d.label.replace(" water", "")}</button>); })}
          </div>
          <div className="quick">
            <button className="quick-btn primary" onClick={() => add(glass)}><GlassWater size={20} /><b>Glass</b><small>{glass} ml</small></button>
            <button className="quick-btn" onClick={() => add(500)}><Droplet size={20} /><b>Bottle</b><small>500 ml</small></button>
            <button className="quick-btn" onClick={() => add(150)}><Citrus size={20} /><b>Sip</b><small>150 ml</small></button>
          </div>
          {dInfo.factor < 1 && <div className="hint" style={{ marginTop: 8 }}>{dInfo.label} counts {Math.round(dInfo.factor * 100)}% toward your goal, so a {glass} ml glass adds {Math.round(glass * dInfo.factor)} ml.</div>}
          <form className="row wrap" style={{ marginTop: 12 }} onSubmit={(e) => { e.preventDefault(); const n = parseInt(custom, 10); if (n) { add(n); setCustom(""); } }}>
            <input className="input grow" style={{ minWidth: 150 }} type="number" min="10" max="2000" step="10" placeholder="Custom amount in ml" value={custom} onChange={(e) => setCustom(e.target.value)} aria-label="Custom amount in millilitres" />
            <Btn type="submit" disabled={!custom}><Plus size={16} />Add</Btn>
          </form>
          <div className="row wrap" style={{ marginTop: 10, gap: 10 }}>
            <button type="button" className={cx("linkish", earlier && "on")} aria-pressed={earlier} onClick={() => setEarlier((v) => !v)}><Clock size={13} />{earlier ? "Logging for an earlier time" : "Forgot to log one earlier?"}</button>
            {earlier && <TimeField style={{ width: 130, height: 30 }} value={when} max={`${String(nowHour).padStart(2, "0")}:59`} onChange={setWhen} label="Time you drank it" />}
          </div>
        </Card>

        <div className="col-7 keep stack">
          <HydroForecastCard />
          <Card className={`weather-card ${w.state}`}>
            <div className="wx-fx" aria-hidden="true">{Array.from({ length: 16 }, (_, i) => <i key={i} style={{ left: `${(i * 37) % 100}%`, animationDelay: `${(i % 7) * 0.35}s`, animationDuration: `${1.1 + (i % 5) * 0.18}s` }} />)}</div>
            <div className="row" style={{ gap: 16, alignItems: "flex-start" }}>
              <span className="weather-ico"><WIcon size={30} strokeWidth={1.7} /></span>
              <div className="grow">
                <div className="muted" style={{ fontSize: 12.5, fontWeight: 600, letterSpacing: ".06em", textTransform: "uppercase" }}>Forest weather</div>
                <h2 style={{ fontSize: 22, fontWeight: 650, letterSpacing: "-.02em", margin: "2px 0 4px" }}>{w.label}</h2>
                <p className="muted" style={{ maxWidth: 520 }}>{w.detail}</p>
              </div>
              <div className="moist" aria-label={`Moisture ${w.score} out of 100`}><b>{w.score}</b><small>moisture</small></div>
            </div>
            <div style={{ marginTop: 14 }}><Progress value={w.score} tone="water" /></div>
            <div className="scale"><span>Drought</span><span>Dry</span><span>Clear</span><span>Drizzle</span><span>Rain</span></div>
            {w.state !== "unplanted" && (
              <div className="forecast">
                <div className="forecast-h"><CalendarDays size={14} />Tomorrow morning</div>
                {[["if_goal", fc.needed_ml > 0 ? `If you reach your goal today (${liters(fc.needed_ml)} to go)` : "You've reached your goal today"], ["if_stop", "If you stop here"]].filter(([k]) => k === "if_goal" || fc.needed_ml > 0).map(([k, label]) => { const I = FcIcon(fc[k].state); return (
                  <div className={cx("fc", k === "if_goal" ? "good" : "bad")} key={k}><I size={18} /><span className="grow">{label}</span><b>{STATE_NAME[fc[k].state]}</b><small>{fc[k].score}</small></div>); })}
              </div>
            )}
          </Card>
          <Card>
            <CardHead title="Today, hour by hour" sub={st.peak_hour != null ? `You usually drink most around ${hourLabel(st.peak_hour)}` : "Bars are today, dots are your usual pattern"} />
            <HourChart hours={h.hours} habit={h.habit} window={h.window} nowHour={nowHour} unit={liters} />
            <div className="hc-legend"><span><i className="bar" />Today</span><span><i className="dot" />Your usual</span><span><i className="win" />Goal hours</span></div>
            {st.quiet_hour != null && st.peak_hour != null && st.quiet_hour !== st.peak_hour && <div className="hint" style={{ marginTop: 6 }}>Your quietest hour is {hourLabel(st.quiet_hour)}. A glass then would even things out.</div>}
          </Card>
        </div>

        {w.state !== "unplanted" || h.today.ml > 0 ? (
          <Card className="col-12 keep">
            <CardHead title="Today's rhythm" sub="One glass at a time, spread across your day" />
            <Rhythm goal={h.goal_ml} glass={glass} ml={h.today.ml} win={h.window} nowHour={nowHour} />
          </Card>
        ) : null}

        <Card className="col-12 keep">
          <CardHead title="Your hydration" sub={`Last ${st.window_days} days`} />
          <div className="hstats">
            <Stat icon={Droplets} label="Daily average" value={liters(st.average_ml)} sub={st.average_ml ? `${Math.round(100 * st.average_ml / h.goal_ml)}% of your goal` : "Log a drink to begin"} />
            <Stat icon={Target} label="Goal reached" value={`${st.days_met} of ${st.window_days} days`} sub={`${st.goal_rate}% of days`} />
            <Stat icon={Trophy} label="Best day" value={st.best_day ? liters(st.best_day.ml) : "–"} sub={st.best_day ? shortDate(st.best_day.date) : ""} />
            <Stat icon={Flame} label="Best streak" value={`${st.best_streak} day${st.best_streak === 1 ? "" : "s"}`} sub={`Current ${h.streak}`} />
            <Stat icon={TrendingUp} label="This month" value={liters(st.month_ml)} />
            <Stat icon={topDrink ? DRINK_ICON[topDrink.key] || Droplet : Droplet} label="Favourite" value={topDrink ? topDrink.label : "–"} />
          </div>
        </Card>

        <Card className="col-12 keep">
          <CardHead title="Badges" sub={`${badges.filter((b) => b.have).length} of ${badges.length} earned`} />
          <div className="badges">{badges.map((b) => <Badge key={b.name} {...b} />)}</div>
        </Card>

        <Card className="col-7 keep">
          <CardHead title="Last 14 days" sub={`Goal ${liters(h.goal_ml)}`} />
          <GoalBars items={bars} goal={h.goal_ml} unit={liters} labelEvery={1} height={170} />
        </Card>

        <Card className="col-5 keep" flush>
          <div style={{ padding: "16px 20px", borderBottom: "1px solid var(--line)" }}><h2 style={{ fontSize: 15.5, fontWeight: 650 }}>Today's log</h2></div>
          <div style={{ padding: "4px 20px 10px", maxHeight: 330, overflowY: "auto" }}>
            {h.today.entries.map((e) => { const I = DRINK_ICON[e.drink] || Droplet; return (
              <div className="list-row" key={e.id}><span className="avatar neutral" style={{ color: "var(--water)" }}><I size={15} /></span>
                <div className="grow"><b style={{ fontWeight: 580 }}>{liters(e.ml)} {e.drink_label.toLowerCase()}</b><div className="hint">{timeHM(e.ts)}{e.credit_ml !== e.ml ? ` · counts ${liters(e.credit_ml)}` : ""}</div></div>
                <Btn variant="quiet" icon size="sm" aria-label="Remove this entry" onClick={() => del(e.id)}><Trash2 size={16} /></Btn></div>); })}
            {!h.today.entries.length && <Empty icon={Sunrise} title="Nothing logged yet" body="Have a glass of water and tap Glass. The forest will notice." />}
          </div>
        </Card>

        <Card className="col-12 keep">
          <CardHead title="Your plan" />
          <div className="plan">
            <Field label="Daily goal (ml)" htmlFor="hg" hint="Around 2000–3000 ml suits most adults."><input id="hg" className="input" type="number" min="500" max="6000" step="100" defaultValue={h.goal_ml} onBlur={(e) => +e.target.value !== h.goal_ml && save({ hydration_goal_ml: Math.max(500, Math.min(6000, +e.target.value || 2500)) })} /></Field>
            <Field label="Glass size (ml)" htmlFor="gs"><input id="gs" className="input" type="number" min="50" max="1000" step="10" defaultValue={h.glass_ml} onBlur={(e) => +e.target.value !== h.glass_ml && save({ hydration_glass_ml: Math.max(50, Math.min(1000, +e.target.value || 250)) })} /></Field>
            <Field label="Day starts" htmlFor="hs"><Dropdown id="hs" label="Day starts" value={h.window.start} onChange={(v) => save({ hydration_start_hour: +v })} options={Array.from({ length: 12 }, (_, i) => i + 3).map((x) => ({ value: x, label: `${x % 12 || 12} ${x < 12 ? "AM" : "PM"}` }))} /></Field>
            <Field label="Day ends" htmlFor="he"><Dropdown id="he" label="Day ends" value={h.window.end} onChange={(v) => save({ hydration_end_hour: +v })} options={Array.from({ length: 12 }, (_, i) => i + 15).map((x) => ({ value: x, label: `${x % 12 || 12} ${x < 12 ? "AM" : "PM"}` }))} /></Field>
          </div>
          <div className="hint" style={{ marginTop: 10 }}>Your goal is spread across these hours, so “on pace” means what you should have had by now.</div>
          <label className="row" style={{ justifyContent: "space-between", marginTop: 14 }}><span>Gentle reminders when I'm behind</span>
            <Switch checked={settings.hydration_reminders} onChange={(v) => save({ hydration_reminders: v })} label="Reminders" /></label>
        </Card>
      </div>
    </div>
  );
}
