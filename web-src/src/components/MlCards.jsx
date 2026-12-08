import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Check, Plus, Sparkles, Wand2 } from "lucide-react";
import { api } from "../api.js";
import { useDebounced } from "../hooks.js";
import { useApp } from "../store.jsx";
import { Avatar, Btn, Chip, Empty } from "./ui.jsx";
import { Dropdown } from "./Combo.jsx";
import { AxisHours, Meter, MiniBars, MlCard, useMl } from "./Predict.jsx";
import { dur, hourLabel, shortDate } from "../util.js";

const mins = (m) => dur(Math.round(m) * 60);
const pc = (x) => `${Math.round((x || 0) * 100)}%`;
const hh = (h) => hourLabel(Math.floor(h));
const clock12 = (hhmm) => { const [h, m] = hhmm.split(":").map(Number); return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; };

export function ForecastCard() {
  const { ml, loading } = useMl("forecast");
  const an = useMl("anomaly");
  return (
    <MlCard ml={ml} loading={loading} title="Where today is heading" sub="End-of-day screen time" className="ml-forecast">
      {(d) => (
        <div className="ml-body">
          <div className="ml-big"><b>{mins(d.projected)}</b><span>expected by tonight</span></div>
          <div className="hint">Most likely between {mins(d.p10)} and {mins(d.p90)}. So far {mins(d.so_far)}; a usual day for you is {mins(d.usual)}.</div>
          {d.goal ? <Meter value={d.chance_over_goal} tone={d.chance_over_goal >= 0.5 ? "bad" : d.chance_over_goal >= 0.25 ? "warn" : "good"} label={`Chance of passing your ${mins(d.goal)} goal`} /> : null}
          {an.d?.today && an.d.today.level !== "normal" && <div className="ml-note warn">Today looks {an.d.today.level === "high" ? "heavier" : "lighter"} than your usual for this time of day.</div>}
        </div>
      )}
    </MlCard>
  );
}

export function UnusualDaysCard() {
  const { ml, loading } = useMl("anomaly");
  return (
    <MlCard ml={ml} loading={loading} title="Unusual days" sub="Local Outlier Factor" className="ml-anomaly">
      {(d) => (
        <div className="ml-body">
          {d.flagged.length ? (
            <div className="ml-list">
              {d.flagged.slice(0, 5).map((f) => (
                <div className="ml-row" key={f.day}>
                  <div className="grow"><b>{f.weekday} {shortDate(f.day)}</b><div className="hint">{mins(f.total_min)} in total</div></div>
                  <div className="ml-chips">{f.why.slice(0, 2).map((w) => <Chip key={w.feature} tone={w.direction === "high" ? "warn" : ""}>{w.label} {w.direction === "high" ? "higher" : "lower"}</Chip>)}</div>
                </div>
              ))}
            </div>
          ) : <div className="hint">No recent day stood out from your normal pattern.</div>}
          <div className="hint">Checked across {d.n_days} days. A day is flagged when its shape (not only its length) differs from the rest.</div>
        </div>
      )}
    </MlCard>
  );
}

export function SmartCategoriesCard() {
  const { ml, loading, reload } = useMl("categorizer");
  const { toast } = useApp();
  const [name, setName] = useState("");
  const [guess, setGuess] = useState(null);
  const [done, setDone] = useState({});
  const apply = async (it, cat) => {
    try { await api.post("/categories/custom", { name: it.name, category: cat }); setDone((x) => ({ ...x, [it.name]: cat })); toast({ tone: "good", title: "Category saved", message: `${it.name} is now ${cat}.` }); setTimeout(reload, 400); } catch {  }
  };
  const ask = async () => { if (!name.trim()) return; try { const r = await api.get(`/ml/categorizer?name=${encodeURIComponent(name.trim())}`, { silent: true }); setGuess(r.data); } catch { setGuess(null); } };
  return (
    <MlCard ml={ml} loading={loading} title="Smart categories" sub="Guesses for what Peersive could not place" className="ml-cat">
      {(d) => (
        <div className="ml-body">
          {d.items.length ? d.items.slice(0, 6).map((it) => (
            <div className="ml-row" key={it.name}>
              <Avatar name={it.name} />
              <div className="grow"><b>{it.name}</b><div className="hint">{mins(it.minutes)} · looks like {it.guesses[0].category} ({pc(it.confidence)})</div></div>
              {done[it.name] ? <Chip tone="good"><Check size={12} />Saved</Chip> : <Btn size="sm" onClick={() => apply(it, it.category)} aria-label={`Set ${it.name} to ${it.category}`}><Wand2 size={14} />Use {it.category}</Btn>}
            </div>
          )) : <div className="hint">Nothing is uncategorised right now.</div>}
          <div className="ml-try">
            <input className="input" placeholder="Try a name, like notion.so or Figma" value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && ask()} aria-label="Try a name" />
            <Btn size="sm" onClick={ask} disabled={!name.trim()}>Guess</Btn>
          </div>
          {guess && <div className="ml-chips" aria-live="polite">{guess.guesses.map((g) => <Chip key={g.category} tone="accent">{g.category} {pc(g.confidence)}</Chip>)}</div>}
        </div>
      )}
    </MlCard>
  );
}

