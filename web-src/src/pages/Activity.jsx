import { useState } from "react";
import { SmartCategoriesCard, UnusualDaysCard } from "../components/MlCards.jsx";
import { ChevronLeft, ChevronRight, Clock, FileDown, Plus, Search, Trash2 } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useDebounced, useFetch } from "../hooks.js";
import { Avatar, Btn, Card, CardHead, Chip, Empty, Field, Modal, PageHead } from "../components/ui.jsx";
import { Legend, RankList, Ribbon, SplitBar, StackedBars } from "../components/Charts.jsx";
import { addDays, dur, download, prettyDate, timeOfDay } from "../util.js";
import { ComboField, DateField, TimeField } from "../components/Pickers.jsx";

const LIMIT = 50;
const RANGES = [["Today", 0], ["7 days", 6], ["30 days", 29], ["90 days", 89]];
const hr12 = (h) => (h == null ? "–" : `${h % 12 || 12} ${h < 12 ? "AM" : "PM"}`);

function ScreenTime({ from, to, today, onRange, onPick }) {
  const st = useFetch(`/screentime?from=${from}&to=${to}`);
  const d = st.data;
  const span = Math.round((new Date(to) - new Date(from)) / 864e5);
  const prod = d && d.total ? Math.round((d.by_class.productive / d.total) * 100) : 0;
  const delta = d?.change_pct;
  return (
    <Card>
      <CardHead title="Screen time" sub={d ? `${d.from === d.to ? prettyDate(d.from) : `${prettyDate(d.from)} – ${prettyDate(d.to)}`}` : ""}>
        <div className="seg" role="group" aria-label="Range">{RANGES.map(([n, k]) => <button key={n} aria-pressed={span === k && to === today} onClick={() => onRange(addDays(today, -k), today)}>{n}</button>)}</div>
      </CardHead>
      {d && !d.total && <Empty icon={Clock} title="No screen time in this range" body="Pick a wider range, or load the sample data from Settings to look around." />}
      {d && d.total > 0 && <>
        <div className="st-stats">
          <div><span>Total</span><b>{dur(d.total)}</b>{delta != null && <small className={delta > 0 ? "up" : "down"}>{delta > 0 ? "▲" : "▼"} {Math.abs(delta)}% vs the {d.days === 1 ? "day" : `${d.days} days`} before</small>}</div>
          <div><span>Per active day</span><b>{dur(d.avg_active_day)}</b><small>{d.active_days} of {d.days} days tracked</small></div>
          <div><span>Productive share</span><b>{prod}%</b><small>{dur(d.by_class.productive)} of focused work</small></div>
          <div><span>Busiest hour</span><b>{hr12(d.peak_hour)}</b>{d.busiest_day && d.days > 1 && <small>Longest day: {d.busiest_day.tipLabel} · {dur(d.busiest_day.total)}</small>}</div>
        </div>
        <SplitBar t={d.by_class} />
        {d.days > 1 && <div style={{ marginTop: 18 }}><StackedBars series={d.series} every={d.days > 40 ? 10 : d.days > 14 ? 3 : 1} height={170} /></div>}
        <div className="grid gap-section" style={{ marginTop: 22 }}>
          <div className="col-6"><div className="st-h">Where the time went</div>
            <div className="st-cats">{d.categories.map((c) => (
              <button key={c.name} className="st-cat" onClick={() => onPick(c.name)} title={`Show ${c.name} sessions`}>
                <span className="ellipsis">{c.name}</span><span className="st-bar"><i style={{ width: `${Math.max(3, c.pct)}%`, background: `var(--${c.class})` }} /></span><b>{dur(c.seconds)}</b><em>{Math.round(c.pct)}%</em>
              </button>))}</div>
            {d.uncategorized_pct >= 5 && <div className="hint" style={{ marginTop: 10 }}>{Math.round(d.uncategorized_pct)}% is still uncategorized. Teach Peersive below under “Smart categories”, or from Settings.</div>}</div>
          <div className="col-6"><div className="st-h">Top apps and sites</div>
            <div className="st-top" onClick={(e) => { const row = e.target.closest(".rank-row"); if (!row) return; const i = [...row.parentElement.children].indexOf(row); if (d.top[i]) onPick(d.top[i].name); }} title="Click a row to show its sessions"><RankList items={d.top} max={8} /></div></div>
        </div>
      </>}
    </Card>
  );
}

