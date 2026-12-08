import { useState } from "react";
import { DayTypesCard, RiskCard } from "../components/MlCards.jsx";
import * as Lucide from "lucide-react";
import { BarChart3, Copy, Droplets, Lock, Moon, NotebookPen, ShieldCheck, Sparkles as Spark, Timer, TrendingDown, TrendingUp } from "lucide-react";
import { useFetch } from "../hooks.js";
import { Btn, Card, CardHead, Chip, Empty, PageHead, Progress, Seg } from "../components/ui.jsx";
import { useApp } from "../store.jsx";
import { Heatmap, Legend, RankList, Ring, Sparkline, StackedBars } from "../components/Charts.jsx";
import { cx, dur, hourLabel, liters } from "../util.js";

const pascal = (n) => n.split("-").map((w) => w[0].toUpperCase() + w.slice(1)).join("");
const Icon = ({ name, size = 19 }) => { const C = Lucide[pascal(name || "sparkles")] || Lucide.Sparkles; return <C size={size} />; };

function WeeklyReview() {
  const { toast } = useApp();
  const wk = useFetch("/dashboard?period=week", { silent: true });
  const hy = useFetch("/hydration", { silent: true });
  const fo = useFetch("/forest", { silent: true });
  const jo = useFetch("/journal/overview", { silent: true });
  const d = wk.data, t = d?.totals;
  if (!d || !hy.data) return null;
  const last7 = hy.data.week.slice(-7), waterDays = last7.filter((x) => x.met).length;
  const avgWater = Math.round(last7.reduce((a, x) => a + x.ml, 0) / 7);
  const top = d.top_apps[0], site = d.top_sites?.[0];
  const goodWeek = (d.score?.value || 0) >= 60;
  const lines = [];
  if (t.seconds) {
    lines.push(`You spent ${dur(t.seconds)} on screens${t.change_pct != null ? `, ${Math.abs(t.change_pct).toFixed(0)}% ${t.change_pct <= 0 ? "less" : "more"} than the week before` : ""}.`);
    lines.push(`${Math.round(t.productive / t.seconds * 100)}% was productive and ${Math.round(t.distracting / t.seconds * 100)}% distracting${top ? `. Most of your time went to ${top.name}${site ? `, and ${site.name} led the websites` : ""}` : ""}.`);
  } else lines.push("No tracked activity this week yet.");
  if (t.focus_sessions) lines.push(`You completed ${t.focus_sessions} focus session${t.focus_sessions === 1 ? "" : "s"} (${dur(t.focus_minutes * 60)}).`);
  if (t.blocks) lines.push(`Peersive stopped ${t.blocks} distraction${t.blocks === 1 ? "" : "s"}.`);
  lines.push(`You reached your water goal on ${waterDays} of 7 days, averaging ${liters(avgWater)} a day.`);
  const tip = !t.seconds ? "Leave Peersive running to see patterns here." : t.distracting / t.seconds > 0.3 ? "Try a daily focus session first thing in the morning, before distractions start." : waterDays < 4 ? "A glass of water with each break would lift your water streak." : "Keep this rhythm going. Your forest is growing.";
  const copy = async () => { const txt = ["Peersive weekly review", "", ...lines, "", `Tip: ${tip}`].join("\n"); try { await navigator.clipboard.writeText(txt); toast({ tone: "good", title: "Summary copied", ms: 1600 }); } catch { toast({ title: "Couldn't copy", ms: 1800 }); } };
  return (
    <Card className="col-12 review">
      <CardHead title="Your week in review" sub="Last 7 days"><Btn size="sm" onClick={copy}><Copy size={14} />Copy summary</Btn></CardHead>
      <div className="review-grid">
        <div className="review-tiles">
          <div><span><Timer size={14} />Screen time</span><b>{dur(t.seconds)}</b>{t.change_pct != null && <em className={t.change_pct <= 0 ? "good" : "bad"}>{t.change_pct <= 0 ? <TrendingDown size={13} /> : <TrendingUp size={13} />}{Math.abs(t.change_pct).toFixed(0)}%</em>}</div>
          <div><span><Spark size={14} />Focus score</span><b>{d.score ? d.score.value : "–"}</b><em className={goodWeek ? "good" : ""}>{goodWeek ? "Strong" : "Room to grow"}</em></div>
          <div><span><ShieldCheck size={14} />Distractions stopped</span><b>{t.blocks}</b></div>
          <div><span><Droplets size={14} />Water-goal days</span><b>{waterDays}<small>/7</small></b></div>
          <div><span><NotebookPen size={14} />Notebook pages</span><b>{jo.data?.entries ?? 0}</b></div>
          <div><span><Spark size={14} />Animals met</span><b>{fo.data ? `${fo.data.unlocked_count}/${fo.data.total_animals}` : "–"}</b></div>
        </div>
        <div className="review-text">{lines.map((l, k) => <p key={k}>{l}</p>)}<p className="review-tip"><Spark size={15} />{tip}</p></div>
      </div>
    </Card>
  );
}


