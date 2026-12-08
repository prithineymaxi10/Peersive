import { useState } from "react";
import { ChevronLeft, ChevronRight, FileDown, FileText } from "lucide-react";
import { useFetch } from "../hooks.js";
import { Btn, Card, CardHead, Chip, Seg, Skeleton } from "./ui.jsx";
import { DateField } from "./Pickers.jsx";
import { addDays, download, dur, todayISO } from "../util.js";

const STEP = { daily: 1, weekly: 7, monthly: 30 };

export function ReportsCard({ className }) {
  const [kind, setKind] = useState("weekly");
  const [day, setDay] = useState(todayISO());
  const { data: r, loading, error } = useFetch(`/reports/preview?kind=${kind}&date=${day}`, { silent: true });
  const step = (n) => { const next = addDays(day, n * STEP[kind]); setDay(next > todayISO() ? todayISO() : next); };
  const t = r?.totals;
  return (
    <Card className={className}>
      <CardHead title="Reports" sub="A PDF you can keep, print or send"><Chip><FileText size={12} />PDF</Chip></CardHead>
      <div className="rp-controls">
        <Seg label="Report type" value={kind} onChange={setKind} options={[["daily", "Daily"], ["weekly", "Weekly"], ["monthly", "Monthly"]]} />
        <div className="rp-date">
          <Btn icon variant="quiet" size="sm" aria-label="Earlier" onClick={() => step(-1)}><ChevronLeft size={16} /></Btn>
          <DateField value={day} max={todayISO()} onChange={setDay} label="Report date" />
          <Btn icon variant="quiet" size="sm" aria-label="Later" disabled={day >= todayISO()} onClick={() => step(1)}><ChevronRight size={16} /></Btn>
        </div>
      </div>
      {loading && !r ? <Skeleton h={110} /> : error ? <p className="muted">The report could not be prepared.</p> : r && (
        <div className="rp-body">
          <div className="rp-head"><b>{r.title}</b><span>{r.label}{r.partial ? " (so far)" : ""}</span></div>
          {t.seconds > 0 ? (
            <div className="rp-tiles">
              <div><small>Screen time</small><b>{dur(t.seconds)}</b></div>
              <div><small>Productive</small><b>{dur(t.productive)}</b></div>
              <div><small>Distracting</small><b>{dur(t.distracting)}</b></div>
              <div><small>Focus score</small><b>{r.score ? r.score.value : "–"}</b></div>
            </div>
          ) : <p className="muted">Nothing was tracked in this period, so the report will be mostly empty.</p>}
          <ul className="rp-hl">{r.highlights.slice(0, 3).map((h, i) => <li key={i}>{h}</li>)}</ul>
        </div>
      )}
      <div className="row wrap" style={{ gap: 10, marginTop: 12, justifyContent: "space-between" }}>
        <span className="hint">Includes charts, top apps and sites, and your wellbeing. The file is not encrypted.</span>
        <Btn variant="primary" onClick={() => download(`/api/reports/${kind}.pdf?date=${day}`)}><FileDown size={16} />Download PDF</Btn>
      </div>
    </Card>
  );
}