function AddEntry({ day, onClose, onDone }) {
  const { categories, today, toast } = useApp();
  const [f, setF] = useState({ what: "", category: "", day, time: "09:00", minutes: 30 });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const save = async () => {
    const isSite = /^[a-z0-9-]+(\.[a-z0-9-]+)+$/i.test(f.what.trim());
    try {
      await api.post("/usage/manual", { app: isSite ? "" : f.what, website: isSite ? f.what : "", category: f.category, day: f.day, time: f.time, minutes: +f.minutes });
      toast({ tone: "good", title: "Entry added" }); onDone(); onClose();
    } catch {  }
  };
  return (
    <Modal onClose={onClose} label="Add an entry">
      <h2>Add an entry</h2><p className="ink2" style={{ marginTop: 6 }}>Log time Peersive couldn't see, like a meeting or reading on paper.</p>
      <div className="stack" style={{ marginTop: 16 }}>
        <Field label="App or website" htmlFor="m1"><input id="m1" className="input" placeholder="e.g. Team meeting, or youtube.com" value={f.what} onChange={set("what")} autoFocus /></Field>
        <Field label="Category (optional)" hint="Detected automatically when left empty." htmlFor="m2"><ComboField id="m2" value={f.category} onChange={(v) => setF({ ...f, category: v })} options={categories} placeholder="Detect automatically" /></Field>
        <div className="row">
          <Field label="Date" className="grow"><DateField value={f.day} max={today} onChange={(v) => setF({ ...f, day: v })} label="Date" /></Field>
          <Field label="Start" className="grow"><TimeField value={f.time} onChange={(v) => setF({ ...f, time: v })} label="Start" /></Field>
          <Field label="Minutes" className="grow"><input className="input" type="number" min="1" max="1440" value={f.minutes} onChange={set("minutes")} /></Field>
        </div>
      </div>
      <div className="actions"><Btn onClick={onClose}>Cancel</Btn><Btn variant="primary" onClick={save} disabled={!f.what.trim()}>Add entry</Btn></div>
    </Modal>
  );
}