const HEAT = { all: ["Activity", "var(--accent)"], productive: ["Productive", "var(--productive)"], distracting: ["Distracting", "var(--distracting)"] };
function Patterns() {
  const [days, setDays] = useState(28), [layer, setLayer] = useState("all");
  const { data: p } = useFetch(`/insights/patterns?days=${days}`, { silent: true });
  if (!p) return null;
  if (!p.active_days) return <Card className="col-12"><CardHead title="Patterns" /><Empty icon={BarChart3} title="Patterns need a few days of data" body="After a couple of days of tracking, Peersive shows when you focus best and what pulls you off track." /></Card>;
  const hourSeries = p.hours.map((h) => ({ key: h.hour, label: String(h.hour).padStart(2, "0"), tipLabel: hourLabel(h.hour), productive: h.productive, distracting: h.distracting, neutral: Math.max(0, h.all - h.productive - h.distracting), total: h.all }));
  const score = p.series.map((x) => x.score).reduce((acc, v) => { acc.push(v ?? acc[acc.length - 1] ?? 0); return acc; }, []);
  const c = p.consistency, f = p.focus, dd = p.distractions;
  const maxWk = Math.max(1, ...p.weekdays.map((w) => w.avg_seconds));
  const [lbl, color] = HEAT[layer];
  return (
    <>
      <div className="col-12 row" style={{ marginTop: 4 }}>
        <div className="grow"><h2 className="sect">Patterns</h2><div className="muted" style={{ fontSize: 13 }}>{p.active_days} active days in the last {p.days}</div></div>
        <Seg label="Pattern range" value={days} onChange={setDays} options={[[14, "2 weeks"], [28, "4 weeks"], [60, "8 weeks"]]} />
      </div>

      {p.findings.length > 0 && <div className="col-12 findings">{p.findings.map((x, k) => <div key={k} className={`insight ${x.tone}`}><span className="ii"><Icon name={x.icon} /></span><div><h3>{x.title}</h3><p>{x.body}</p></div></div>)}</div>}

      <Card className="col-8 keep">
        <CardHead title="Your week, hour by hour" sub={lbl}><Seg size="sm" label="Layer" value={layer} onChange={setLayer} options={Object.entries(HEAT).map(([k, [l]]) => [k, l])} /></CardHead>
        <Heatmap matrix={p.heat[layer]} color={color} />
        <div className="hint" style={{ marginTop: 10 }}>Each square is the total time over the last {p.days} days. Switch layers to see when you're productive or distracted.</div>
      </Card>

      <Card className="col-4 keep">
        <CardHead title="Consistency" sub={`${p.days} days`} />
        <div className="row" style={{ gap: 16 }}>
          <Ring value={c.score ?? 0} size={88} stroke={9} fontSize={24} label={c.score ?? "–"} color={c.score >= 70 ? "var(--productive)" : c.score >= 40 ? "var(--accent)" : "var(--distracting)"} />
          <div><b style={{ fontSize: 15 }}>{c.good_days} of {c.active_days} days</b><div className="muted" style={{ fontSize: 13 }}>scored 60 or more on time mix</div><div className="muted" style={{ fontSize: 13, marginTop: 4 }}>Tracked {c.regularity}% of days</div></div>
        </div>
        <div style={{ marginTop: 14 }}><div className="hint" style={{ marginBottom: 2 }}>Daily focus score</div><Sparkline values={score} color="var(--accent)" height={54} /></div>
      </Card>

      <Card className="col-8 keep">
        <CardHead title="Across the day" sub="Total time by hour, all days" />
        <StackedBars series={hourSeries} every={3} height={200} />
        <div className="row wrap" style={{ marginTop: 12, gap: 8 }}>
          {p.best_hours.length > 0 && <><span className="hint">Sharpest</span>{p.best_hours.map((h) => <span key={h} className="chip good"><i />{hourLabel(h)}</span>)}</>}
          {p.worst_hours.length > 0 && <><span className="hint" style={{ marginLeft: 10 }}>Most distracted</span>{p.worst_hours.map((h) => <span key={h} className="chip warn"><i />{hourLabel(h)}</span>)}</>}
        </div>
      </Card>

      <Card className="col-4 keep">
        <CardHead title="Focus quality" />
        <div className="kv-list">
          <div><span>Typical focus stretch</span><b>{f.avg_longest_sec ? dur(f.avg_longest_sec) : "–"}</b></div>
          <div><span>Best stretch</span><b>{f.best_sec ? dur(f.best_sec) : "–"}</b></div>
          <div><span>Context switches / day</span><b>{f.switches_per_day || "–"}</b></div>
          <div><span>Focus-session streak</span><b>{f.session_streak} day{f.session_streak === 1 ? "" : "s"}</b></div>
          <div><span>Best streak</span><b>{f.session_streak_best} day{f.session_streak_best === 1 ? "" : "s"}</b></div>
        </div>
      </Card>

      <Card className="col-6 keep">
        <CardHead title="By weekday" sub="Average time and how it splits" />
        <div className="wkrows">
          {p.weekdays.map((w) => (
            <div key={w.label} className="wkrow" data-tip={w.days ? `<b>${w.label}</b><div>${dur(w.avg_seconds)} average</div><div>${w.productive_pct}% productive · ${w.distracting_pct}% distracting</div>` : undefined}>
              <span className="wk-l">{w.label}</span>
              <div className="wk-bar" style={{ width: `${Math.max(2, 100 * w.avg_seconds / maxWk)}%` }}>
                {w.days > 0 && <><i className="productive" style={{ flex: w.productive_pct }} /><i className="neutral" style={{ flex: 100 - w.productive_pct - w.distracting_pct }} /><i className="distracting" style={{ flex: w.distracting_pct }} /></>}
              </div>
              <span className="wk-v">{w.days ? dur(w.avg_seconds) : "–"}</span>
            </div>
          ))}
        </div>
      </Card>

      <Card className="col-6 keep">
        <CardHead title="What leads to distractions" sub={dd.runs ? `${dd.runs} drifts, about ${dur(dd.avg_run_sec)} each` : ""} />
        {dd.triggers.length ? <div className="trig">{dd.triggers.map((t) => { const max = dd.triggers[0].count; return (
          <div key={t.name} className="trig-row"><span className="grow ellipsis">After <b>{t.name}</b></span><div className="trig-bar"><i style={{ width: `${100 * t.count / max}%` }} /></div><span className="trig-n">{t.count}×</span></div>); })}</div>
          : <Empty title="No clear triggers" body="Good sign. Distractions don't follow a pattern yet." />}
      </Card>

      <Card className="col-12 keep">
        <CardHead title="Category trends" sub={`Compared with the ${p.days} days before`} />
        <div className="trends">{p.categories.map((x) => (
          <div key={x.name} className="trend"><i className={x.class} /><span className="grow ellipsis">{x.name}</span><b>{dur(x.seconds)}</b>
            {x.change_pct == null ? <em>new</em> : <em className={cx((x.class === "distracting" ? x.change_pct > 0 : x.class === "productive" && x.change_pct < 0) ? "bad" : (x.class === "distracting" ? x.change_pct < 0 : x.class === "productive") ? "good" : "")}>{x.change_pct > 0 ? <TrendingUp size={13} /> : <TrendingDown size={13} />}{Math.abs(x.change_pct)}%</em>}</div>))}</div>
      </Card>
    </>
  );
}

