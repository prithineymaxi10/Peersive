import { memo, useMemo } from "react";
import { ART } from "./animals.jsx";

const W = 800, H = 440;
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const FLOWER = ["#f06292", "#ffd54f", "#ba68c8", "#ff8a65", "#ffffff", "#7986cb", "#ff7043"];

const inPond = (x, y, lvl) => lvl > 0 && ((x - 600) / (lvl > 1 ? 150 : 115)) ** 2 + ((y - 374) / (lvl > 1 ? 44 : 36)) ** 2 < 1;

function makeTrees(n) {
  const r = rng(7), out = [];
  let guard = 0;
  while (out.length < n && guard++ < 900) {
    const x = 18 + r() * (W - 36), y = 258 + r() * 62;
    if (y > 308 && x > 440 && x < 780) continue;
    if (y > 300 && x > 120 && x < 420 && r() < 0.8) continue;
    if (out.some((o) => Math.hypot(o.x - x, (o.y - y) * 1.6) < 30)) continue;
    out.push({ x, y, pine: r() < 0.34 });
  }
  return out.sort((a, b) => a.y - b.y);
}
function makeFlowers(n, lvl) {
  const r = rng(21), out = [];
  let guard = 0;
  while (out.length < n && guard++ < 900) {
    const x = 24 + r() * (W - 48), y = 340 + r() * 82;
    if (inPond(x, y, Math.max(lvl, 1)) || (y < 352 && r() < 0.5)) continue;
    out.push({ x, y, c: FLOWER[Math.floor(r() * FLOWER.length)], h: 10 + r() * 9 });
  }
  return out.sort((a, b) => a.y - b.y);
}
function makeBushes(n) {
  const r = rng(33), out = [];
  for (let i = 0; i < n; i++) out.push({ x: 20 + r() * (W - 40), y: 296 + r() * 30, s: 0.7 + r() * 0.7 });
  return out;
}

function Tree({ t, state }) {
  const s = 0.55 + ((t.y - 255) / 66) * 0.6, { x, y } = t;
  const bare = state === "drought";
  return (
    <g>
      <ellipse cx={x} cy={y + 1} rx={16 * s} ry={4 * s} fill="#000" opacity=".12" />
      {t.pine ? (<>
        <rect x={x - 2.4 * s} y={y - 18 * s} width={4.8 * s} height={19 * s} fill="#6b4a2e" />
        {bare ? <path d={`M${x} ${y - 20 * s}l-12 ${14 * s}M${x} ${y - 28 * s}l10 ${12 * s}M${x} ${y - 38 * s}l-8 ${10 * s}`} stroke="#7a5a38" strokeWidth={1.6 * s} fill="none" strokeLinecap="round" />
          : [0, 1, 2].map((i) => <path key={i} d={`M${x} ${y - (50 - i * 10) * s}l${(11 + i * 5) * s} ${(18) * s}h${-(22 + i * 10) * s}z`} className={i % 2 ? "lf2" : "lf"} />)}
      </>) : (<>
        <rect x={x - 3 * s} y={y - 28 * s} width={6 * s} height={29 * s} rx={1.5} fill="#6b4a2e" />
        {bare ? <g stroke="#7a5a38" strokeWidth={2 * s} fill="none" strokeLinecap="round"><path d={`M${x} ${y - 26 * s}l-14 ${-14 * s}M${x} ${y - 30 * s}l12 ${-16 * s}M${x} ${y - 36 * s}l-4 ${-14 * s}M${x - 9 * s} ${y - 36 * s}l-8 ${-2 * s}M${x + 8 * s} ${y - 40 * s}l8 ${-4 * s}`} /></g>
          : <><circle cx={x} cy={y - 42 * s} r={18 * s} className="lf" /><circle cx={x - 12 * s} cy={y - 32 * s} r={12.5 * s} className="lf" /><circle cx={x + 12 * s} cy={y - 33 * s} r={12.5 * s} className="lf" />
            <circle cx={x - 5 * s} cy={y - 48 * s} r={10 * s} className="lf2" /><circle cx={x + 8 * s} cy={y - 40 * s} r={7 * s} className="lf2" /></>}
      </>)}
    </g>
  );
}

