import { useEffect, useState } from "react";
import { LimitForecastCard } from "../components/MlCards.jsx";
import * as Lucide from "lucide-react";
import { Gauge, Layers, Lock, Plus, Target, Trash2 } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useFetch } from "../hooks.js";
import { Avatar, Btn, Card, CardHead, Chip, Empty, Field, PageHead, Progress, Switch } from "../components/ui.jsx";
import { Ring } from "../components/Charts.jsx";
import { BlockInput, Dropdown } from "../components/Combo.jsx";
import { dur } from "../util.js";

const METRIC = { screen_time: "Screen time", productive: "Productive time", distracting: "Distracting time", focus: "Focus sessions" };

export default function Limits() {
  const { categories, settings, saveSettings, toast, confirm, today } = useApp();
  const lim = useFetch("/limits", { interval: 15000, silent: true });
  const goals = useFetch("/goals");
  const day = useFetch(`/dashboard?period=day&date=${today}`, { silent: true });
  const [f, setF] = useState({ kind: "website", name: "", minutes: 60, period: "day", mode: "hard" });
  const [g, setG] = useState({ title: "", minutes: 300, metric: "screen_time", direction: "min", period: "week" });
  const cats = categories.filter((c) => c !== "Uncategorized");
  useEffect(() => setF((x) => ({ ...x, name: x.kind === "category" ? cats[0] || "" : "" })), [f.kind]);

  const addLimit = async () => { try { await api.post("/limits", { kind: f.kind, name: f.name, limit_minutes: +f.minutes, period: f.period, block_mode: f.mode }); setF({ ...f, name: f.kind === "category" ? f.name : "" }); toast({ tone: "good", title: "Limit added" }); lim.reload(); } catch {  } };
  const addGoal = async () => { try { await api.post("/goals", { title: g.title, target_minutes: +g.minutes, metric: g.metric, direction: g.direction, period: g.period }); setG({ ...g, title: "" }); toast({ tone: "good", title: "Goal added", message: "Meet it to grow your forest." }); goals.reload(); } catch {  } };
  const goalSec = (settings.daily_goal_minutes || 480) * 60, used = day.data?.totals.seconds || 0;

  return (
    <div className="page">
      <PageHead title="Limits & goals" sub="Daily caps and targets that keep you honest." />
      <div className="grid">
        <div className="col-7 keep stack">
          <Card><CardHead title="Add a limit" />
            <div className="row wrap" style={{ alignItems: "flex-end" }}>
              <Field label="Applies to" style={{ width: 138 }}><Dropdown id="lim-kind" label="Applies to" value={f.kind} onChange={(v) => setF({ ...f, kind: v, name: "" })} options={[{ value: "website", label: "Website", icon: Lucide.Globe }, { value: "app", label: "App", icon: Lucide.AppWindow }, { value: "category", label: "Category", icon: Lucide.Tag }]} /></Field>
              <Field label={{ website: "Website", app: "App", category: "Category" }[f.kind]} className="grow" style={{ minWidth: 120 }}>
                {f.kind === "category" ? <Dropdown id="lim-cat" label="Category" value={f.name} onChange={(v) => setF({ ...f, name: v })} options={cats.map((c) => ({ value: c, label: c }))} />
                  : <BlockInput id="lim-name" kind={f.kind} value={f.name} onChange={(v) => setF({ ...f, name: v })} onEnter={() => f.name && addLimit()} />}</Field>
              <Field label="Minutes" style={{ width: 84 }}><input className="input" type="number" min="1" value={f.minutes} onChange={(e) => setF({ ...f, minutes: e.target.value })} /></Field>
              <Field label="Per" style={{ width: 118 }}><Dropdown id="lim-per" label="Per" value={f.period} onChange={(v) => setF({ ...f, period: v })} options={[{ value: "day", label: "Day", icon: Lucide.Sun }, { value: "week", label: "Week", icon: Lucide.CalendarRange }, { value: "month", label: "Month", icon: Lucide.CalendarDays }]} /></Field>
            </div>
            <div className="row wrap" style={{ marginTop: 12, alignItems: "flex-end" }}>
              <Field label="How to enforce" className="grow" style={{ minWidth: 240 }} hint={f.mode === "hard" ? "Counts all your time on it. When the total is reached, it's blocked until the period resets." : "Closes it after this many minutes in a row. You can reopen it, and the clock starts again."}>
                <Dropdown id="lim-mode" label="How to enforce" value={f.mode} onChange={(v) => setF({ ...f, mode: v })} options={[{ value: "hard", label: "Block once the total is used up", hint: "Counts everything in the period", icon: Lucide.Lock }, { value: "soft", label: "Close after one unbroken session", hint: "You can reopen it; the clock restarts", icon: Lucide.Timer }]} /></Field>
              <Btn variant="primary" onClick={addLimit} disabled={!f.name}><Plus size={16} />Add limit</Btn></div></Card>
          <Card flush><div style={{ padding: "4px 20px 8px" }}>
            {lim.data?.limits.map((l) => { const cap = l.limit_minutes * 60, over = l.used_sec >= cap; return (
              <div className="list-row" style={{ alignItems: "flex-start" }} key={l.id}>
                {l.kind === "category" ? <span className="avatar neutral"><Layers size={15} /></span> : <Avatar name={l.display || l.name} />}
                <div className="grow"><div className="row wrap" style={{ gap: 8 }}><b style={{ fontWeight: 600 }}>{l.display || l.name}</b>{l.blocked && <Chip tone="bad"><Lock size={12} />Blocked</Chip>}<Chip>{l.block_mode === "hard" ? `${l.limit_minutes}m per ${l.period}` : `${l.limit_minutes}m per session`}</Chip></div>
                  {l.block_mode === "hard" ? <><div style={{ margin: "8px 0 4px" }}><Progress value={l.pct} tone={over || l.pct > 80 ? "warn" : ""} /></div><div className="hint">{dur(l.used_sec)} of {dur(cap)} used this {l.period}{over ? " · limit reached" : ""}</div></>
                    : <div className="hint" style={{ marginTop: 4 }}>Closes after {l.limit_minutes} minutes without switching away. Used {dur(l.used_sec)} this {l.period}.</div>}</div>
                <input className="input" type="number" min="1" defaultValue={l.limit_minutes} style={{ width: 78, height: 30 }} aria-label={`Minutes for ${l.name}`} onBlur={async (e) => { if (+e.target.value !== l.limit_minutes) { await api.patch(`/limits/${l.id}`, { limit_minutes: +e.target.value }); toast({ tone: "good", title: "Limit updated", ms: 1500 }); lim.reload(); } }} />
                <Switch checked={l.enabled} label="Enabled" onChange={async (v) => { await api.patch(`/limits/${l.id}`, { enabled: v }); lim.reload(); }} />
                <Btn variant="quiet" icon size="sm" aria-label={`Delete limit for ${l.name}`} onClick={async () => { if (await confirm({ title: "Delete this limit?", confirm: "Delete", danger: true })) { await api.del(`/limits/${l.id}`); lim.reload(); } }}><Trash2 size={16} /></Btn>
              </div>); })}
            {lim.data && !lim.data.limits.length && <Empty icon={Gauge} title="No limits yet" body="Set a cap on the sites, apps or categories that eat your time." />}
          </div></Card>
        </div>

        <div className="col-5 keep stack">
          <LimitForecastCard onAdded={lim.reload} />
          <Card><CardHead title="Daily screen time" />
            <div className="row" style={{ gap: 18 }}>
              <Ring value={Math.min(100, used / goalSec * 100)} size={96} stroke={10} fontSize={19} color={used > goalSec ? "var(--distracting)" : "var(--accent)"} label={`${Math.round(used / goalSec * 100)}%`} />
              <div className="grow"><div style={{ fontSize: 26, fontWeight: 650, letterSpacing: "-.02em" }}>{dur(used)}</div><div className="muted">of your {dur(goalSec)} goal today</div>
                <div className="row" style={{ marginTop: 10 }}><input className="input" type="number" min="0.5" max="24" step="0.5" defaultValue={(settings.daily_goal_minutes || 480) / 60} style={{ width: 84, height: 30 }} aria-label="Daily goal in hours" onBlur={async (e) => { await saveSettings({ daily_goal_minutes: Math.round(+e.target.value * 60) }); toast({ tone: "good", title: "Daily goal saved", ms: 1600 }); }} /><span className="muted">hours a day</span></div></div></div></Card>
          <Card><CardHead title="Goals" sub="Meeting a goal brings new animals to your forest." />
            {goals.data?.goals.map((x) => (
              <div className="list-row" style={{ alignItems: "flex-start" }} key={x.id}><div className="grow"><div className="row"><b style={{ fontWeight: 600 }}>{x.title}</b><Chip tone={x.on_track ? "good" : "warn"} className="right">{x.on_track ? (x.direction === "min" ? "On track" : "Within budget") : (x.direction === "min" ? "Behind" : "Over budget")}</Chip></div>
                <div style={{ margin: "8px 0 4px" }}><Progress value={x.pct} tone={x.on_track ? "good" : "warn"} /></div><div className="hint">{METRIC[x.metric]} · {dur(x.current_sec)} of {dur(x.target_minutes * 60)} {x.direction === "min" ? "target" : "budget"} this {x.period}</div></div>
                <Btn variant="quiet" icon size="sm" aria-label={`Delete goal ${x.title}`} onClick={async () => { await api.del(`/goals/${x.id}`); goals.reload(); }}><Trash2 size={16} /></Btn></div>))}
            {goals.data && !goals.data.goals.length && <Empty icon={Target} title="No goals yet" body="Add a target below, like 10 hours of focus a week." />}
            <div className="divider" />
            <div className="stack">
              <div className="row wrap"><Field label="Goal" className="grow" style={{ minWidth: 160 }}><input className="input" maxLength={80} placeholder="e.g. Study time" value={g.title} onChange={(e) => setG({ ...g, title: e.target.value })} /></Field>
                <Field label="Minutes" style={{ width: 100 }}><input className="input" type="number" min="1" value={g.minutes} onChange={(e) => setG({ ...g, minutes: e.target.value })} /></Field></div>
              <div className="row wrap"><Field label="Measure" className="grow" style={{ minWidth: 150 }}><Dropdown id="goal-metric" label="Measure" value={g.metric} onChange={(v) => setG({ ...g, metric: v })} options={Object.entries(METRIC).map(([k, v]) => ({ value: k, label: v }))} /></Field>
                <Field label="Aim to" style={{ width: 190 }}><Dropdown id="goal-dir" label="Aim to" value={g.direction} onChange={(v) => setG({ ...g, direction: v })} options={[{ value: "min", label: "Reach at least", icon: Lucide.TrendingUp }, { value: "max", label: "Stay under", icon: Lucide.TrendingDown }]} /></Field>
                <Field label="Per" style={{ width: 130 }}><Dropdown id="goal-per" label="Per" value={g.period} onChange={(v) => setG({ ...g, period: v })} options={[{ value: "week", label: "Week", icon: Lucide.CalendarRange }, { value: "day", label: "Day", icon: Lucide.Sun }, { value: "month", label: "Month", icon: Lucide.CalendarDays }]} /></Field></div>
              <div><Btn onClick={addGoal} disabled={!g.title.trim()}><Plus size={16} />Add goal</Btn></div>
            </div></Card>
        </div>
      </div>
    </div>
  );
}
