import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeftRight, CalendarRange, ChevronLeft, ChevronRight, History, Info, TrendingDown, TrendingUp, Minus } from "lucide-react";
import { useFetch, useLocal } from "../hooks.js";
import { Btn, Card, CardHead, Chip, PageHead, Seg, Skeleton } from "../components/ui.jsx";
import { Dropdown } from "../components/Combo.jsx";
import { DateField } from "../components/Pickers.jsx";
import { ReportsCard } from "../components/Reports.jsx";
import { addDays, cx, dur, liters, shortDate, todayISO } from "../util.js";

const METRIC_OPTS = [["screen", "Screen time"], ["productive", "Productive time"], ["distracting", "Distracting time"], ["focus", "Focus sessions"], ["score", "Focus score"], ["water", "Water"], ["blocks", "Blocked attempts"], ["wellbeing", "Wellbeing score"]];
const METRIC_COLOR = { screen: "var(--accent)", productive: "var(--productive)", distracting: "var(--distracting)", focus: "var(--accent-2)", score: "var(--accent)", water: "var(--water)", blocks: "var(--distracting)", wellbeing: "var(--accent-2)" };
const fmtVal = (unit, v) => (v == null ? "–" : unit === "h" ? `${(+v).toFixed(1)} h` : unit === "min" ? `${Math.round(v)} min` : unit === "ml" ? liters(Math.round(v)) : unit === "pts" ? String(Math.round(v)) : String(Math.round(v)));
const dayName = (iso) => new Date(iso + "T12:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });

function Delta({ a, b, lowerBetter, fmt, flat = 0.05 }) {
  if (b == null || a == null) return null;
  const d = a - b, rel = b ? Math.abs(d) / Math.abs(b) : (d ? 1 : 0);
  if (rel < flat && Math.abs(d) < 1) return <span className="tm-delta flat"><Minus size={12} />same</span>;
  const good = lowerBetter == null ? null : (d < 0) === lowerBetter;
  const I = d > 0 ? TrendingUp : TrendingDown;
  return <span className={cx("tm-delta", good == null ? "flat" : good ? "good" : "bad")}><I size={12} />{fmt(Math.abs(d))} {d > 0 ? "more" : "less"}</span>;
}

function Tile({ label, a, b, fmt, lowerBetter, nameB }) {
  return (
    <div className="tm-tile">
      <small>{label}</small>
      <b>{fmt(a)}</b>
      <div className="tm-sub"><span>{nameB}: {fmt(b)}</span></div>
      <Delta a={a} b={b} lowerBetter={lowerBetter} fmt={fmt} />
    </div>
  );
}

function Curve({ a, b, live, hourNow }) {
  const W = 640, H = 210, L = 38, R = 10, T = 12, B = 24;
  const A = a.cumulative_min.map((v, h) => (live && h > hourNow ? null : v));
  const top = Math.max(60, ...a.cumulative_min, ...b.cumulative_min), niceTop = Math.ceil(top / 60) * 60;
  const x = (h) => L + (h / 23) * (W - L - R), y = (m) => T + (1 - m / niceTop) * (H - T - B);
  const path = (arr) => arr.map((v, h) => (v == null ? "" : `${arr.slice(0, h).some((q) => q != null) ? "L" : "M"}${x(h).toFixed(1)},${y(v).toFixed(1)}`)).join(" ");
  const area = A.filter((v) => v != null);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="tm-curve" role="img" aria-label="Cumulative screen time through the day, both days">
      {[0, 1, 2, 3, 4].map((i) => { const m = (niceTop / 4) * i; return <g key={i}><line x1={L} x2={W - R} y1={y(m)} y2={y(m)} stroke="var(--line)" strokeDasharray={i ? "3 4" : ""} /><text x={L - 6} y={y(m) + 3.5} textAnchor="end" className="tm-ax">{Math.round(m / 6) / 10}h</text></g>; })}
      {[0, 6, 12, 18, 23].map((h) => <text key={h} x={x(h)} y={H - 6} textAnchor="middle" className="tm-ax">{h === 0 ? "12a" : h === 12 ? "12p" : h < 12 ? `${h}a` : `${h - 12}p`}</text>)}
      {area.length > 1 && <path d={`${path(A)} L${x(area.length - 1)},${y(0)} L${x(0)},${y(0)} Z`} fill="var(--accent)" opacity=".10" />}
      <path d={path(b.cumulative_min)} fill="none" stroke="var(--ink-3)" strokeWidth="2" strokeDasharray="5 4" strokeLinecap="round" />
      <path d={path(A)} fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
      {live && <line x1={x(hourNow)} x2={x(hourNow)} y1={T} y2={H - B} stroke="var(--accent)" strokeOpacity=".35" strokeDasharray="2 3" />}
      {a.cumulative_min.map((_, h) => <rect key={h} x={x(h) - (W - L - R) / 46} y={T} width={(W - L - R) / 23} height={H - T - B} fill="transparent" data-tip={`<b>By ${h + 1 > 12 ? h + 1 - 12 : h + 1}${h + 1 >= 12 && h + 1 < 24 ? " pm" : " am"}</b><div>${A[h] == null ? "…" : dur(A[h] * 60)} on ${a.date.slice(5)}</div><div>${dur(b.cumulative_min[h] * 60)} on ${b.date.slice(5)}</div>`} />)}
    </svg>
  );
}