function Flower({ f, state }) {
  const wilt = state === "drought", droop = state === "dry";
  const tipX = f.x + (wilt ? 8 : droop ? 4 : 0), tipY = f.y - f.h * (wilt ? 0.55 : droop ? 0.8 : 1);
  return (
    <g>
      <path d={`M${f.x} ${f.y}Q${f.x} ${f.y - f.h * 0.6} ${tipX} ${tipY}`} stroke={wilt ? "#8a6a3a" : "#3f9a4f"} strokeWidth="1.6" fill="none" strokeLinecap="round" />
      {wilt ? <circle cx={tipX} cy={tipY} r="2.6" fill="#8a5a3a" />
        : <><circle cx={tipX} cy={tipY} r={droop ? 3.4 : 4.2} fill={droop ? "#c9a86a" : f.c} /><circle cx={tipX} cy={tipY} r="1.5" fill="#f9c74f" /></>}
    </g>
  );
}

function Cloud({ x, y, s = 1, className }) {
  return <g className={className} transform={`translate(${x} ${y}) scale(${s})`}><ellipse cx="0" cy="0" rx="46" ry="16" /><ellipse cx="-24" cy="-10" rx="26" ry="16" /><ellipse cx="14" cy="-16" rx="30" ry="20" /><ellipse cx="38" cy="-4" rx="22" ry="12" /></g>;
}

const SPOTS = {
  rabbit: { x: 232, y: 378, s: 46, a: "hop" }, bee: { x: 352, y: 322, s: 26, a: "hover" }, butterfly: { x: 452, y: 318, s: 34, a: "flutter" },
  hummingbird: { x: 162, y: 330, s: 34, a: "hover" }, frog: { x: 507, y: 374, s: 32, a: "bob" }, koi: { x: 618, y: 374, s: 30, a: "swim" },
  deer: { x: 168, y: 318, s: 64, a: "bob" }, fox: { x: 312, y: 326, s: 46, a: "bob" }, bear: { x: 742, y: 312, s: 62, a: "bob" },
  wolf: { x: 408, y: 306, s: 50, a: "bob" }, squirrel: { x: 262, y: 340, s: 34, a: "bob" }, owl: { x: 84, y: 258, s: 32, a: "bob" }, eagle: { x: 0, y: 86, s: 58, a: "glide" },
  ladybug: { x: 392, y: 336, s: 20, a: "bob" }, dragonfly: { x: 590, y: 318, s: 34, a: "hover" }, mouse: { x: 292, y: 384, s: 26, a: "hop" }, bluebird: { x: 214, y: 244, s: 30, a: "bob" },
  woodpecker: { x: 130, y: 292, s: 34, a: "bob" }, hedgehog: { x: 356, y: 384, s: 34, a: "bob" }, duck: { x: 648, y: 384, s: 36, a: "bob" }, heron: { x: 690, y: 366, s: 52, a: "bob" },
  turtle: { x: 560, y: 392, s: 30, a: "bob" }, otter: { x: 600, y: 392, s: 38, a: "bob" },
};

function Sprite({ id, thirsty, onPick, picked }) {
  const sp = SPOTS[id], A = ART[id];
  if (!sp || !A) return null;
  const ox = sp.x - sp.s / 2, oy = sp.y - sp.s;
  return (
    <g className={`spr a-${sp.a} ${thirsty ? "thirsty" : ""} ${picked ? "picked" : ""}`} style={sp.a === "glide" ? undefined : { transformOrigin: `${sp.x}px ${sp.y}px` }}
      role="button" tabIndex={0} aria-label={`Meet the ${id}`} onClick={() => onPick?.(id)} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onPick?.(id)}>
      <circle cx={sp.x} cy={sp.y - sp.s / 2} r={sp.s * 0.62} fill="transparent" />
      <svg x={ox} y={oy} width={sp.s} height={sp.s} viewBox="0 0 64 64" overflow="visible"><A /></svg>
      {thirsty && <path d={`M${sp.x + sp.s * 0.34} ${oy - 2}q-3 5-3 7.4a3 3 0 006 0q0-2.4-3-7.4z`} fill="#6bb5f2" opacity=".9" />}
    </g>
  );
}

