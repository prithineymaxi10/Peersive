import { useEffect, useState } from "react";
import { ForecastCard } from "../components/MlCards.jsx";
import { Link, useNavigate } from "react-router-dom";
import { Activity, AlertTriangle, AppWindow, ArrowDownRight, ArrowUpRight, ChevronLeft, ChevronRight, CloudRain, Droplets, Flame, Gauge, Globe, HourglassIcon, Layers, Lock, ShieldCheck, Target, Timer, TreePine, Moon } from "lucide-react";
import { api } from "../api.js";
import { useApp, useEvent } from "../store.jsx";
import { useFetch, useNow } from "../hooks.js";
import { useAuth } from "../auth/Auth.jsx";
import { Avatar, Btn, Card, CardHead, Chip, Empty, PageHead, Progress, Seg, Skeleton } from "../components/ui.jsx";
import { Heatmap, Legend, Ring, Ribbon, RankList, SplitBar, Sparkline, StackedBars } from "../components/Charts.jsx";
import { addDays, clock, cx, dur, durParts, greeting, liters, prettyDate, shortDT, timeOfDay } from "../util.js";

const STEP = { day: 1, week: 7, month: 30, year: 365 };
const NOUN = { day: "yesterday", week: "the previous 7 days", month: "the previous 30 days", year: "the previous year" };
const PERIOD_ADJ = { day: "daily", week: "weekly", month: "monthly" };
const SOURCES = { focus: "Focus session", blocklist: "Blocklist", schedule: "Schedule", limit: "Limit", session: "Session limit" };

function Big({ sec }) {
  const { h, m, s } = durParts(sec);
  if (!h && !m) return <>{s}<small>s</small></>;
  if (!h) return <>{m}<small>m</small></>;
  return <>{h}<small>h</small>{String(m).padStart(2, "0")}<small>m</small></>;
}

function Stat({ icon: Icon, label, value, sub, spark, color, children, dot }) {
  return (
    <div className="stat card">
      <div className="stat-l">{dot ? <i className="dot" style={{ background: dot }} /> : Icon && <Icon size={15} />}{label}</div>
      {children || <div className="stat-v">{value}</div>}
      <div className="stat-s">{sub}</div>
      {spark && <div className="stat-spark"><Sparkline values={spark} color={color} /></div>}
    </div>
  );
}

function LiveCard() {
  const { live } = useApp();
  const nav = useNavigate();
  const l = live || {};
  const name = l.website || l.app || "Waiting for activity";
  const away = l.state === "idle";
  const stateText = { idle: "You look away. Tracking is paused until you're back.", paused: "Tracking is paused.", blind: "Can't read the active window on this system." }[l.state] || "";
  const soft = (l.soft_limits || [])[0];
  const nb = l.next_break_sec;
  const startFocus = async () => { await api.post("/focus/start", { minutes: 25, block_distracting: true, use_blocklist: true }); nav("/focus"); };
  return (
    <Card className={cx("live", away && "away")}>
      <CardHead title="Right now">{l.class && l.state === "tracking" && <Chip tone={l.class}><i />{l.class[0].toUpperCase() + l.class.slice(1)}</Chip>}</CardHead>
      <div className="row"><Avatar name={name} /><div className="grow"><div className="live-name ellipsis">{name}</div><div className="hint ellipsis">{stateText || l.title || l.category || ""}</div></div></div>
      {away ? <><div className="live-timer away-t"><Moon size={22} />{clock(l.idle?.away_sec || 0)}</div><div className="hint" style={{ marginTop: -4 }}>away since {l.idle?.since ? new Date(l.idle.since.replace(" ", "T")).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "just now"}. Move the mouse to come back.</div></>
        : <><div className="live-timer">{l.state === "tracking" ? clock(l.run_sec || 0) : "–"}</div>
      <div className="hint" style={{ marginTop: -4 }}>on this {l.website ? "site" : "app"} without switching</div></>}
      <div className="live-kv"><div><span>Today</span><b>{dur(l.today_sec || 0)}</b></div><div><span>Next break</span><b>{nb == null ? "Off" : nb >= 60 ? `${Math.round(nb / 60)}m` : `${nb}s`}</b></div>{l.idle?.today_sec > 0 && <div><span>Away today</span><b>{dur(l.idle.today_sec)}</b></div>}</div>
      {(l.limits || []).map((x) => (
        <Chip key={x.name} tone={x.blocked ? "bad" : x.left_sec < 300 ? "warn" : "info"} style={{ alignSelf: "flex-start" }}>
          {x.blocked ? <Lock size={13} /> : <Gauge size={13} />}{x.name}: {x.blocked ? `limit reached (${dur(x.cap_sec)}/${x.period})` : `${dur(x.left_sec)} left this ${x.period}`}</Chip>))}
      {soft && <Chip tone="warn" style={{ alignSelf: "flex-start" }}><HourglassIcon size={13} />{soft.name}: {clock(soft.remaining_sec)} left this session</Chip>}
      {l.focus?.active ? <Btn onClick={() => nav("/focus")}><Timer size={16} />Focus session {clock(l.focus.remaining_sec)}</Btn>
        : <Btn variant="primary" onClick={startFocus}><Timer size={16} />Start 25-minute focus</Btn>}
    </Card>
  );
}