function CatRows({ rows, nameA, nameB }) {
  const top = Math.max(1, ...rows.flatMap((r) => [r.a, r.b]));
  return (
    <div className="tm-cats">
      {rows.slice(0, 8).map((r) => (
        <div key={r.name} className="tm-cat">
          <div className="tm-cat-name"><i className={cx("dot", r.class)} /><b>{r.name}</b>
            <Delta a={r.a} b={r.b} lowerBetter={r.class === "distracting" ? true : r.class === "productive" ? false : null} fmt={(v) => dur(v)} flat={0.12} /></div>
          <div className="tm-cat-bars">
            <div><i style={{ width: `${(r.a / top) * 100}%` }} className={r.class} /><em>{dur(r.a)}</em></div>
            <div className="b"><i style={{ width: `${(r.b / top) * 100}%` }} className={r.class} /><em>{dur(r.b)}</em></div>
          </div>
        </div>
      ))}
      <div className="hc-legend"><span><i className="sw" style={{ background: "var(--ink-2)" }} />{nameA}</span><span><i className="sw" style={{ background: "var(--ink-3)", opacity: .45 }} />{nameB}</span></div>
    </div>
  );
}

function Compare({ a, b, setA, setB }) {
  const { data: c, loading } = useFetch(`/timemachine/compare?a=${a}&b=${b}`, { silent: true, interval: a === todayISO() ? 60000 : 0 });
  const nameA = a === todayISO() ? "Today" : dayName(a), nameB = b === addDays(todayISO(), -1) ? "Yesterday" : dayName(b);
  const presets = [["Today vs yesterday", todayISO(), addDays(todayISO(), -1)], ["Today vs last week", todayISO(), addDays(todayISO(), -7)], ["Yesterday vs day before", addDays(todayISO(), -1), addDays(todayISO(), -2)]];
  const active = presets.findIndex(([, x, y]) => x === a && y === b);
  return (
    <div className="grid">
      <Card className="col-12 tm-controls">
        <div className="row wrap" style={{ gap: 8 }}>
          {presets.map(([l, x, y], i) => <button key={l} className={cx("tm-pre", active === i && "on")} onClick={() => { setA(x); setB(y); }}>{l}</button>)}
        </div>
        <div className="row wrap" style={{ gap: 10, marginTop: 12, alignItems: "center" }}>
          <div className="tm-df"><DateField value={a} max={todayISO()} onChange={setA} label="First day" long /></div>
          <Btn icon variant="quiet" aria-label="Swap the two days" onClick={() => { setA(b); setB(a); }}><ArrowLeftRight size={16} /></Btn>
          <span className="muted">compared with</span>
          <div className="tm-df"><DateField value={b} max={todayISO()} onChange={setB} label="Second day" long /></div>
        </div>
      </Card>
      {!c ? <div className="col-12"><Skeleton h={320} /></div> : (
        <>
          <div className={cx("col-12 tm-verdict", c.verdict.tone)} role="status">
            <History size={22} /><div><b>{c.verdict.title}</b><span>{c.verdict.detail}</span></div>
          </div>
          {c.same_time && <Card className="col-12 tm-same"><Info size={16} /><span>Today is not over yet. Up to <b>{c.same_time.at}</b> you have <b>{dur(c.same_time.a_seconds)}</b> on screen; at the same time on {nameB} it was <b>{dur(c.same_time.b_seconds)}</b>. The tiles below compare the full days.</span></Card>}
          <Card className="col-12">
            <div className="tm-tiles">
              <Tile label="Screen time" a={c.a.stats.seconds} b={c.b.stats.seconds} fmt={(v) => dur(v)} lowerBetter nameB={nameB} />
              <Tile label="Productive" a={c.a.stats.productive} b={c.b.stats.productive} fmt={(v) => dur(v)} lowerBetter={false} nameB={nameB} />
              <Tile label="Distracting" a={c.a.stats.distracting} b={c.b.stats.distracting} fmt={(v) => dur(v)} lowerBetter nameB={nameB} />
              <Tile label="Focus score" a={c.a.stats.score ?? 0} b={c.b.stats.score ?? 0} fmt={(v) => String(Math.round(v))} lowerBetter={false} nameB={nameB} />
              <Tile label="Focus sessions" a={c.a.stats.focus_min * 60} b={c.b.stats.focus_min * 60} fmt={(v) => dur(v)} lowerBetter={false} nameB={nameB} />
              <Tile label="Water" a={c.a.stats.water_ml} b={c.b.stats.water_ml} fmt={(v) => liters(Math.round(v))} lowerBetter={false} nameB={nameB} />
            </div>
          </Card>
          <Card className="col-7 keep">
            <CardHead title="Through the day" sub="Screen time added up hour by hour">
              <span className="tm-key"><i className="a" />{nameA}</span><span className="tm-key"><i className="b" />{nameB}</span>
            </CardHead>
            <Curve a={c.a} b={c.b} live={c.live} hourNow={c.hour_now} />
          </Card>
          <Card className="col-5 keep">
            <CardHead title="What changed" />
            {c.highlights.length ? <ul className="tm-hl">{c.highlights.map((h, i) => <li key={i} className={h.tone}><i />{h.text}</li>)}</ul> : <p className="muted">The two days look very alike.</p>}
            <div className="tm-facts">
              <div><small>First activity</small><b>{c.a.stats.first || "–"}</b><em>{c.b.stats.first || "–"}</em></div>
              <div><small>Last activity</small><b>{c.a.stats.last || "–"}</b><em>{c.b.stats.last || "–"}</em></div>
              <div><small>App switches</small><b>{c.a.stats.switches}</b><em>{c.b.stats.switches}</em></div>
              <div><small>Blocked attempts</small><b>{c.a.stats.blocks}</b><em>{c.b.stats.blocks}</em></div>
              <div><small>Wellbeing score</small><b>{c.a.stats.wellbeing ?? "–"}</b><em>{c.b.stats.wellbeing ?? "–"}</em></div>
            </div>
            <div className="hint" style={{ marginTop: 6 }}>Bold is {nameA}, grey is {nameB}.</div>
          </Card>
          <Card className="col-7 keep"><CardHead title="Where the time went" sub="By category" /><CatRows rows={c.categories} nameA={nameA} nameB={nameB} /></Card>
          <Card className="col-5 keep">
            <CardHead title="Apps and sites" />
            {[["Apps", c.apps], ["Sites", c.sites]].map(([t, rows]) => (
              <div key={t} className="tm-list"><h3>{t}</h3>
                {rows.slice(0, 5).map((r) => <div className="tm-li" key={r.name}><i className={cx("dot", r.class)} /><span className="grow ellipsis">{r.name}</span><b>{dur(r.a)}</b><em>{dur(r.b)}</em></div>)}
                {!rows.length && <div className="hint">Nothing recorded.</div>}
              </div>
            ))}
          </Card>
        </>
      )}
    </div>
  );
}