export function RiskCard() {
  const { ml, loading } = useMl("risk");
  return (
    <MlCard ml={ml} loading={loading} title="When you drift" sub="Chance that the next hour goes to distractions" className="ml-risk">
      {(d) => {
        const pts = d.curve.map((c) => ({ x: c.hour, y: c.p ?? c.observed, dim: c.p == null }));
        return (
          <div className="ml-body">
            <MiniBars points={pts} max={1} mark={d.now_hour} label="Chance of drifting by hour" tip={(p) => `${hh(p.x)}: ${pc(p.y)}${p.dim ? " (what happened today)" : ""}`} />
            <AxisHours from={d.curve[0].hour} to={d.curve[d.curve.length - 1].hour} step={3} />
            <div className="ml-chips">
              {d.next?.p != null && <Chip tone={d.next.p >= 0.5 ? "warn" : ""}>Next hour: {pc(d.next.p)}</Chip>}
              {d.peak?.p != null && <Chip>Riskiest: {hh(d.peak.hour)}</Chip>}
              {d.calmest?.p != null && <Chip tone="good">Calmest: {hh(d.calmest.hour)}</Chip>}
            </div>
          </div>
        );
      }}
    </MlCard>
  );
}

export function DayTypesCard() {
  const { ml, loading } = useMl("daytypes");
  return (
    <MlCard ml={ml} loading={loading} title="Kinds of days you have" sub="k-means clustering" className="ml-days">
      {(d) => (
        <div className="ml-body">
          {d.clusters.map((c) => (
            <div key={c.name} className="ml-row"><div className="grow"><b>{c.name}</b><div className="hint">{c.blurb} Usually {mins(c.avg_total_min)}, {pc(c.avg_distracting)} distracting.</div></div><Chip>{c.days} days</Chip></div>
          ))}
          {d.tomorrow && (
            <div className="ml-tomorrow">
              <b>{d.tomorrow.weekday} will probably be a {d.tomorrow.top.toLowerCase()}</b>
              {Object.entries(d.tomorrow.probs).sort((a, b) => b[1] - a[1]).map(([k, v]) => <Meter key={k} value={v} label={k} />)}
              <div className="hint">Based on your last {d.tomorrow.based_on} {d.tomorrow.weekday}s.</div>
            </div>
          )}
        </div>
      )}
    </MlCard>
  );
}