export default function Activity() {
  const { today, confirm, toast } = useApp();
  const [day, setDay] = useState(today);
  const [from, setFrom] = useState(addDays(today, -6));
  const [to, setTo] = useState(today);
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [adding, setAdding] = useState(false);
  const dq = useDebounced(q, 250);
  const tl = useFetch(`/timeline?date=${day}`);
  const rows = useFetch(`/usage?from=${from}&to=${to}&q=${encodeURIComponent(dq)}&limit=${LIMIT}&offset=${offset}`);
  const reloadAll = () => { tl.reload(); rows.reload(); };
  const r = rows.data;
  const t = tl.data;
  const now = new Date();

  const del = async (id) => {
    if (await confirm({ title: "Delete this entry?", body: "It's removed from your totals and charts.", confirm: "Delete", danger: true })) {
      await api.del(`/usage/${id}`); toast({ tone: "good", title: "Entry deleted" }); reloadAll();
    }
  };
  return (
    <div className="page">
      <PageHead title="Activity" sub="Every session, searchable and editable.">
        <Btn onClick={() => download(`/api/export.csv?from=${from}&to=${to}`)}><FileDown size={16} />Export CSV</Btn>
        <Btn variant="primary" onClick={() => setAdding(true)}><Plus size={16} />Add entry</Btn>
      </PageHead>

      <ScreenTime from={from} to={to} today={today} onRange={(f, t2) => { setFrom(f); setTo(t2); setOffset(0); }} onPick={(name) => { setQ(name); setOffset(0); setTimeout(() => document.getElementById("act-log")?.scrollIntoView({ behavior: "smooth", block: "start" }), 50); }} />

      <Card>
        <CardHead title={prettyDate(day)} sub={t ? `${dur(Object.values(t.by_class).reduce((a, b) => a + b, 0))} tracked` : ""}>
          <Legend /><span className="legend-idle"><i />Away</span>
          <Btn icon size="sm" aria-label="Previous day" onClick={() => setDay(addDays(day, -1))}><ChevronLeft size={16} /></Btn>
          <DateField long value={day} max={today} onChange={setDay} style={{ width: 190, height: 30 }} label="Day" />
          <Btn icon size="sm" aria-label="Next day" disabled={day >= today} onClick={() => setDay(addDays(day, 1))}><ChevronRight size={16} /></Btn>
        </CardHead>
        {t && (t.segments.length ? <Ribbon idle={t.idle || []} segments={t.segments} nowSec={day === today ? now.getHours() * 3600 + now.getMinutes() * 60 : null} />
          : <Empty icon={Clock} title="No activity on this day" body="Pick another day, or add an entry manually." />)}
      </Card>

      <Card flush className="gap-section" id="act-log">
        <div className="row wrap" style={{ padding: "18px 20px", borderBottom: "1px solid var(--line)", alignItems: "flex-end" }}>
          <Field label="From" style={{ width: 150 }}><DateField value={from} max={to} onChange={(v) => { setFrom(v || from); setOffset(0); }} label="From" /></Field>
          <Field label="To" style={{ width: 150 }}><DateField value={to} max={today} onChange={(v) => { setTo(v || to); setOffset(0); }} label="To" /></Field>
          <Field label="Search" className="grow" style={{ minWidth: 200 }}><div style={{ position: "relative" }}><Search size={15} style={{ position: "absolute", left: 12, top: 12, color: "var(--ink-3)" }} /><input className="input" type="search" style={{ paddingLeft: 34 }} placeholder="App, website, category or window title" value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} /></div></Field>
          <div className="muted right" style={{ paddingBottom: 9 }}>{r ? `${r.total} sessions · ${dur(r.seconds)}` : ""}</div>
        </div>
        <div style={{ overflowX: "auto" }}>
          <table className="table">
            <thead><tr><th>Start</th><th>App or site</th><th className="hide-sm">Category</th><th className="hide-sm">Window</th><th className="r">Time</th><th style={{ width: 50 }} /></tr></thead>
            <tbody>
              {r?.rows.map((x) => (
                <tr key={x.id}>
                  <td><b style={{ fontWeight: 580 }}>{timeOfDay(+x.ts.slice(11, 13) * 3600 + +x.ts.slice(14, 16) * 60)}</b><div className="hint">{x.ts.slice(0, 10)}</div></td>
                  <td><div className="row"><Avatar name={x.website || x.app_display} size="sm" /><div className="grow"><div className="ellipsis" style={{ fontWeight: 550 }}>{x.website || x.app_display}{x.device && <Chip className="dev-chip" title={`Reported by ${x.device}`}>{x.device}</Chip>}</div>{x.website && <div className="hint">{x.app_display}</div>}</div></div></td>
                  <td className="hide-sm"><Chip tone={x.class}><i />{x.class[0].toUpperCase() + x.class.slice(1)}</Chip> <span className="muted">{x.category}</span></td>
                  <td className="hide-sm muted" style={{ maxWidth: 300 }}><div className="ellipsis">{x.activity}</div></td>
                  <td className="r" style={{ fontWeight: 600 }}>{dur(x.duration_sec)}</td>
                  <td className="r"><Btn variant="quiet" icon size="sm" aria-label="Delete this entry" onClick={() => del(x.id)}><Trash2 size={16} /></Btn></td>
                </tr>
              ))}
              {r && !r.rows.length && <tr><td colSpan={6}><Empty icon={Search} title="No sessions match" body="Try a wider date range or a different search." /></td></tr>}
            </tbody>
          </table>
        </div>
        <div className="row" style={{ padding: "12px 20px", borderTop: "1px solid var(--line)" }}>
          <Btn size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - LIMIT))}>Newer</Btn>
          <Btn size="sm" disabled={!r || offset + LIMIT >= r.total} onClick={() => setOffset(offset + LIMIT)}>Older</Btn>
          <span className="muted">{r?.total ? `${offset + 1}–${Math.min(offset + LIMIT, r.total)} of ${r.total}` : ""}</span>
        </div>
      </Card>
      <div className="grid gap-section"><div className="col-6"><UnusualDaysCard /></div><div className="col-6"><SmartCategoriesCard /></div></div>
      {adding && <AddEntry day={day} onClose={() => setAdding(false)} onDone={reloadAll} />}
    </div>
  );
}