function YearGrid({ data, onPick, picked }) {
  const ref = useRef(null);
  const first = new Date(data.days[0].date + "T12:00"), lead = (first.getDay() + 6) % 7;
  const cells = [...Array(lead).fill(null), ...data.days];
  const weeks = Math.ceil(cells.length / 7);
  useEffect(() => { if (ref.current) ref.current.scrollLeft = ref.current.scrollWidth; }, [data.from, data.to]);
  const months = [];
  cells.forEach((c, i) => { if (c && c.date.slice(8) <= "07" && Math.floor(i / 7) !== months.at(-1)?.w && (c.date.slice(8) === "01" || (i < 7))) months.push({ w: Math.floor(i / 7), name: new Date(c.date + "T12:00").toLocaleDateString(undefined, { month: "short" }) }); });
  return (
    <div className="hm-scroll" ref={ref} style={{ "--hm": METRIC_COLOR[data.metric] }}>
      <div className="hm-wrap">
        <div className="hm-months" style={{ gridTemplateColumns: `repeat(${weeks}, var(--cs))` }}>{months.map((m) => <span key={m.w} style={{ gridColumn: m.w + 1 }}>{m.name}</span>)}</div>
        <div className="hm-body">
          <div className="hm-dow"><span>Mon</span><span /><span>Wed</span><span /><span>Fri</span><span /><span /></div>
          <div className="hm-grid" style={{ gridTemplateColumns: `repeat(${weeks}, var(--cs))` }} role="grid" aria-label={`${data.label} by day`}>
            {cells.map((c, i) => c ? (
              <button key={c.date} className={cx("hm-cell", `l${c.level}`, picked === c.date && "pick")} onClick={() => onPick(c.date)} aria-label={`${dayName(c.date)}: ${fmtVal(data.unit, c.value)}`}
                data-tip={`<b>${dayName(c.date)}</b><div>${c.value == null ? "Nothing recorded" : fmtVal(data.unit, c.value)}</div>`} />
            ) : <i key={`e${i}`} className="hm-cell empty" />)}
          </div>
        </div>
      </div>
    </div>
  );
}