export function FocusFitCard() {
  const { today } = useApp();
  void today;
  const [hour, setHour] = useState("");
  const [minutes, setMinutes] = useState("");
  const q = hour !== "" || minutes !== "" ? `?${[hour !== "" && `hour=${hour}`, minutes !== "" && `minutes=${minutes}`].filter(Boolean).join("&")}` : "";
  const { ml, loading } = useMl("focusfit", q);
  const hours = Array.from({ length: 18 }, (_, i) => i + 5);
  return (
    <MlCard ml={ml} loading={loading} title="Best time to focus" sub="Chance you finish a session" className="ml-focus">
      {(d) => (
        <div className="ml-body">
          <div className="ml-chips" role="list" aria-label="Best starting times">
            {d.best.map((b) => <Chip key={`${b.hour}-${b.minutes}`} tone="accent" role="listitem">{hh(b.hour)} for {b.minutes} min: {pc(b.p)}</Chip>)}
          </div>
          <MiniBars points={d.by_hour.map((x) => ({ x: x.hour, y: x.p }))} max={1} mark={d.asked?.hour != null ? Math.floor(d.asked.hour) : undefined} label="Chance of finishing by start hour" tip={(p) => `${hh(p.x)}: ${pc(p.y)}`} />
          <AxisHours from={d.by_hour[0].hour} to={d.by_hour[d.by_hour.length - 1].hour} step={3} />
          <div className="ml-ask">
            <span>If I start at</span>
            <Dropdown id="ml-hour" label="Start hour" value={hour} onChange={setHour} options={[{ value: "", label: "any time" }, ...hours.map((h) => ({ value: String(h), label: hourLabel(h) }))]} style={{ width: 112 }} />
            <span>for</span>
            <Dropdown id="ml-min" label="Length" value={minutes} onChange={setMinutes} options={[{ value: "", label: "any length" }, ...[15, 25, 45, 60, 90].map((m) => ({ value: String(m), label: `${m} min` }))]} style={{ width: 118 }} />
          </div>
          {d.asked && <div className="ml-answer" aria-live="polite">About a <b>{pc(d.asked.p)}</b> chance you finish it.{d.asked.guess && <small> You have not started sessions around then, so this is only a guess.</small>}</div>}
          <div className="hint">You finish {pc(d.finish_rate)} of the sessions you start.</div>
        </div>
      )}
    </MlCard>
  );
}

export function GatewayCard({ onAdded }) {
  const { ml, loading, reload } = useMl("gateways");
  const { toast } = useApp();
  const [added, setAdded] = useState({});
  const add = async (s) => {
    try { await api.post("/blocklist", { kind: s.kind, value: s.item }); setAdded((x) => ({ ...x, [s.item]: true })); toast({ tone: "good", title: "Added to blocklist", message: s.item }); onAdded?.(); setTimeout(reload, 400); } catch {  }
  };
  return (
    <MlCard ml={ml} loading={loading} title="What leads you astray" sub="Markov chain over your app switches" className="ml-gate">
      {(d) => (
        <div className="ml-body">
          {d.gateways.slice(0, 4).map((g) => (
            <div className="ml-row" key={g.item}>
              <Avatar name={g.item} />
              <div className="grow"><b>{g.item}</b><div className="hint">{pc(g.p_distracting_next)} of the time the next stop is a distraction{g.leads_to[0] ? `, most often ${g.leads_to[0].item}` : ""}</div></div>
            </div>
          ))}
          {!d.gateways.length && <div className="hint">No app or site stands out as a gateway yet.</div>}
          {d.suggestions.length > 0 && <>
            <h3 className="ml-sub">Worth blocking</h3>
            {d.suggestions.slice(0, 4).map((s) => (
              <div className="ml-row" key={s.item}>
                <Avatar name={s.item} />
                <div className="grow"><b>{s.item}</b><div className="hint">{s.hours} h in total{s.reached_from?.length ? `, usually reached from ${s.reached_from.slice(0, 2).join(" or ")}` : ""}</div></div>
                {added[s.item] ? <Chip tone="good"><Check size={12} />Added</Chip> : <Btn size="sm" onClick={() => add(s)}><Plus size={14} />Block</Btn>}
              </div>
            ))}
          </>}
        </div>
      )}
    </MlCard>
  );
}

