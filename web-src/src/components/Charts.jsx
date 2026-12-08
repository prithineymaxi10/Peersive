import { CLASS_LABEL, cx, dur, esc, hourLabel, tipLine, timeOfDay } from "../util.js";
import { Avatar } from "./ui.jsx";

const CLS = ["productive", "neutral", "distracting"];

export const Legend = () => (
  <div className="legend">{CLS.map((c) => <span className="k" key={c}><i className={c} />{CLASS_LABEL[c]}</span>)}</div>
);

export function Ribbon({ segments, nowSec = null, idle = [] }) {
  const axis = ["12 AM", "3 AM", "6 AM", "9 AM", "12 PM", "3 PM", "6 PM", "9 PM", "12 AM"];
  return (
    <div className="ribbon-wrap">
      <svg className="ribbon" viewBox="0 0 1440 64" preserveAspectRatio="none" role="img" aria-label="Your day, minute by minute, coloured by productive, neutral and distracting time">
        {segments.map((s, i) => {
          const what = s.site || s.app;
          const tip = `<b>${esc(what)}</b>${s.site ? `<div>${esc(s.app)}</div>` : ""}<div>${timeOfDay(s.s)} – ${timeOfDay(s.e)} · ${dur(s.e - s.s)}</div><div class="tk"><i style="background:var(--${s.cls})"></i>${CLASS_LABEL[s.cls]} · ${esc(s.cat)}</div>`;
          return <rect key={i} className={s.cls} x={(s.s / 60).toFixed(2)} y="0" width={Math.max(0.9, (s.e - s.s) / 60).toFixed(2)} height="64" data-tip={tip} stroke="var(--surface)" strokeWidth="1" vectorEffect="non-scaling-stroke" />;
        })}
        {idle.map((g, i) => <rect key={"idle" + i} className={`idle${g.live ? " live" : ""}`} x={(g.s / 60).toFixed(2)} y="0" width={Math.max(2, (g.e - g.s) / 60).toFixed(2)} height="64" data-tip={`<b>Away</b><div>${timeOfDay(g.s)} – ${timeOfDay(g.e)} · ${dur(g.e - g.s)}</div><div class="tk">Tracking was paused</div>`} />)}
      </svg>
      {nowSec != null && <div className="ribbon-now" style={{ left: `${(nowSec / 864).toFixed(2)}%` }} aria-hidden="true" />}
      <div className="ribbon-axis">{axis.map((l, i) => <span key={i}>{l}</span>)}</div>
    </div>
  );
}

const STEPS = [300, 600, 900, 1200, 1800, 3600, 7200, 10800, 14400, 21600, 28800, 43200, 86400, 172800, 259200, 432000, 864000, 1728000];
const niceStep = (max) => STEPS.find((s) => s * 3 >= max) || STEPS[STEPS.length - 1];
const tick = (sec) => (sec >= 3600 ? `${+(sec / 3600).toFixed(1)}h` : sec ? `${Math.round(sec / 60)}m` : "0");

export function StackedBars({ series, every = 1, height = 190 }) {
  const maxTotal = Math.max(0, ...series.map((s) => s.total));
  const step = niceStep(maxTotal || 3600), top = step * 3;
  return (
    <div className={cx("bars", series.length > 14 && "dense")} style={{ height }} role="img" aria-label="Screen time per period, stacked by productive, neutral and distracting">
      <div className="grid-lines">{[3, 2, 1, 0].map((i) => <i key={i}><span>{tick(step * i)}</span></i>)}</div>
      {series.map((s, i) => {
        const tip = `<b>${esc(s.tipLabel || s.label)}</b><div>${dur(s.total)} total</div>` + CLS.filter((c) => s[c] > 0).map((c) => tipLine(c, CLASS_LABEL[c], s[c])).join("");
        return (
          <div className="bar-col" key={i} data-tip={tip}>
            <div className="bar-stack">{CLS.map((c) => s[c] > 0 && <div key={c} className={`bar-seg ${c}`} style={{ height: `${(s[c] / top * 100).toFixed(2)}%` }} />)}</div>
            <div className={cx("bar-label", i % every === 0 && "show")}>{s.label}</div>
          </div>
        );
      })}
    </div>
  );
}