function AwayCard() {
  const { data: a } = useFetch("/idle?days=14", { silent: true });
  if (!a) return null;
  const maxH = Math.max(1, ...a.by_hour), maxD = Math.max(1, ...a.series.map((x) => x.sec));
  const tl = a.total_sec ? `${dur(a.total_sec)} over ${a.count} break${a.count === 1 ? "" : "s"}` : "Nothing yet";
  return (
    <Card className="col-12 keep away-card">
      <CardHead title="Breaks and away time" sub="When you stepped away from the keyboard, last 14 days"><Chip tone="info"><Moon size={13} />{tl}</Chip></CardHead>
      {a.count ? <div className="away-grid">
        <div className="away-stats">
          <div><span>Longest break</span><b>{dur(a.longest_sec)}</b></div>
          <div><span>Typical break</span><b>{dur(a.avg_sec)}</b></div>
          <div><span>Busiest away hour</span><b>{a.busiest_hour == null ? "–" : hourLabel(a.busiest_hour)}</b></div>
          <div><span>During focus</span><b>{a.during_focus}</b></div>
        </div>
        <div>
          <div className="away-label">By day</div>
          <div className="away-days">{a.series.map((x) => <div key={x.date} className="away-day" data-tip={`<b>${new Date(x.date + "T12:00").toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "short" })}</b><div>${x.sec ? dur(x.sec) + " away" : "No breaks"}</div>`}><i style={{ height: `${Math.max(x.sec ? 8 : 3, 100 * x.sec / maxD)}%` }} /><span>{new Date(x.date + "T12:00").toLocaleDateString(undefined, { weekday: "narrow" })}</span></div>)}</div>
        </div>
        <div>
          <div className="away-label">By hour of day</div>
          <div className="away-hours">{a.by_hour.map((v, h) => <div key={h} className="away-hr" data-tip={`<b>${hourLabel(h)}</b><div>${v ? dur(v) + " away in total" : "No breaks"}</div>`} style={{ "--a": (v / maxH).toFixed(2) }}>{h % 6 === 0 && <span>{hourLabel(h)}</span>}</div>)}</div>
        </div>
      </div> : <Empty icon={Moon} title="No breaks recorded yet" body="When you leave your keyboard for a few minutes, Peersive notes it here and pauses the clock." />}
    </Card>
  );
}

