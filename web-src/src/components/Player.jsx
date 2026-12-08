import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Check, Eye, Pause, Play, PersonStanding, Wind, X } from "lucide-react";
import { Modal, Btn, Seg } from "./ui.jsx";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useFetch } from "../hooks.js";
import { cx } from "../util.js";

export const playWellbeing = (detail = {}) => window.dispatchEvent(new CustomEvent("peersive-player", { detail }));
export const wellbeingChanged = () => window.dispatchEvent(new Event("peersive-wellbeing"));

const MIN_LOG = 20;
const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.max(0, Math.round(s) % 60)).padStart(2, "0")}`;

function useStopwatch(running) {
  const [ms, setMs] = useState(0);
  const last = useRef(0);
  useEffect(() => {
    if (!running) return undefined;
    last.current = performance.now();
    const t = setInterval(() => { const n = performance.now(); setMs((m) => m + (n - last.current)); last.current = n; }, 100);
    return () => clearInterval(t);
  }, [running]);
  return [ms / 1000, setMs];
}

function breathPhase(phases, t) {
  const cycle = phases.reduce((a, [, s]) => a + s, 0);
  let pos = t % cycle, scale = 0.6;
  for (let i = 0; i < phases.length; i++) {
    const [label, sec] = phases[i];
    const kind = /out/i.test(label) ? "out" : /in|sip/i.test(label) ? "in" : "hold";
    const nextIn = phases[i + 1] && /in|sip/i.test(phases[i + 1][0]) && !/out/i.test(phases[i + 1][0]);
    const from = scale, to = kind === "in" ? (nextIn ? 0.88 : 1) : kind === "out" ? 0.6 : scale;
    if (pos < sec) return { label, left: Math.ceil(sec - pos), scale: from + (to - from) * (pos / sec), kind, sec };
    pos -= sec; scale = to;
  }
  return { label: phases[0][0], left: phases[0][1], scale: 0.6, kind: "in", sec: phases[0][1] };
}

function Frame({ title, icon: I, onClose, children }) {
  return (
    <div className="wbp">
      <div className="wbp-top"><span className="wbp-ico"><I size={18} /></span><h2>{title}</h2><button className="dm-x" onClick={onClose} aria-label="Close" data-tip="Close (Esc)"><X size={19} strokeWidth={2.4} /></button></div>
      {children}
    </div>
  );
}

function Done({ title, body, onAgain, onClose }) {
  return (
    <div className="wbp-done">
      <span className="wbp-check"><Check size={30} strokeWidth={2.6} /></span>
      <h3>{title}</h3><p>{body}</p>
      <div className="row" style={{ justifyContent: "center", gap: 10 }}>{onAgain && <Btn onClick={onAgain}>Again</Btn>}<Btn variant="primary" onClick={onClose}>Done</Btn></div>
    </div>
  );
}

function Breathe({ cat, init, onClose, log }) {
  const [pattern, setPattern] = useState(init.pattern || "calm");
  const [minutes, setMinutes] = useState(init.minutes || 1);
  const [state, setState] = useState(init.auto ? "run" : "setup");
  const [t, setT] = useStopwatch(state === "run");
  const p = cat.breathing[pattern], total = minutes * 60;
  const ph = useMemo(() => breathPhase(p.phases, t), [p, t]);
  const finished = state === "run" && t >= total;
  useEffect(() => { if (finished) { setState("done"); log(total); } }, [finished]);
  const stop = () => { if (t >= MIN_LOG) log(Math.round(t)); onClose(); };
  const again = () => { setT(0); setState("run"); };
  if (state === "done") return <Done title="Nicely done" body={`${minutes} minute${minutes === 1 ? "" : "s"} of ${p.name.toLowerCase()} is logged. Notice how your shoulders feel.`} onAgain={again} onClose={onClose} />;
  if (state === "setup") {
    return (
      <>
        <div className="wbp-pick" role="radiogroup" aria-label="Breathing pattern">
          {Object.entries(cat.breathing).map(([k, v]) => (
            <button key={k} role="radio" aria-checked={pattern === k} className={cx("wbp-card", pattern === k && "on")} onClick={() => setPattern(k)}><b>{v.name}</b><small>{v.best_for}</small></button>
          ))}
        </div>
        <p className="hint" style={{ margin: "2px 0 10px" }}>{p.how}</p>
        <div className="row wrap" style={{ gap: 12, justifyContent: "space-between" }}>
          <Seg label="How long" value={String(minutes)} onChange={(v) => setMinutes(+v)} options={[["1", "1 min"], ["2", "2 min"], ["3", "3 min"], ["5", "5 min"]]} />
          <Btn variant="primary" onClick={() => { setT(0); setState("run"); }}><Play size={16} />Start</Btn>
        </div>
      </>
    );
  }
  return (
    <div className="wbp-run">
      <div className={cx("wbp-orb", ph.kind)} aria-hidden="true"><i className="ring r1" /><i className="ring r2" /><span className="core" style={{ transform: `scale(${ph.scale})` }} /></div>
      <div className="wbp-say" role="status" aria-live="polite"><b>{ph.label}</b><span>{ph.left}</span></div>
      <div className="wbp-bar" aria-label={`${fmt(Math.max(0, total - t))} left`}><i style={{ width: `${Math.min(100, (t / total) * 100)}%` }} /></div>
      <div className="hint">{fmt(Math.max(0, total - t))} left · {p.name}</div>
      <div className="row" style={{ justifyContent: "center", gap: 10, marginTop: 12 }}>
        <Btn onClick={() => setState(state === "run" ? "pause" : "run")}>{state === "run" ? <><Pause size={16} />Pause</> : <><Play size={16} />Resume</>}</Btn>
        <Btn variant="quiet" onClick={stop}>{t >= MIN_LOG ? "Finish now" : "Cancel"}</Btn>
      </div>
    </div>
  );
}

function Stretch({ cat, init, onClose, log }) {
  const [key, setKey] = useState(init.key || cat.stretches[0].key);
  const [state, setState] = useState(init.auto ? "run" : "setup");
  const [i, setI] = useState(0);
  const [t, setT] = useStopwatch(state === "run");
  const r = cat.stretches.find((x) => x.key === key) || cat.stretches[0];
  const step = r.steps[i];
  const next = useCallback(() => { if (i + 1 >= r.steps.length) { setState("done"); log(r.steps.reduce((a, s) => a + s[1], 0)); } else { setI(i + 1); setT(0); } }, [i, r, log, setT]);
  useEffect(() => { if (state === "run" && step && t >= step[1]) next(); }, [t, state]);
  if (state === "done") return <Done title="Feels better, right?" body={`${r.name} is logged. Stand up and walk around for a minute if you can.`} onAgain={() => { setI(0); setT(0); setState("run"); }} onClose={onClose} />;
  if (state === "setup") {
    return (
      <>
        <div className="wbp-pick" role="radiogroup" aria-label="Stretch routine">
          {cat.stretches.map((v) => <button key={v.key} role="radio" aria-checked={key === v.key} className={cx("wbp-card", key === v.key && "on")} onClick={() => setKey(v.key)}><b>{v.name}</b><small>{Math.round(v.seconds / 15) / 4} min · {v.steps.length} steps</small></button>)}
        </div>
        <div className="row" style={{ justifyContent: "flex-end", marginTop: 12 }}><Btn variant="primary" onClick={() => { setI(0); setT(0); setState("run"); }}><Play size={16} />Start</Btn></div>
      </>
    );
  }
  return (
    <div className="wbp-run">
      <div className="wbp-dots" aria-label={`Step ${i + 1} of ${r.steps.length}`}>{r.steps.map((_, k) => <i key={k} className={cx(k < i && "done", k === i && "now")} />)}</div>
      <p className="wbp-step" role="status" aria-live="polite">{step[0]}</p>
      <div className="wbp-count">{Math.max(0, Math.ceil(step[1] - t))}<small>s</small></div>
      <div className="wbp-bar"><i style={{ width: `${Math.min(100, (t / step[1]) * 100)}%` }} /></div>
      <div className="row" style={{ justifyContent: "center", gap: 10, marginTop: 14 }}>
        <Btn onClick={() => setState(state === "run" ? "pause" : "run")}>{state === "run" ? <><Pause size={16} />Pause</> : <><Play size={16} />Resume</>}</Btn>
        <Btn variant="quiet" onClick={next}>{i + 1 >= r.steps.length ? "Finish" : "Next step"}</Btn>
      </div>
    </div>
  );
}

function Eyes({ cat, onClose, log }) {
  const [state, setState] = useState("run");
  const [t, setT] = useStopwatch(state === "run");
  const total = cat.eyes.phases[0][1];
  useEffect(() => { if (state === "run" && t >= total) { setState("done"); log(total); } }, [t, state]);
  if (state === "done") return <Done title="Eyes rested" body="One 20-20-20 break is logged. Blink a few times as you look back." onAgain={() => { setT(0); setState("run"); }} onClose={onClose} />;
  const tip = cat.eyes.steps[Math.min(cat.eyes.steps.length - 1, Math.floor((t / total) * cat.eyes.steps.length))];
  const left = Math.max(0, Math.ceil(total - t));
  return (
    <div className="wbp-run">
      <div className="wbp-orb eyes" aria-hidden="true"><i className="ring r1" /><span className="core" style={{ transform: `scale(${0.6 + 0.4 * (t / total)})` }}><Eye size={34} /></span></div>
      <div className="wbp-say" role="status" aria-live="polite"><b>Look far away</b><span>{left}</span></div>
      <p className="hint" style={{ textAlign: "center" }}>{tip}</p>
      <div className="row" style={{ justifyContent: "center", marginTop: 8 }}><Btn variant="quiet" onClick={onClose}>Cancel</Btn></div>
    </div>
  );
}

const TITLE = { breathe: ["Quick breathe", Wind], stretch: ["Stretch break", PersonStanding], eyes: ["Rest your eyes", Eye] };

export function PlayerHost() {
  const { toast } = useApp();
  const [req, setReq] = useState(null);
  useEffect(() => { const f = (e) => setReq({ ...(e.detail || {}), n: Date.now() }); window.addEventListener("peersive-player", f); return () => window.removeEventListener("peersive-player", f); }, []);
  const { data } = useFetch("/wellbeing", { silent: true, enabled: !!req });
  const close = () => setReq(null);
  const log = useCallback(async (seconds) => {
    const kind = req?.mode === "stretch" ? "stretch" : req?.mode === "eyes" ? "eyes" : "breathe";
    try { await api.post("/wellbeing/log", { kind, seconds }, { silent: true }); wellbeingChanged(); toast({ tone: "good", title: kind === "breathe" ? "Breathing logged" : kind === "eyes" ? "Eye rest logged" : "Stretch logged", message: "Your break counts. The break timer starts again.", ms: 3200 }); } catch {  }
  }, [req, toast]);
  if (!req) return null;
  const [title, Icon] = TITLE[req.mode] || TITLE.breathe;
  const cat = data?.catalog;
  return (
    <Modal onClose={close} label={title}>
      <Frame title={title} icon={Icon} onClose={close}>
        {!cat ? <div className="hint" style={{ padding: 20 }}>One moment…</div> : req.mode === "stretch" ? <Stretch key={req.n} cat={cat} init={req} onClose={close} log={log} /> : req.mode === "eyes" ? <Eyes key={req.n} cat={cat} onClose={close} log={log} /> : <Breathe key={req.n} cat={cat} init={req} onClose={close} log={log} />}
      </Frame>
    </Modal>
  );
}