function WellbeingCards() {
  const { settings, toast } = useApp();
  const nav = useNavigate();
  const { data: h, reload: rh, setData: setH } = useFetch("/hydration", { interval: 60000, silent: true });
  const { data: f, reload: rf } = useFetch("/forest", { interval: 60000, silent: true });
  const glass = settings.hydration_glass_ml || 250;
  const drink = async () => {
    const r = await api.post("/hydration", { ml: glass });
    setH(r.summary); rf();
    toast({ tone: "good", title: `+${glass} ml`, message: "Nicely done." });
  };
  const w = h?.weather, state = w?.state;
  return (
    <>
      <Card className="col-6 well well-water">
        <CardHead title="Hydration"><Link to="/wellbeing?tab=water">Details</Link></CardHead>
        {h ? <>
          <div className="row" style={{ alignItems: "flex-end" }}>
            <div className="well-big">{liters(h.today.ml)}<small> / {liters(h.goal_ml)}</small></div>
            {w && <Chip tone={state === "rain" || state === "mist" ? "info" : state === "drought" || state === "dry" ? "warn" : ""} className="right"><CloudRain size={13} />{w.label}</Chip>}
          </div>
          <Progress value={h.today.pct} tone="water" />
          <div className="row"><span className="hint grow">{h.today.pct >= 100 ? "Goal reached. The land is happy." : `${h.today.glasses_left} glass${h.today.glasses_left === 1 ? "" : "es"} to go`}</span>
            <Btn size="sm" variant="primary" onClick={drink}><Droplets size={14} />+{glass} ml</Btn></div>
        </> : <Skeleton h={90} />}
      </Card>
      <Card className="col-6 well well-forest">
        <CardHead title="Your forest"><Link to="/forest">Open</Link></CardHead>
        {f ? <>
          <div className="row" style={{ alignItems: "flex-end" }}>
            <div className="well-big" style={{ fontSize: 26 }}>{f.level.name}</div>
            <span className="hint right">{f.unlocked_count}/{f.total_animals} animals</span>
          </div>
          <Progress value={f.level.progress} />
          <div className="hint">{f.tips[0] || "Keep going. Every habit grows the forest."}</div>
        </> : <Skeleton h={90} />}
      </Card>
    </>
  );
}