function MonthCal({ data, month, setMonth, onPick, picked }) {
  const byDate = useMemo(() => Object.fromEntries(data.days.map((d) => [d.date, d])), [data]);
  const [y, m] = month.split("-").map(Number);
  const first = new Date(y, m - 1, 1), lead = (first.getDay() + 6) % 7, len = new Date(y, m, 0).getDate();
  const cells = [...Array(lead).fill(null), ...Array.from({ length: len }, (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`)];
  const prev = new Date(y, m - 2, 1), next = new Date(y, m, 1);
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
  const nowM = todayISO().slice(0, 7);
  return (
    <div style={{ "--hm": METRIC_COLOR[data.metric] }}>
      <div className="mc-head">
        <Btn icon variant="quiet" size="sm" aria-label="Previous month" onClick={() => setMonth(iso(prev))}><ChevronLeft size={16} /></Btn>
        <b>{first.toLocaleDateString(undefined, { month: "long", year: "numeric" })}</b>
        <Btn icon variant="quiet" size="sm" aria-label="Next month" disabled={month >= nowM} onClick={() => setMonth(iso(next))}><ChevronRight size={16} /></Btn>
      </div>
      <div className="mc-grid">
        {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => <span key={d} className="mc-dow">{d}</span>)}
        {cells.map((d, i) => { if (!d) return <i key={`e${i}`} />; const c = byDate[d]; const future = d > todayISO(); return (
          <button key={d} disabled={future} className={cx("mc-day", c ? `l${c.level}` : "l0", picked === d && "pick", d === todayISO() && "today")} onClick={() => onPick(d)}>
            <span>{+d.slice(8)}</span><em>{c && c.value != null ? fmtVal(data.unit, c.value).replace(" min", "m").replace(" h", "h") : ""}</em>
          </button>
        ); })}
      </div>
    </div>
  );
}

function Calendar({ onCompare }) {
  const [metric, setMetric] = useLocal("peersive-tm-metric", "screen");
  const [range, setRange] = useLocal("peersive-tm-range", "365");
  const [view, setView] = useLocal("peersive-tm-view", "year");
  const [month, setMonth] = useState(todayISO().slice(0, 7));
  const [picked, setPicked] = useState(null);
  const to = todayISO();
  const from = view === "month" ? `${addDays(`${month}-01`, -1).slice(0, 7)}-01` : addDays(to, -(+range - 1));
  const monthEnd = view === "month" ? (month === to.slice(0, 7) ? to : addDays(`${new Date(+month.slice(0, 4), +month.slice(5), 1).getFullYear()}-${String(new Date(+month.slice(0, 4), +month.slice(5), 1).getMonth() + 1).padStart(2, "0")}-01`, -1)) : to;
  const { data } = useFetch(`/timemachine/heatmap?metric=${metric}&from=${from}&to=${monthEnd}`, { silent: true });
  const stat = data?.days.find((d) => d.date === picked);
  const name = METRIC_OPTS.find(([k]) => k === metric)?.[1];
  const wd = data?.weekday_avg || [];
  const wdTop = Math.max(...wd.filter((v) => v != null), 0.0001);
  return (
    <div className="grid">
      <Card className="col-12">
        <div className="row wrap" style={{ gap: 12, alignItems: "center", justifyContent: "space-between" }}>
          <div className="row wrap" style={{ gap: 10 }}>
            <Dropdown label="What to show" value={metric} onChange={setMetric} options={METRIC_OPTS.map(([k, l]) => ({ value: k, label: l }))} style={{ minWidth: 190 }} />
            <Seg label="View" value={view} onChange={setView} options={[["year", "Year"], ["month", "Month"]]} />
            {view === "year" && <Seg label="Range" value={range} onChange={setRange} options={[["90", "3 months"], ["180", "6 months"], ["365", "12 months"]]} />}
          </div>
          {data && <div className="hm-legend" style={{ "--hm": METRIC_COLOR[metric] }}><span>{data.better === "lower" ? "Less" : "Less"}</span>{[0, 1, 2, 3, 4].map((l) => <i key={l} className={`hm-cell l${l}`} />)}<span>More</span></div>}
        </div>
      </Card>
      <Card className="col-12 keep">
        <CardHead title={name} sub={data ? (view === "year" ? `${data.tracked_days} days with data` : `${new Date(month + "-01T12:00").toLocaleDateString(undefined, { month: "long" })}`) : ""} />
        {!data ? <Skeleton h={180} /> : data.tracked_days === 0 ? <p className="muted" style={{ padding: "18px 0" }}>Nothing recorded in this range yet.</p> : view === "year" ? <YearGrid data={data} onPick={setPicked} picked={picked} /> : <MonthCal data={data} month={month} setMonth={setMonth} onPick={setPicked} picked={picked} />}
        {picked && (
          <div className="hm-pick" role="status">
            <div><b>{dayName(picked)}</b><span>{stat && stat.value != null ? `${name}: ${fmtVal(data.unit, stat.value)}` : "Nothing recorded this day"}</span></div>
            <div className="row" style={{ gap: 8 }}>
              <Btn size="sm" variant="primary" onClick={() => onCompare(picked, addDays(picked, -1))}>Compare with the day before</Btn>
              {picked !== to && <Btn size="sm" onClick={() => onCompare(to, picked)}>Compare with today</Btn>}
            </div>
          </div>
        )}
      </Card>
      {data && data.tracked_days > 0 && (
        <>
          <Card className="col-7 keep">
            <CardHead title="At a glance" />
            <div className="tm-facts3">
              <div><small>Average</small><b>{fmtVal(data.unit, data.avg)}</b></div>
              <div><small>{data.better === "lower" ? "Lightest day" : "Best day"}</small><b>{data.best ? fmtVal(data.unit, data.best.value) : "–"}</b><em>{data.best ? shortDate(data.best.date) : ""}</em></div>
              <div><small>{data.better === "lower" ? "Heaviest day" : "Toughest day"}</small><b>{data.worst ? fmtVal(data.unit, data.worst.value) : "–"}</b><em>{data.worst ? shortDate(data.worst.date) : ""}</em></div>
            </div>
          </Card>
          <Card className="col-5 keep">
            <CardHead title="By weekday" sub="Average" />
            <div className="wd-bars" role="img" aria-label="Average by weekday">
              {wd.map((v, i) => <div key={i} className="wd-col" data-tip={v == null ? undefined : `<b>${["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][i]}</b><div>${fmtVal(data.unit, v)}</div>`}><i style={{ height: v == null ? 0 : `${Math.max(4, (v / wdTop) * 100)}%`, background: METRIC_COLOR[metric] }} /><small>{["M", "T", "W", "T", "F", "S", "S"][i]}</small></div>)}
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

export default function TimeMachine() {
  const [tab, setTab] = useLocal("peersive-tm-tab", "compare");
  const [a, setA] = useState(todayISO()), [b, setB] = useState(addDays(todayISO(), -1));
  return (
    <div className="page">
      <PageHead title="Time Machine" sub="Put any two days side by side, or look back over every day you have tracked.">
        <Seg label="View" value={tab} onChange={setTab} options={[["compare", "Compare days"], ["calendar", "Calendar"]]} />
      </PageHead>
      {tab === "compare" ? <Compare a={a} b={b} setA={setA} setB={setB} /> : <Calendar onCompare={(x, y) => { setA(x); setB(y); setTab("compare"); }} />}
      <div className="grid" style={{ marginTop: 18 }}><ReportsCard className="col-12" /></div>
    </div>
  );
}