export function Heatmap({ matrix, color = "var(--accent)" }) {
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const max = Math.max(1, ...matrix.flat());
  return (
    <>
      <div className="heat" role="img" aria-label="When you use your devices, by weekday and hour">
        {matrix.map((row, d) => [<div className="hl" key={`l${d}`}>{days[d]}</div>, ...row.map((sec, h) => (
          <div key={`${d}-${h}`} className="c" data-tip={`<b>${days[d]} ${hourLabel(h)}</b><div>${sec ? dur(sec) : "No activity"}</div>`}
            style={sec ? { background: `color-mix(in srgb, ${color} ${Math.round(18 + 82 * sec / max)}%, var(--surface-3))` } : undefined} />
        ))])}
      </div>
      <div className="heat-axis"><span />{Array.from({ length: 24 }, (_, h) => <span key={h}>{h % 6 === 0 ? (h % 12 || 12) + (h < 12 ? "a" : "p") : ""}</span>)}</div>
    </>
  );
}

export function Ring({ value, size = 64, stroke = 7, color = "var(--accent)", label, fontSize = 18, children }) {
  const r = (size - stroke) / 2, c = 2 * Math.PI * r, v = Math.max(0, Math.min(100, value ?? 0));
  return (
    <div className="ring" style={{ width: size, height: size }}>
      <svg width={size} height={size} aria-hidden="true">
        <circle className="ring-track" cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={stroke} />
        <circle className="ring-val" cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - v / 100)} />
      </svg>
      {children ?? <span className="rv" style={{ fontSize }}>{label ?? Math.round(v)}</span>}
    </div>
  );
}

export function SplitBar({ t }) {
  const total = (t.productive + t.neutral + t.distracting) || 1;
  return (
    <div className="split-bar" role="img" aria-label="Productive, neutral and distracting share">
      {CLS.map((c) => t[c] > 0 && <i key={c} style={{ width: `${(t[c] / total * 100).toFixed(2)}%`, background: `var(--${c})` }} data-tip={`<b>${CLASS_LABEL[c]}</b><div>${dur(t[c])} · ${Math.round(t[c] / total * 100)}%</div>`} />)}
    </div>
  );
}

export function RankList({ items, max = 8, avatars = true }) {
  const list = items.slice(0, max);
  const top = Math.max(1, ...list.map((i) => i.seconds));
  return (
    <div className={cx("rank", !avatars && "no-av")}>
      {list.map((it) => (
        <div className="rank-row" key={it.name}>
          {avatars && <Avatar name={it.name} />}
          <div className="rank-name"><span className="ellipsis">{it.name}</span><span className="muted ellipsis hide-sm" style={{ fontWeight: 400, fontSize: 12.5 }}>{it.category || ""}</span></div>
          <div className="rank-time">{dur(it.seconds)}</div>
          <div className="rank-meta"><div className="rank-bar"><i style={{ width: `${(it.seconds / top * 100).toFixed(1)}%`, background: `var(--${it.class || "neutral"})` }} /></div><span className="rank-pct">{it.pct != null ? `${Math.round(it.pct)}%` : ""}</span></div>
        </div>
      ))}
    </div>
  );
}