function LimitAlerts() {
  const { data } = useFetch("/limits", { interval: 15000, silent: true });
  const hot = (data?.limits || []).filter((l) => l.enabled && l.block_mode === "hard" && l.pct >= 80);
  if (!hot.length) return null;
  return (
    <div className="alerts" role="status">
      {hot.map((l) => (
        <Link to="/limits" key={l.id} className={cx("alert", l.blocked ? "bad" : "warn")}>
          {l.blocked ? <Lock size={16} /> : <AlertTriangle size={16} />}
          <span><b>{l.display || l.name}</b> {l.blocked ? `reached its ${l.limit_minutes} min ${PERIOD_ADJ[l.period] || l.period} limit and is blocked until the ${l.period} resets.` : `is at ${Math.round(l.pct)}% of its ${l.limit_minutes} min ${PERIOD_ADJ[l.period] || l.period} limit.`}</span>
        </Link>))}
    </div>
  );
}

function ScoreBreakdown({ data }) {
  const sc = data.score, t = data.totals;
  if (!sc) return <Card className="col-4 keep"><CardHead title="Focus score" /><Empty icon={Gauge} title="No score yet" body="It appears once there is some tracked activity." /></Card>;
  const rows = [["Time mix", sc.base, "var(--accent)", "Productive time counts fully, neutral half"], ["Blocked distractions", -sc.penalty, "var(--distracting)", "A small deduction for each stopped distraction"], ["Focus sessions", sc.bonus, "var(--productive)", "Credit for time spent in focus sessions"]];
  const gain = t.seconds ? Math.min(25, Math.round(100 * 1800 / t.seconds)) : 0;
  const lever = sc.penalty >= 8 ? "Fewer blocked distractions would recover the most points." : sc.bonus < 6 ? "A focus session adds the quickest bonus." : t.distracting > t.productive ? `Another 30 productive minutes would lift your time mix by up to ${gain} points.` : "You're in a strong place. Keep the rhythm.";
  return (
    <Card className="col-4 keep">
      <CardHead title="Focus score" sub="How it adds up" />
      <div className="row" style={{ gap: 14, marginBottom: 12 }}><Ring value={sc.value} size={64} stroke={8} fontSize={18} label={sc.value} color={sc.value >= 70 ? "var(--productive)" : sc.value >= 40 ? "var(--accent)" : "var(--distracting)"} />
        <div><b style={{ fontSize: 17 }}>{sc.value >= 70 ? "Strong" : sc.value >= 40 ? "Room to grow" : "Distraction-heavy"}</b><div className="muted" style={{ fontSize: 13 }}>out of 100</div></div></div>
      <div className="parts">{rows.map(([l, v, c, tip]) => (
        <div key={l} className="part" data-tip={tip}><span>{l}</span><div className="part-bar"><i style={{ width: `${Math.min(100, Math.abs(v))}%`, background: c }} /></div><b>{v > 0 && l !== "Time mix" ? "+" : ""}{v}</b></div>))}</div>
      <div className="hint" style={{ marginTop: 10 }}>{lever}</div>
    </Card>
  );
}

function TopDistractions({ data }) {
  const items = [...data.top_sites, ...data.top_apps].filter((x) => x.class === "distracting").sort((a, b) => b.seconds - a.seconds).slice(0, 5);
  return (
    <Card className="col-4 keep">
      <CardHead title="Top distractions" sub={items.length ? `${dur(items.reduce((a, x) => a + x.seconds, 0))} in total` : ""}><Link to="/blocklist">Block</Link></CardHead>
      {items.length ? <RankList items={items} max={5} /> : <Empty icon={Flame} title="No distractions" body="Nothing distracting in this period. Nicely done." />}
    </Card>
  );
}