const STATUS = { on_track: ["good", "On track"], at_risk: ["warn", "At risk"], will_exceed: ["bad", "Likely to go over"], over: ["bad", "Over"], met: ["good", "Met"], behind: ["warn", "Behind"], unlikely: ["bad", "Unlikely"] };
export function LimitForecastCard({ onAdded }) {
  const { ml, loading, reload } = useMl("limitfit");
  const { toast, confirm } = useApp();
  const [added, setAdded] = useState({});
  const apply = async (s) => {
    if (!(await confirm({ title: `Limit ${s.name} to ${mins(s.suggested_min)} a day?`, body: "It will be blocked once the total is used up for the day.", confirm: "Add limit" }))) return;
    try { await api.post("/limits", { kind: s.kind, name: s.name, limit_minutes: s.suggested_min, period: "day", block_mode: "hard" }); setAdded((x) => ({ ...x, [s.name]: true })); toast({ tone: "good", title: "Limit added" }); onAdded?.(); setTimeout(reload, 400); } catch {  }
  };
  return (
    <MlCard ml={ml} loading={loading} title="Will you keep them?" sub="Forecast for each limit and goal" className="ml-limits">
      {(d) => (
        <div className="ml-body">
          {d.items.length ? d.items.map((i) => { const [tone, label] = STATUS[i.status] || ["", i.status]; return (
            <div className="ml-limit" key={i.key}>
              <div className="ml-row"><div className="grow"><b>{i.name}</b><div className="hint">{i.direction === "max" ? "Stay under" : "Reach"} {mins(i.target_min)} per {i.period}. {mins(i.used_min)} so far, heading for {mins(i.projected_min)}.</div></div><Chip tone={tone}>{label}</Chip></div>
              <Meter value={i.chance} tone={i.chance >= 0.6 ? "bad" : i.chance >= 0.3 ? "warn" : "good"} label={i.direction === "max" ? "Chance of going over" : "Chance of falling short"} />
            </div>); }) : <div className="hint">Add a limit or goal above and its forecast shows up here.</div>}
          {d.suggestions.length > 0 && <>
            <h3 className="ml-sub">Limits you could realistically keep</h3>
            {d.suggestions.slice(0, 4).map((s) => (
              <div className="ml-row" key={`${s.kind}-${s.name}`}>
                {s.kind !== "category" && <Avatar name={s.name} />}
                <div className="grow"><b>{s.name}</b><div className="hint">{mins(s.suggested_min)} a day. You usually spend about {mins(s.usual_median_min)}, over {s.days} days.</div></div>
                {added[s.name] ? <Chip tone="good"><Check size={12} />Added</Chip> : <Btn size="sm" onClick={() => apply(s)}><Plus size={14} />Set limit</Btn>}
              </div>
            ))}
          </>}
        </div>
      )}
    </MlCard>
  );
}

export function HydroForecastCard() {
  const { ml, loading } = useMl("hydrofit");
  return (
    <MlCard ml={ml} loading={loading} title="Will you reach your goal?" sub="End-of-day water forecast and reminder timing" className="ml-hydro">
      {(d) => (
        <div className="ml-body">
          <div className="ml-big"><b>{(d.projected / 1000).toFixed(1)} L</b><span>expected by tonight, goal {(d.goal / 1000).toFixed(1)} L</span></div>
          <Meter value={d.chance_goal} tone={d.chance_goal >= 0.6 ? "good" : d.chance_goal >= 0.3 ? "warn" : "bad"} label="Chance of reaching your goal" />
          {d.shortfall > 0 && <div className="hint">About {d.shortfall} ml short on current pace (likely range {(d.p10 / 1000).toFixed(1)} to {(d.p90 / 1000).toFixed(1)} L).</div>}
          {d.reminders.length > 0 ? <>
            <h3 className="ml-sub">When a nudge would help</h3>
            <div className="ml-chips">{d.reminders.map((r) => <Chip key={r.time} tone="info">{clock12(r.time)} <small>({pc(1 - r.p_self)} you would forget)</small></Chip>)}</div>
          </> : <div className="hint">No reminder needed: you usually drink often enough on your own.</div>}
        </div>
      )}
    </MlCard>
  );
}

export function GrowthCard() {
  const { ml, loading } = useMl("growth");
  return (
    <MlCard ml={ml} loading={loading} title="What arrives next" sub="Your pace, projected forward" className="ml-growth">
      {(d) => (
        <div className="ml-body">
          {d.level && <div className="ml-big small"><b>{d.level.days != null ? `${d.level.days} day${d.level.days === 1 ? "" : "s"}` : "Not on current pace"}</b><span>to reach {d.level.name} ({d.level.need} points to go)</span></div>}
          {d.next.map((n) => (
            <div className="ml-row" key={n.key}>
              <div className="grow"><b>{n.name}</b><div className="hint">{n.desc} {n.have} of {n.target} so far.</div></div>
              {n.kind === "count"
                ? (n.eta ? <Chip tone="accent">{n.eta.days === 0 ? "Today" : `in ~${n.eta.days} d`}{n.eta.high > n.eta.days ? <small> ({n.eta.low}–{n.eta.high})</small> : null}</Chip> : <Chip>Needs some progress first</Chip>)
                : <Chip tone="accent">{pc(n.chance_14)} within 2 weeks</Chip>}
            </div>
          ))}
          <div className="hint">{d.pace_note}</div>
        </div>
      )}
    </MlCard>
  );
}

