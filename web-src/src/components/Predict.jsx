import { useState } from "react";
import { Link } from "react-router-dom";
import { BrainCircuit, Info, Loader2 } from "lucide-react";
import { useFetch } from "../hooks.js";
import { Card, Chip, Progress } from "./ui.jsx";
import { cx } from "../util.js";

export function useMl(name, query = "", opts = {}) {
  const r = useFetch(`/ml/${name}${query}`, { interval: 60000, silent: true, ...opts });
  return { ...r, ml: r.data, d: r.data?.data || null };
}

const pct = (x) => `${Math.round(Math.abs(x) * 100)}%`;
const METRIC_LABEL = {
  mae: "Typical error", baseline_mae: "Typical error, baseline", model_mae: "Typical error, boosting", auc: "AUC", baseline_auc: "AUC, baseline", brier: "Brier score", baseline_brier: "Brier, baseline",
  accuracy: "Accuracy", baseline_accuracy: "Accuracy, baseline", top1: "Top-1 accuracy", baseline_top1: "Top-1, baseline", top3: "Top-3 accuracy", baseline_top3: "Top-3, baseline",
  silhouette: "Cluster separation", k: "Groups found", caught_injected: "Odd days caught in self-test", false_alarm_rate: "Real days flagged", tag_precision: "Tag precision", baseline_tag_precision: "Tag precision, baseline",
  mood_mae: "Mood error (1-5)", mood_baseline_mae: "Mood error, baseline", test_days: "Days tested", test_sessions: "Sessions tested", test_switches: "Switches tested", finish_rate: "Overall finish rate",
  pretrained_holdout_accuracy: "Public test accuracy (positive vs negative)", pretrained_diary_accuracy: "Diary-line accuracy (3 classes)", rated_pages: "Pages with your mood", mood_correlation: "Score vs your mood",
  hazard_auc: "Drink-timing AUC", classes: "Categories", targets: "Limits modelled", modelled: "Limits with a model", base_rate: "Base rate",
};
const fmt = (k, v) => (typeof v !== "number" ? String(v) : /accuracy|top|rate|precision|caught|alarm/.test(k) ? pct(v) : Number.isInteger(v) ? String(v) : v >= 100 ? String(Math.round(v)) : v.toFixed(2));

export function Verdict({ ml }) {
  if (!ml || !["ready", "weak"].includes(ml.status)) return null;
  const base = ml.metrics?.baseline;
  const imp = ml.metrics?.improvement;
  if (ml.verdict === "better") return <Chip tone="good" data-testid="verdict">Beats {base || "a simple guess"} by {pct(imp)}</Chip>;
  if (ml.verdict === "similar") return <Chip data-testid="verdict">About as good as {base || "a simple guess"}</Chip>;
  if (ml.verdict === "worse") return <Chip tone="warn" data-testid="verdict">Not better than {base || "a simple guess"} yet</Chip>;
  return <Chip data-testid="verdict">Self-checked</Chip>;
}

function Details({ ml }) {
  const m = ml.metrics || {};
  const keys = Object.keys(m).filter((k) => !["improvement", "baseline", "method"].includes(k) && m[k] != null && METRIC_LABEL[k]);
  return (
    <div className="ml-details">
      <div><b>{ml.algorithm}</b>. Trained on {ml.n} {ml.unit}{ml.trained_at ? `, ${new Date(ml.trained_at).toLocaleString(undefined, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}` : ""}. Learns from {ml.trained_on || "your data"}. Runs on this computer only.</div>
      {m.method && <div>Method in use: {m.method}.</div>}
      {ml.note && <div>{ml.note}</div>}
      {!!keys.length && <dl>{keys.map((k) => <div key={k}><dt>{METRIC_LABEL[k]}</dt><dd>{fmt(k, m[k])}</dd></div>)}</dl>}
    </div>
  );
}

export function MlCard({ ml, loading, title, className, children, sub, actions, id }) {
  const [open, setOpen] = useState(false);
  const st = ml?.status;
  const live = st === "ready" || st === "weak";
  return (
    <Card className={cx("ml-card", className)} data-ml={ml?.name} data-status={st || "loading"} id={id}>
      <div className="ml-head">
        <span className="ml-ico"><BrainCircuit size={16} /></span>
        <div className="grow"><h2>{title}</h2>{sub && <span className="sub">{sub}</span>}</div>
        {live && <Verdict ml={ml} />}
        {actions}
        {ml && <button className="btn quiet icon sm" aria-label={`How ${title} works`} aria-expanded={open} onClick={() => setOpen((o) => !o)}><Info size={15} /></button>}
      </div>
      {open && ml && <Details ml={ml} />}
      {loading && !ml && <div className="ml-state"><Loader2 size={16} className="spin" /> Looking at your history…</div>}
      {st === "learning" && (
        <div className="ml-state learning">
          <div><b>Still learning.</b> {ml.n} of {ml.needed} {ml.unit} so far. {ml.question}</div>
          <Progress value={ml.needed ? (100 * ml.n) / ml.needed : 0} />
          <div className="hint">The prediction appears on its own once there is enough to learn from.</div>
        </div>
      )}
      {st === "off" && <div className="ml-state">Predictions are switched off. Turn them on in <Link to="/settings">Settings</Link>.</div>}
      {st === "unavailable" && <div className="ml-state">{ml.note}</div>}
      {st === "error" && <div className="ml-state bad">This model hit a problem and was skipped: {ml.note}</div>}
      {live && ml.data && (
        <>
          {st === "weak" && <div className="ml-warn">This model is not beating {ml.metrics?.baseline || "a simple guess"} on days it has not seen, so treat what follows as a rough hint.</div>}
          {children(ml.data, ml)}
        </>
      )}
    </Card>
  );
}

export function Meter({ value, label, tone, right }) {
  const v = Math.max(0, Math.min(1, value || 0));
  return (
    <div className={cx("meter", tone)}>
      <div className="meter-top"><span>{label}</span><b>{right ?? pct(v)}</b></div>
      <div className="meter-bar"><i style={{ width: `${v * 100}%` }} /></div>
    </div>
  );
}

export function MiniBars({ points, max, mark, tone = "accent", height = 74, label, fmtX = (x) => x, tip }) {
  const top = max || Math.max(...points.map((p) => p.y || 0), 0.01);
  const w = 100 / points.length;
  return (
    <svg className={cx("minibars", tone)} viewBox={`0 0 100 ${height / 2}`} preserveAspectRatio="none" role="img" aria-label={label} style={{ height }}>
      {points.map((p, i) => {
        const h = p.y == null ? 0 : Math.max(0.6, (p.y / top) * (height / 2 - 4));
        return (
          <g key={i} data-tip={tip ? tip(p) : undefined}>
            <rect x={i * w} y={0} width={w} height={height / 2} fill="transparent" />
            {p.y != null && <rect className={cx("mb", mark === p.x && "mark", p.dim && "dim")} x={i * w + w * 0.14} y={height / 2 - h} width={w * 0.72} height={h} rx="0.7" />}
          </g>
        );
      })}
    </svg>
  );
}
export const AxisHours = ({ from, to, step = 3 }) => (
  <div className="axis-hours" aria-hidden="true">{Array.from({ length: Math.floor((to - from) / step) + 1 }, (_, i) => from + i * step).map((h) => <span key={h}>{h % 12 || 12}{h < 12 ? "a" : "p"}</span>)}</div>
);