function GoalsGlance() {
  const lim = useFetch("/limits", { interval: 20000, silent: true });
  const goals = useFetch("/goals", { interval: 60000, silent: true });
  const L = (lim.data?.limits || []).filter((l) => l.enabled && l.block_mode === "hard").slice(0, 3), G = (goals.data?.goals || []).slice(0, 3);
  return (
    <Card className="col-4 keep">
      <CardHead title="Limits & goals"><Link to="/limits">Manage</Link></CardHead>
      {L.length + G.length === 0 ? <Empty icon={Target} title="Nothing set" body="Set a limit on an app or a goal to track here."><Link className="btn" to="/limits">Add one</Link></Empty> : (
        <div className="glance">
          {L.map((l) => <div key={`l${l.id}`}><div className="row"><span className="grow ellipsis">{l.display || l.name}</span><small className={l.blocked ? "bad" : ""}>{l.blocked ? "Blocked" : `${dur(Math.max(0, l.limit_minutes * 60 - l.used_sec))} left`}</small></div><Progress value={Math.min(100, l.pct)} tone={l.pct >= 100 ? "warn" : l.pct >= 80 ? "warn" : ""} /></div>)}
          {G.map((g) => <div key={`g${g.id}`}><div className="row"><span className="grow ellipsis">{g.title}</span><small className={g.on_track ? "good" : ""}>{g.on_track ? (g.direction === "min" ? "On track" : "In budget") : (g.direction === "min" ? "Behind" : "Over")}</small></div><Progress value={g.pct} tone={g.on_track ? "good" : "warn"} /></div>)}
        </div>)}
    </Card>
  );
}

function Highlights({ data, tl, period }) {
  const t = data.totals;
  if (!t.seconds) return null;
  const topApp = data.top_apps.find((a) => a.category !== "Web browser") || data.top_apps[0], topSite = data.top_sites[0];
  const best = data.peak_hour != null ? new Date(2000, 0, 1, data.peak_hour).toLocaleTimeString([], { hour: "numeric" }) : null;
  const items = [
    topApp && { icon: AppWindow, label: "Most used app", value: topApp.name, sub: `${dur(topApp.seconds)} · ${Math.round(topApp.pct)}% of time` },
    topSite && { icon: Globe, label: "Top website", value: topSite.name, sub: `${dur(topSite.seconds)} · ${Math.round(topSite.pct)}% of time` },
    best && { icon: Activity, label: "Busiest hour", value: best, sub: period === "day" ? "Most active time today" : "Across this period" },
    period === "day" && tl?.longest_focus_sec ? { icon: Timer, label: "Longest focus stretch", value: dur(tl.longest_focus_sec), sub: "Without a distraction" } : { icon: Timer, label: "Focus time", value: dur(t.focus_minutes * 60), sub: `${t.focus_sessions} session${t.focus_sessions === 1 ? "" : "s"}` },
    { icon: Layers, label: "App switches", value: t.switches, sub: period === "day" ? "Fewer usually means deeper work" : `${Math.round(t.switches / Math.max(1, t.active_days))} per active day` },
  ].filter(Boolean);
  return <div className="highlights">{items.map((x) => <div key={x.label} className="hl-card"><span className="hl-ico"><x.icon size={16} /></span><div><small>{x.label}</small><b className="ellipsis">{x.value}</b><em className="ellipsis">{x.sub}</em></div></div>)}</div>;
}