export function TasteCard() {
  const { ml, loading } = useMl("bandit");
  return (
    <MlCard ml={ml} loading={loading} title="What you tend to keep" sub="Learned from your saves and skips" className="ml-taste">
      {(d) => (
        <div className="ml-body">
          {d.themes.slice(0, 6).map((t) => (
            <Meter key={t.theme} value={t.mean} label={`${t.name} (${t.reactions})`} right={`${pc(t.low)}–${pc(t.high)}`} />
          ))}
          <div className="hint">Bars show the likely save rate; the range is a 90% interval. {d.note} Today's pick leans on this once there are enough reactions.</div>
        </div>
      )}
    </MlCard>
  );
}

export function NoteHelper({ title, body, day, id, onTag, tags = [], onOpen }) {
  const [res, setRes] = useState(null);
  const [tone, setTone] = useState(null);
  const [busy, setBusy] = useState(false);
  const [story, setStory] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      const [a, b] = await Promise.all([api.post("/ml/notes", { title, body, day, exclude_id: id }, { silent: true }).catch(() => null), api.post("/ml/sentiment", { title, body, day }, { silent: true }).catch(() => null)]);
      setRes(a); setTone(b); setStory(false);
    } finally { setBusy(false); }
  };
  const dq = useDebounced(`${title}\n${body}`, 1800);
  useEffect(() => { if (body.trim().split(/\s+/).length >= 6) run(); }, [dq]);
  const d = res?.data, sg = tone?.data?.suggestion;
    return (
    <div className="ml-note-helper" data-ml="notes">
      <div className="ml-head"><span className="ml-ico"><Sparkles size={14} /></span><b>For your page</b><Btn size="sm" onClick={run} disabled={busy}>{busy ? "Thinking…" : "Suggest"}</Btn></div>
      {sg && (
        <div className="tone-pick" data-theme={sg.theme}>
          <div className="tone-why">{sg.why}</div>
          <blockquote>“{sg.quote.text}”<cite>{sg.quote.author}</cite></blockquote>
          <button className="ml-rel" onClick={() => setStory((o) => !o)} aria-expanded={story}><span>A short story: {sg.story.title}</span><small>{sg.story.minutes} min</small><ArrowRight size={13} /></button>
          {story && <div className="tone-story"><p>{sg.story.text}</p><p className="hint"><b>Moral:</b> {sg.story.moral}</p></div>}
        </div>
      )}
      {res && res.status !== "ready" && res.status !== "weak" && <div className="hint">{res.status === "learning" ? `Tags and related pages: still learning, ${res.n} of ${res.needed} pages so far.` : res.note}</div>}
      {d && (
        <>
          {d.tags.length > 0 && <div className="ml-chips">{d.tags.map((t) => <button key={t.tag} className="chip chip-btn" disabled={tags.includes(t.tag)} onClick={() => onTag?.(t.tag)} aria-label={`Add tag ${t.tag}`}>{tags.includes(t.tag) ? <Check size={12} /> : <Plus size={12} />}{t.tag}</button>)}</div>}
          {d.related.length > 0 ? d.related.slice(0, 3).map((r) => <button key={r.id} className="ml-rel" onClick={() => onOpen?.(r.id)}><span>{r.title || "Untitled"}</span><small>{shortDate(r.day)}</small><ArrowRight size={13} /></button>) : <div className="hint">No related pages yet.</div>}
        </>
      )}
    </div>
  );
}

export const ModelLink = () => <Link className="btn sm quiet" to="/lab"><Sparkles size={14} />All models</Link>;
export { Empty };
