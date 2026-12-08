import { useMemo, useState } from "react";
import { ArrowRight, Bug, Leaf, Scale, Sprout, Sparkles, Waves } from "lucide-react";
import { Animal } from "./animals.jsx";
import { Card, CardHead } from "../components/ui.jsx";
import { cx } from "../util.js";

const BASE = [
  { key: "plants", name: "Plants", icon: Leaf, hint: "Trees, flowers and bushes" },
  { key: "insects", name: "Insects", icon: Bug, hint: "Appear once flowers and trees grow" },
  { key: "fungi", name: "Mushrooms", icon: Sprout, hint: "Recycle leaves into soil" },
];
const TIER_ORDER = ["hunters", "water_life", "grazers", "insect_eaters", "pollinators"];
const BAL = { balanced: "good", empty: "muted", no_hunters: "warn", no_grazers: "warn", too_many_grazers: "warn", too_many_hunters: "warn" };

function Ring({ value, label }) {
  const r = 38, c = 2 * Math.PI * r;
  return (
    <div className="eco-ring" role="img" aria-label={`Ecosystem health ${value} out of 100, ${label}`}>
      <svg viewBox="0 0 100 100"><defs><linearGradient id="ecoG" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#22c55e" /><stop offset="1" stopColor="#06b6d4" /></linearGradient></defs>
        <circle cx="50" cy="50" r={r} className="trk" /><circle cx="50" cy="50" r={r} className="val" strokeDasharray={`${(value / 100) * c} ${c}`} transform="rotate(-90 50 50)" /></svg>
      <div><b>{value}</b><small>{label}</small></div>
    </div>
  );
}

export default function Ecosystem({ eco, animals, picked, onPick }) {
  const [base, setBase] = useState(null);
  const sel = base || picked || null;
  const byKey = useMemo(() => Object.fromEntries(animals.map((a) => [a.key, a])), [animals]);
  const nameOf = (k) => byKey[k]?.name || BASE.find((b) => b.key === k)?.name || k;
  const eats = sel ? eco.web.filter((w) => w.from === sel) : [];
  const eatenBy = sel ? eco.web.filter((w) => w.to === sel) : [];
  const related = new Set([...eats.map((w) => w.to), ...eatenBy.map((w) => w.from)]);
  const pick = (k, isBase) => { if (isBase) { setBase((b) => (b === k ? null : k)); onPick?.(null); } else { setBase(null); if (byKey[k]?.unlocked) onPick?.(k); else setBase(null); } };
  const cls = (k) => cx(sel === k && "sel", sel && sel !== k && related.has(k) && (eats.some((w) => w.to === k) ? "prey" : "pred"));
  const baseOn = { plants: true, insects: eco.web.some((w) => w.to === "insects" && w.active) || true, fungi: eco.web.some((w) => w.from === "fungi" && w.active) };

  return (
    <Card className="col-12 keep eco">
      <CardHead title="Ecosystem" sub={`${eco.species} of ${eco.total_species} species · ${eco.season} in the forest`} />
      <div className="eco-top">
        <Ring value={eco.score} label={eco.label} />
        <div className="eco-sum">
          <div className={cx("eco-bal", BAL[eco.balance.status])}><Scale size={16} /><div><b>{eco.balance.status === "balanced" ? "In balance" : eco.balance.status === "empty" ? "Waiting for life" : "Out of balance"}</b><small>{eco.balance.tip}</small></div></div>
          <div className="eco-eff">{eco.effects.length ? eco.effects.map((e) => <span key={e} className="chip good"><Sparkles size={12} />{e}</span>) : <span className="hint">As animals arrive they change the land: pollinators grow flowers, insect eaters protect trees, grazers spread seeds.</span>}</div>
        </div>
      </div>

      <div className="eco-web" role="group" aria-label="Food web. Pick a species to see who eats whom.">
        {TIER_ORDER.map((tk) => { const t = eco.tiers.find((x) => x.key === tk); return (
          <div className="eco-tier" key={tk}>
            <div className="eco-tier-h"><b>{t.name}</b><small>{t.have}/{t.total}</small></div>
            <div className="eco-chips">{t.members.map((k) => { const a = byKey[k]; const on = !!a?.unlocked; return (
              <button key={k} className={cx("eco-chip", !on && "lock", cls(k))} onClick={() => pick(k, false)} aria-pressed={sel === k} aria-label={on ? a.name : `${a?.name || k}, not met yet`} data-tip={on ? a.name : `${a?.name}: ${a?.how}`} disabled={!on}>
                <Animal id={k} size={38} locked={!on} /></button>); })}</div>
            <small className="eco-note">{t.note}</small>
          </div>); })}
        <div className="eco-tier base">
          <div className="eco-tier-h"><b>The living base</b><small>feeds everything above</small></div>
          <div className="eco-chips">{BASE.map((b) => { const I = b.icon; const on = baseOn[b.key]; return (
            <button key={b.key} className={cx("eco-node", !on && "lock", cls(b.key), base === b.key && "sel")} onClick={() => pick(b.key, true)} aria-pressed={base === b.key} data-tip={b.hint}><I size={18} /><span>{b.name}</span></button>); })}</div>
        </div>
      </div>

      <div className="eco-info" aria-live="polite">
        {sel ? (
          <>
            <b>{nameOf(sel)}</b>
            {eats.length > 0 && <p><ArrowRight size={13} /> {eats.map((w) => <span key={w.to} className={cx(!w.active && "dim")}>{w.verb} <em>{w.to_name}</em></span>).reduce((p, c) => (p ? [p, ", ", c] : c), null)}</p>}
            {eatenBy.length > 0 && <p><Waves size={13} /> Relied on by {eatenBy.map((w) => <span key={w.from} className={cx(!w.active && "dim")}><em>{w.from_name}</em> ({w.verb})</span>).reduce((p, c) => (p ? [p, ", ", c] : c), null)}</p>}
            {!eats.length && !eatenBy.length && <p className="hint">Nothing in the web yet. It is just enjoying the forest.</p>}
          </>
        ) : <span className="hint">Pick an animal or part of the living base to see who it eats and who relies on it.</span>}
      </div>

      {eco.notes.length > 0 && (
        <div className="eco-notes"><div className="eco-notes-h">Today in the forest</div>
          <ul>{eco.notes.map((n) => <li key={n.key}>{byKey[n.key] ? <Animal id={n.key} size={26} /> : <Leaf size={18} />}<span>{n.text}</span></li>)}</ul></div>
      )}
    </Card>
  );
}