export default function Overview() {
  const { today, live, settings } = useApp();
  const { user } = useAuth();
  const clockNow = useNow(60000), who = (settings?.display_name || user || "").trim();
  const [period, setPeriod] = useState("day");
  const [anchor, setAnchor] = useState(today);
  const { data, reload, loading } = useFetch(`/dashboard?period=${period}&date=${anchor}`, { interval: 30000, silent: true });
  const { data: tl, reload: reloadTl } = useFetch(period === "day" ? `/timeline?date=${anchor}` : null, { interval: 30000, silent: true });
  const { data: ev, reload: reloadEv } = useFetch("/events?kind=block&limit=6", { silent: true });
  useEvent("block", () => { reload(); reloadEv(); reloadTl(); });
  useEffect(() => { setAnchor(today); }, [period, today]);

  const t = data?.totals;
  const now = new Date(), nowSec = now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds();
  const series = data?.series || [];
  return (
    <div className="page">
      <PageHead title={`${greeting(clockNow)}${who ? `, ${who}` : ""}`} sub={prettyDate(today)}>
        <Seg label="Period" value={period} onChange={setPeriod} options={[["day", "Day"], ["week", "Week"], ["month", "Month"], ["year", "Year"]]} />
        <div className="row" style={{ gap: 4 }}>
          <Btn icon aria-label="Previous" onClick={() => setAnchor(addDays(anchor, -STEP[period]))}><ChevronLeft size={18} /></Btn>
          <Btn onClick={() => setAnchor(today)}>Today</Btn>
          <Btn icon aria-label="Next" disabled={!data || data.is_current} onClick={() => { const n = addDays(anchor, STEP[period]); setAnchor(n > today ? today : n); }}><ChevronRight size={18} /></Btn>
        </div>
      </PageHead>

      {!data ? <div className="stack"><Skeleton h={250} /><Skeleton h={110} /></div> : <div style={{ opacity: loading ? .7 : 1, transition: "opacity .2s" }}>
        <LimitAlerts />
        <Card className="hero">
          {!t.seconds ? <Empty icon={Activity} title={period === "day" ? "Nothing tracked yet" : "No activity in this period"} body="Leave Peersive running and your day fills in here, minute by minute. Want to look around first? Load sample data in Settings.">
            <Link className="btn" to="/settings">Open settings</Link></Empty> : <>
            <div className="hero-top">
              <div>
                <div className="hero-label">{data.label} · screen time</div>
                <div className="row" style={{ gap: 14, alignItems: "flex-end" }}>
                  <div className="hero-total"><Big sec={t.seconds} /></div>
                  {t.change_pct !== null && <span className={`delta ${t.change_pct <= 0 ? "good" : "bad"}`} data-tip={`Compared with ${NOUN[period]}: ${dur(t.prev_seconds)}`}>
                    {t.change_pct <= 0 ? <ArrowDownRight size={14} /> : <ArrowUpRight size={14} />}{Math.abs(t.change_pct).toFixed(0)}%</span>}
                </div>
              </div>
              <Legend />
            </div>
            {period === "day" && tl ? <Ribbon segments={tl.segments} nowSec={data.is_current ? nowSec : null} />
              : <StackedBars series={series.map((s) => ({ ...s, tipLabel: period === "year" ? s.label : s.key }))} every={period === "month" ? 4 : 1} height={200} />}
            <div className="hero-foot">
              {period === "day" && tl ? <>
                <span>First activity <b>{tl.first != null ? timeOfDay(tl.first) : "–"}</b></span><span>Last activity <b>{tl.last != null ? timeOfDay(tl.last) : "–"}</b></span>
                <span>Longest focus stretch <b>{tl.longest_focus_sec ? dur(tl.longest_focus_sec) : "–"}</b></span><span>App switches <b>{t.switches}</b></span></>
                : <><span>Average per active day <b>{dur(t.avg_daily_seconds)}</b></span><span>Active days <b>{t.active_days}</b></span>
                  {series.length > 0 && (() => { const b = [...series].sort((x, y) => y.total - x.total)[0]; return <span>Busiest <b>{b.tipLabel || b.label}</b> ({dur(b.total)})</span>; })()}</>}
            </div>
          </>}
        </Card>

        <div className="stats gap-section">
          <Stat label="Focus score" sub={data.score ? (data.score.value >= 70 ? "Strong day" : data.score.value >= 40 ? "Room to grow" : "Distraction-heavy") : "Needs some activity"}>
            <div className="stat-score" data-tip={data.score ? `<b>Focus score ${data.score.value}</b><div>${data.score.base} from time mix (productive full credit, neutral half)</div><div>−${data.score.penalty} for blocked distractions</div><div>+${data.score.bonus} for focus sessions</div>` : "Needs some activity first"}>
              <Ring value={data.score?.value || 0} size={58} stroke={7} fontSize={16} label={data.score ? data.score.value : "–"} color={!data.score ? "var(--neutral)" : data.score.value >= 70 ? "var(--productive)" : data.score.value >= 40 ? "var(--accent)" : "var(--distracting)"} />
              <div className="stat-v">{data.score ? data.score.value : "–"}<small>/100</small></div></div></Stat>
          <Stat dot="var(--productive)" label="Productive" value={dur(t.productive)} sub={`${Math.round(t.productive / (t.seconds || 1) * 100)}% of screen time`} spark={series.map((s) => s.productive)} color="var(--productive)" />
          <Stat dot="var(--distracting)" label="Distracting" value={dur(t.distracting)} sub={`${Math.round(t.distracting / (t.seconds || 1) * 100)}% of screen time`} spark={series.map((s) => s.distracting)} color="var(--distracting)" />
          <Stat icon={ShieldCheck} label="Blocked" value={t.blocks} sub={data.top_blocked[0] ? `Most: ${data.top_blocked[0].name}` : "Nothing stopped"} />
          <Stat icon={Timer} label="Focus time" value={dur(t.focus_minutes * 60)} sub={`${t.focus_sessions} session${t.focus_sessions === 1 ? "" : "s"}`} />
        </div>

        <div className="gap-section"><Highlights data={data} tl={tl} period={period} /></div>

        <div className="grid gap-section">
          <div className="col-4"><LiveCard /></div>
          <Card className="col-8">
            {period === "day" ? <><CardHead title="By hour" sub={data.peak_hour != null ? `Busiest around ${new Date(2000, 0, 1, data.peak_hour).toLocaleTimeString([], { hour: "numeric" })}` : ""} /><StackedBars series={series} every={3} height={220} /></>
              : <><CardHead title="Weekly rhythm" sub="Darker means more time" /><Heatmap matrix={data.heat} /></>}
          </Card>
          {period === "day" && anchor === today && <div className="col-12"><ForecastCard /></div>}
          <ScoreBreakdown data={data} />
          <TopDistractions data={data} />
          <GoalsGlance />
          <WellbeingCards />
          <Card className="col-6"><CardHead title="Top apps" sub={data.top_apps.length ? `${data.top_apps.length} shown` : ""} />
            {data.top_apps.length ? <RankList items={data.top_apps} max={7} /> : <Empty icon={AppWindow} title="No apps yet" body="Apps appear here as you use them." />}</Card>
          <Card className="col-6"><CardHead title="Top websites" />
            {data.top_sites.length ? <RankList items={data.top_sites} max={7} /> : <Empty icon={Globe} title="No websites yet" body="Websites appear when you browse. Install the browser extension for exact sites." />}</Card>
          <Card className="col-6"><CardHead title="Categories" />
            {t.seconds ? <><SplitBar t={t} /><div style={{ height: 16 }} /><RankList items={data.per_category} max={6} avatars={false} /></> : <Empty icon={Layers} title="No categories yet" body="Time is grouped by category once there is activity." />}</Card>
          <Card className="col-6"><CardHead title="Recently blocked"><Link to="/blocklist">Manage blocklist</Link></CardHead>
            {ev?.events?.length ? ev.events.map((e) => (
              <div className="list-row" key={e.id}><Avatar name={e.payload.name || "?"} size="sm" /><div className="grow"><b style={{ fontWeight: 580 }}>{e.payload.name}</b><div className="hint">{SOURCES[e.payload.source] || e.payload.source}{e.payload.action ? ` · ${e.payload.action.replace("_", " ")}` : ""}</div></div><span className="hint">{shortDT(e.ts)}</span></div>
            )) : <Empty icon={ShieldCheck} title="Nothing blocked yet" body="When Peersive stops a distraction, it shows up here."><Link className="btn" to="/blocklist">Set up blocking</Link></Empty>}</Card>
        </div>
      </div>}
    </div>
  );
}