export function Sparkline({ values, color = "var(--accent)", height = 36, fill = true }) {
  if (!values || values.length < 2) return <div style={{ height }} />;
  const w = 120, max = Math.max(...values, 1), min = Math.min(...values, 0);
  const pts = values.map((v, i) => [(i / (values.length - 1)) * w, height - 3 - ((v - min) / (max - min || 1)) * (height - 8)]);
  const d = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  return (
    <svg className="spark" viewBox={`0 0 ${w} ${height}`} preserveAspectRatio="none" style={{ width: "100%", height }} aria-hidden="true">
      {fill && <path d={`${d} L${w},${height} L0,${height} Z`} fill={color} opacity=".12" />}
      <path d={d} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export function GoalBars({ items, goal, height = 180, color = "var(--water)", unit = (v) => String(v), labelEvery = 1 }) {
  const top = Math.max(goal * 1.25, ...items.map((i) => i.value), 1);
  return (
    <div className="gbars" style={{ height }} role="img" aria-label="Daily totals against your goal">
      <div className="gbars-goal" style={{ bottom: `calc(${(goal / top) * 100}% * (1 - 24 / ${height}) + 24px)` }}><span>goal</span></div>
      {items.map((it, i) => (
        <div className="gbars-col" key={i} data-tip={`<b>${esc(it.tip || it.label)}</b><div>${unit(it.value)}</div>`}>
          <div className="gbars-bar"><i className={it.value >= goal ? "met" : ""} style={{ height: `${Math.min(100, (it.value / top) * 100)}%`, background: it.value >= goal ? color : `color-mix(in srgb, ${color} 45%, var(--surface-3))` }} /></div>
          <div className={cx("bar-label", i % labelEvery === 0 && "show")}>{it.label}</div>
        </div>
      ))}
    </div>
  );
}

export function MoodLine({ points, height = 90 }) {
  if (!points.length) return null;
  const w = 300, pad = 8;
  const xs = (i) => pad + (points.length === 1 ? (w - 2 * pad) / 2 : (i / (points.length - 1)) * (w - 2 * pad));
  const ys = (m) => height - pad - ((m - 1) / 4) * (height - 2 * pad);
  const d = points.map((p, i) => `${i ? "L" : "M"}${xs(i).toFixed(1)},${ys(p.mood).toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${height}`} style={{ width: "100%", height }} role="img" aria-label="Mood over the last 30 days">
      {[1, 3, 5].map((m) => <line key={m} x1={pad} x2={w - pad} y1={ys(m)} y2={ys(m)} stroke="var(--line)" strokeDasharray="3 4" />)}
      <path d={d} fill="none" stroke="var(--accent)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      {points.map((p, i) => <circle key={i} cx={xs(i)} cy={ys(p.mood)} r="3.4" fill="var(--surface)" stroke="var(--accent)" strokeWidth="2" data-tip={`<b>${esc(p.day)}</b><div>Mood ${p.mood}/5</div>`} />)}
    </svg>
  );
}

export function HourChart({ hours, habit = [], window: win, nowHour, unit = (v) => `${v} ml`, height = 190 }) {
  const a = Math.max(0, Math.min(win.start, 7) - 0), b = Math.min(24, Math.max(win.end, 20) + 1);
  const range = Array.from({ length: b - a }, (_, i) => a + i);
  const top = Math.max(300, ...range.map((h) => Math.max(hours[h] || 0, habit[h] || 0))) * 1.15;
  const W = 720, H = height, padL = 6, padB = 24, padT = 10, bw = (W - padL * 2) / range.length;
  const y = (v) => H - padB - (v / top) * (H - padB - padT);
  const lab = (h) => `${h % 12 || 12}${h < 12 ? "a" : "p"}`;
  return (
    <svg className="hourchart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Water you drank each hour today, with your usual pattern">
      {range.filter((h) => h >= win.start && h < win.end).length > 0 && <rect x={padL + (Math.max(a, win.start) - a) * bw} y={padT} width={(Math.min(b, win.end) - Math.max(a, win.start)) * bw} height={H - padB - padT} className="hc-window" rx="6" />}
      {[0.5, 1].map((f) => <line key={f} x1={padL} x2={W - padL} y1={y(top / 1.15 * f)} y2={y(top / 1.15 * f)} className="hc-grid" />)}
      {range.map((h, i) => {
        const x = padL + i * bw, v = hours[h] || 0, hv = habit[h] || 0, future = h > nowHour;
        const tip = `<b>${esc(lab(h).replace("a", " AM").replace("p", " PM"))}</b><div>${v ? unit(v) : "Nothing logged"}</div>${hv ? `<div style="opacity:.75">Usually ${unit(hv)}</div>` : ""}`;
        return (
          <g key={h} data-tip={tip}>
            <rect x={x} y={padT} width={bw} height={H - padB - padT} fill="transparent" />
            {v > 0 && <rect x={x + bw * 0.2} y={y(v)} width={bw * 0.6} height={Math.max(3, H - padB - y(v))} rx="4" className="hc-bar" />}
            {hv > 0 && <circle cx={x + bw / 2} cy={y(hv)} r="3.2" className="hc-habit" />}
            {h === nowHour && <rect x={x + 1} y={padT} width={bw - 2} height={H - padB - padT} className="hc-now" rx="5" />}
            {(h - a) % 3 === 0 && <text x={x + bw / 2} y={H - 7} className={cx("hc-lab", future && "future")} textAnchor="middle">{lab(h)}</text>}
          </g>
        );
      })}
    </svg>
  );
}