export default function Insights() {
  const [period, setPeriod] = useState("week");
  const ins = useFetch(`/insights?period=${period}`);
  const dash = useFetch(`/dashboard?period=${period}`);
  const ach = useFetch("/achievements");
  const i = ins.data, d = dash.data;
  const unlocked = ach.data?.achievements.filter((a) => a.unlocked).length || 0;
  return (
    <div className="page">
      <PageHead title="Insights" sub="Patterns, streaks and achievements.">
        <Seg label="Period" value={period} onChange={setPeriod} options={[["week", "Last 7 days"], ["month", "Last 30 days"]]} />
      </PageHead>
      <div className="grid">
        <WeeklyReview />
        <Patterns />
        <AwayCard />
        <Card className="col-12"><CardHead title="Trend"><Legend /></CardHead>
          {d && (d.totals.seconds ? <StackedBars series={d.series.map((s) => ({ ...s, tipLabel: s.key }))} every={period === "month" ? 4 : 1} height={220} /> : <Empty icon={BarChart3} title="No data yet" body="Trends appear after a day or two of tracking." />)}</Card>
        <div className="col-8 stack">
          {i?.insights.map((x, k) => <div key={k} className={`insight ${x.tone}`}><span className="ii"><Icon name={x.icon} /></span><div><h3>{x.title}</h3><p>{x.body}</p></div></div>)}
        </div>
        <div className="col-4 stack">
          {i && <Card><CardHead title="Streak" />
            <div className="row" style={{ gap: 16 }}><Ring value={Math.min(100, i.streak.current / 7 * 100)} size={84} stroke={9} fontSize={24} label={i.streak.current} />
              <div><div style={{ fontWeight: 620, fontSize: 16 }}>{i.streak.current} day{i.streak.current === 1 ? "" : "s"} under goal</div><div className="muted">Best: {i.streak.best} · Goal: {dur(i.streak.goal_minutes * 60)}/day</div></div></div></Card>}
          {d && <Card><CardHead title="Most used" />{d.top_sites.length + d.top_apps.length ? <RankList items={[...d.top_sites.slice(0, 3), ...d.top_apps.filter((a) => a.category !== "Web browser").slice(0, 3)].sort((a, b) => b.seconds - a.seconds)} max={5} /> : <Empty title="Nothing yet" />}</Card>}
        </div>
        <div className="col-6 keep"><RiskCard /></div>
        <div className="col-6 keep"><DayTypesCard /></div>
        <Card className="col-12"><CardHead title="Achievements" sub={ach.data ? `${unlocked} of ${ach.data.achievements.length} unlocked` : ""} />
          <div className="cards">{ach.data?.achievements.map((a) => (
            <div key={a.id || a.title} className={`badge ${a.unlocked ? "done" : "locked"}`}><span className="bi">{a.unlocked ? <Icon name={a.icon} size={20} /> : <Lock size={20} />}</span>
              <div className="grow"><b>{a.title}</b><div className="hint">{a.description}</div>{!a.unlocked && <div style={{ marginTop: 8 }}><Progress value={a.progress / a.goal * 100} /></div>}</div></div>))}</div></Card>
      </div>
    </div>
  );
}