const Scene = memo(function Scene({ state, land, unlocked, thirsty, night, season = "classic", onPick, picked }) {
  const trees = useMemo(() => makeTrees(land.trees), [land.trees]);
  const flowers = useMemo(() => makeFlowers(land.flowers, land.pond), [land.flowers, land.pond]);
  const bushes = useMemo(() => makeBushes(land.bushes), [land.bushes]);
  const drops = useMemo(() => { const r = rng(5); return Array.from({ length: 78 }, () => ({ x: r() * W, len: 10 + r() * 9, d: r() * 1.4, t: 0.55 + r() * 0.4 })); }, []);
  const ripples = useMemo(() => { const r = rng(9); return Array.from({ length: 10 }, () => ({ x: 40 + r() * 720, y: 330 + r() * 90, d: r() * 2 })); }, []);
  const stars = useMemo(() => { const r = rng(3); return Array.from({ length: 46 }, () => ({ x: r() * W, y: r() * 190, r: 0.6 + r() * 1.3, d: r() * 3 })); }, []);
  const flies = useMemo(() => { const r = rng(11); return Array.from({ length: 12 }, () => ({ x: 40 + r() * 720, y: 300 + r() * 100, d: r() * 4 })); }, []);
  const cracks = useMemo(() => { const r = rng(13); return Array.from({ length: 16 }, () => { const x = 20 + r() * 760, y = 310 + r() * 110; let d = `M${x} ${y}`, cx = x, cy = y; for (let i = 0; i < 4; i++) { cx += (r() - 0.45) * 26; cy += 6 + r() * 10; d += `L${cx.toFixed(1)} ${cy.toFixed(1)}`; } return d; }); }, []);
  const tufts = useMemo(() => { const r = rng(17); return Array.from({ length: 46 }, () => ({ x: r() * W, y: 300 + r() * 130 })); }, []);

  const rainy = state === "rain", misty = state === "mist";
  const showSun = !night && !rainy && state !== "unplanted" ? true : !night && state === "unplanted";
  const sunR = { sun: 30, dry: 36, drought: 48, mist: 26, unplanted: 26 }[state] || 28;
  const sunFill = { sun: "#ffe27a", dry: "#ffc85c", drought: "#ff8a3a", mist: "#fff1b8", unplanted: "#fff3c4" }[state];
  const pondLvl = land.pond;
  const pondRx = pondLvl > 1 ? 150 : 115, pondRy = pondLvl > 1 ? 44 : 36;
  const waterScale = state === "drought" ? 0 : state === "dry" ? 0.7 : 1;
  const anyThirsty = (k) => thirsty.includes(k);

  return (
    <svg className={`scene ${state} season-${season}`} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice" role="img" aria-label={`Your forest. Weather: ${state}.`}>
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style={{ stopColor: "var(--sky1)" }} /><stop offset="1" style={{ stopColor: "var(--sky2)" }} /></linearGradient>
        <linearGradient id="pondg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#7cc4f2" /><stop offset="1" stopColor="#3f94d6" /></linearGradient>
        <radialGradient id="sung"><stop offset="0" stopColor={sunFill} stopOpacity=".95" /><stop offset="1" stopColor={sunFill} stopOpacity="0" /></radialGradient>
        <linearGradient id="fore" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity=".22" /></linearGradient>
      </defs>

      <rect width={W} height={H} fill="url(#sky)" />
      {night && <g>{stars.map((s, i) => <circle key={i} cx={s.x} cy={s.y} r={s.r} fill="#fff" className="star" style={{ animationDelay: `${s.d}s` }} />)}<circle cx="650" cy="72" r="24" fill="#f4f1de" /><circle cx="660" cy="66" r="21" fill="var(--sky1)" /></g>}
      {showSun && <g className={state === "drought" ? "sun big" : "sun"}><circle cx="640" cy="78" r={sunR * 2.6} fill="url(#sung)" /><circle cx="640" cy="78" r={sunR} fill={sunFill} opacity={misty ? 0.55 : 1} /></g>}
      {rainy && <g className="cloud dark"><Cloud x={150} y={64} s={1.3} className="c1" /><Cloud x={400} y={46} s={1.6} className="c2" /><Cloud x={640} y={70} s={1.3} className="c3" /><Cloud x={30} y={30} s={1.1} className="c1" /><Cloud x={770} y={34} s={1.2} className="c2" /></g>}
      {misty && <g className="cloud light"><Cloud x={170} y={70} s={1.2} className="c1" /><Cloud x={470} y={52} s={1.4} className="c2" /><Cloud x={700} y={96} s={1} className="c3" /></g>}
      {state === "sun" && <g className="cloud white"><Cloud x={160} y={76} s={1} className="c1" /><Cloud x={500} y={56} s={0.8} className="c2" /></g>}
      {state === "unplanted" && <g className="cloud white"><Cloud x={220} y={70} s={0.9} className="c1" /></g>}
      {state === "drought" && <g className="haze">{[0, 1, 2].map((i) => <path key={i} d={`M0 ${236 + i * 7}q50 -5 100 0t100 0t100 0t100 0t100 0t100 0t100 0t100 0`} stroke="#fff" strokeOpacity=".28" strokeWidth="2" fill="none" />)}</g>}

      <path d="M0 252C90 214 180 226 262 240c80 14 160-36 260-18 90 16 180-12 278 12v40H0z" style={{ fill: "var(--hill1)" }} />
      <path d="M0 276C120 244 220 262 330 268c110 6 190-24 310-10 80 9 130 6 160-2v44H0z" style={{ fill: "var(--hill2)" }} />
      <path d="M0 292C150 278 300 298 450 289c150-9 250 3 350-4V440H0z" style={{ fill: "var(--ground)" }} />
      <path d="M0 340C140 330 260 352 420 344c140-7 260 6 380-2V440H0z" style={{ fill: "var(--ground2)" }} opacity=".55" />

      {tufts.map((t, i) => <path key={i} d={`M${t.x} ${t.y}l-2.4-6M${t.x} ${t.y}l.4-7M${t.x} ${t.y}l2.6-5.6`} stroke="var(--grass)" strokeWidth="1.6" strokeLinecap="round" fill="none" />)}
      {state === "drought" && <g stroke="#6b4a2f" strokeOpacity=".55" strokeWidth="1.3" fill="none" strokeLinecap="round" strokeLinejoin="round">{cracks.map((d, i) => <path key={i} d={d} />)}</g>}

      {pondLvl > 0 && (
        <g>
          <ellipse cx="600" cy="376" rx={pondRx + 10} ry={pondRy + 7} fill={state === "drought" || state === "dry" ? "#8a6a44" : "#b9996a"} opacity=".85" />
          {state === "drought"
            ? <g><ellipse cx="600" cy="376" rx={pondRx * 0.95} ry={pondRy * 0.92} fill="#9b7a50" />{[0, 1, 2, 3, 4, 5].map((i) => <path key={i} d={`M${540 + i * 24} ${362 + (i % 3) * 8}l8 8l-4 8l8 8`} stroke="#5d4328" strokeWidth="1.2" fill="none" strokeLinecap="round" />)}</g>
            : <g><ellipse cx="600" cy="376" rx={pondRx * waterScale} ry={pondRy * waterScale} fill="url(#pondg)" />
              <ellipse cx="578" cy="370" rx={pondRx * waterScale * 0.34} ry={pondRy * waterScale * 0.18} fill="#fff" opacity=".28" />
              <ellipse cx="600" cy="376" rx={pondRx * waterScale * 0.6} ry={pondRy * waterScale * 0.5} fill="none" stroke="#fff" strokeOpacity=".4" className="pond-ripple" /></g>}
        </g>
      )}

      {bushes.map((b, i) => <g key={i}><ellipse cx={b.x} cy={b.y} rx={14 * b.s} ry={9 * b.s} className="lf" /><ellipse cx={b.x - 5 * b.s} cy={b.y - 3 * b.s} rx={8 * b.s} ry={6 * b.s} className="lf2" /></g>)}
      {trees.map((t, i) => <Tree key={i} t={t} state={state} />)}

      <g>
        <ellipse cx="72" cy="326" rx="34" ry="7" fill="#000" opacity=".14" />
        <path d="M60 326c4-24 2-56 6-84h12c2 30 6 58 12 84z" fill="#6b4a2e" /><path d="M78 288c14-8 22-10 30-20M66 276c-10-4-18-10-24-18" stroke="#6b4a2e" strokeWidth="5" strokeLinecap="round" fill="none" />
        {state !== "drought" && <g><circle cx="72" cy="226" r="40" className="lf" /><circle cx="38" cy="246" r="26" className="lf" /><circle cx="108" cy="250" r="26" className="lf" /><circle cx="60" cy="214" r="22" className="lf2" /><circle cx="94" cy="230" r="16" className="lf2" /></g>}
        {state === "drought" && <path d="M72 250l-30-36M72 246l32-30M72 232l-8-34M56 236l-20-6M92 240l22-8" stroke="#7a5a38" strokeWidth="4" strokeLinecap="round" fill="none" />}
        <path d="M66 264h40" stroke="#6b4a2e" strokeWidth="5" strokeLinecap="round" />
      </g>
      {unlocked.includes("squirrel") && <g><rect x="238" y="337" width="46" height="12" rx="6" fill="#7a5632" /><ellipse cx="238" cy="343" rx="3.4" ry="6" fill="#c9a06a" /></g>}

      {flowers.map((f, i) => <Flower key={i} f={f} state={state} />)}

      {Object.keys(SPOTS).filter((k) => unlocked.includes(k)).map((k) => <Sprite key={k} id={k} thirsty={anyThirsty(k)} onPick={onPick} picked={picked === k} />)}

      <rect y="330" width={W} height="110" fill="url(#fore)" pointerEvents="none" />
      {rainy && <g pointerEvents="none">{ripples.map((r, i) => <ellipse key={i} cx={r.x} cy={r.y} rx="8" ry="2.6" className="ripple" style={{ animationDelay: `${r.d}s` }} />)}</g>}
      {(rainy || misty) && <g className="rain" pointerEvents="none" stroke="#dbe9f7" strokeWidth="1.4" strokeLinecap="round">{drops.slice(0, rainy ? 78 : 26).map((d, i) => <line key={i} x1={d.x} y1="0" x2={d.x - 3} y2={d.len} className="drop" style={{ animationDuration: `${misty ? d.t * 1.7 : d.t}s`, animationDelay: `${d.d}s`, opacity: misty ? 0.55 : 0.85 }} />)}</g>}
      {state === "drought" && <g fill="#e6c79a" pointerEvents="none">{Array.from({ length: 9 }, (_, i) => <circle key={i} cx={60 + i * 85} cy={380 + (i % 3) * 14} r="1.8" className="dust" style={{ animationDelay: `${i * 0.7}s` }} />)}</g>}

      {night && <rect width={W} height={H} fill="#0b1636" opacity=".42" pointerEvents="none" />}
      {night && state !== "drought" && flies.map((f, i) => <circle pointerEvents="none" key={i} cx={f.x} cy={f.y} r="2.2" fill="#ffee88" className="firefly" style={{ animationDelay: `${f.d}s` }} />)}
    </svg>
  );
});
export default Scene;
