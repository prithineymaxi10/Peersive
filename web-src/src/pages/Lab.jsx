import { useState } from "react";
import { Link } from "react-router-dom";
import { BrainCircuit, RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useFetch } from "../hooks.js";
import { Btn, Card, CardHead, Chip, PageHead, Progress, Skeleton, Switch } from "../components/ui.jsx";
import { Verdict } from "../components/Predict.jsx";
import { pageById } from "../nav.js";

const STATUS = { ready: ["good", "Ready"], weak: ["warn", "Weak"], learning: ["info", "Learning"], off: ["", "Off"], error: ["bad", "Problem"], unavailable: ["warn", "Not installed"] };
const TAB_ROUTE = { overview: "overview", activity: "activity", insights: "insights", focus: "focus", blocklist: "blocklist", limits: "limits", hydration: "wellbeing", notebook: "notebook", forest: "forest", daily: "daily" };

function Row({ m }) {
  const [tone, label] = STATUS[m.status] || ["", m.status];
  const page = pageById(TAB_ROUTE[m.tab]);
  const imp = m.metrics?.improvement;
  return (
    <div className="lab-row" data-model={m.name} data-status={m.status}>
      <div className="lab-main">
        <div className="row wrap" style={{ gap: 8 }}>
          <b>{m.title}</b><Chip tone={tone}>{label}</Chip>
          <Verdict ml={m} />
        </div>
        <div className="hint">{m.question}</div>
        <div className="lab-meta">
          <span>{m.algorithm}</span>
          <span className={`src-tag ${m.source}`} title={`Learns from: ${m.trained_on}`}>{m.source === "personal" ? "Learns from you" : m.source === "pretrained" ? "Pretrained" : "Pretrained + you"}</span>
          {page && <Link to={`/${page.id}`}>{page.title}</Link>}
          {["ready", "weak"].includes(m.status) && <span>{m.n} {m.unit}{m.train_ms != null ? `, trained in ${m.train_ms < 1000 ? `${m.train_ms} ms` : `${(m.train_ms / 1000).toFixed(1)} s`}` : ""}</span>}
        </div>
        {m.status === "learning" && <div className="lab-progress"><Progress value={m.needed ? (100 * m.n) / m.needed : 0} /><span className="hint">{m.n} of {m.needed} {m.unit}</span></div>}
        {m.note && m.status !== "learning" && <div className="hint lab-note">{m.note}</div>}
      </div>
      {typeof imp === "number" && ["ready", "weak"].includes(m.status) && (
        <div className={`lab-score ${imp >= 0.08 ? "good" : imp <= -0.05 ? "bad" : ""}`} aria-label={`Change against the baseline: ${Math.round(imp * 100)} percent`}>
          <b>{imp > 0 ? "+" : ""}{Math.round(imp * 100)}%</b><small>vs {m.metrics.baseline}</small>
        </div>
      )}
    </div>
  );
}

export default function Lab() {
  const { settings, saveSettings, toast } = useApp();
  const { data, loading, reload } = useFetch("/ml/status", { silent: true });
  const [busy, setBusy] = useState(false);
  const on = settings.ml_enabled !== false;
  const retrain = async () => {
    setBusy(true);
    try { await api.post("/ml/retrain", {}); await reload(); toast({ tone: "good", title: "Models retrained", message: "Using everything recorded so far." }); } catch {  } finally { setBusy(false); }
  };
  const models = data?.models || [];
  const ready = models.filter((m) => m.status === "ready").length, weak = models.filter((m) => m.status === "weak").length, learning = models.filter((m) => m.status === "learning").length;
  return (
    <div className="page">
      <PageHead title="Model Lab" sub="Every tab learns from your own history. Here is how well each model is doing.">
        <Btn onClick={retrain} disabled={busy || !on || data?.available === false}><RefreshCw size={16} className={busy ? "spin" : ""} />{busy ? "Retraining…" : "Retrain all"}</Btn>
      </PageHead>
      <div className="grid">
        <Card className="col-12 lab-intro">
          <div className="row wrap" style={{ gap: 18, alignItems: "center" }}>
            <span className="lab-badge"><BrainCircuit size={24} /></span>
            <div className="grow" style={{ minWidth: 240 }}>
              <b>Predictions stay on this computer.</b>
              <div className="hint">Nothing is uploaded. Each model is trained from your usage, then tested on days it has not seen and compared with a simple guess. A model has to beat that guess to be trusted, and it says so when it does not.</div>
            </div>
            <label className="row" style={{ gap: 10 }}><span>Learn from my history</span><Switch checked={on} label="Learn from my history" onChange={(v) => saveSettings({ ml_enabled: v }).then(reload)} /></label>
          </div>
          {data && data.available === false && <div className="alert warn" style={{ marginTop: 14 }}>{data.why}</div>}
          {data && data.available !== false && on && <div className="row wrap" style={{ gap: 8, marginTop: 14 }}>
            <Chip tone="good"><ShieldCheck size={13} />{ready} ready</Chip>{weak > 0 && <Chip tone="warn">{weak} weak</Chip>}{learning > 0 && <Chip tone="info">{learning} still learning</Chip>}
          </div>}
        </Card>
        <Card className="col-12" flush>
          <div style={{ padding: "6px 20px 10px" }}>
            <CardHead title="Models" sub={models.length ? `${models.length} in total` : ""} />
            {loading && !data && <><Skeleton h={64} /><div style={{ height: 8 }} /><Skeleton h={64} /><div style={{ height: 8 }} /><Skeleton h={64} /></>}
            {models.map((m) => <Row key={m.name} m={m} />)}
          </div>
        </Card>
      </div>
    </div>
  );
}
