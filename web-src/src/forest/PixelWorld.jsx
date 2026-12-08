import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Check, Lock, MousePointerClick, Sparkles } from "lucide-react";
import { PixelGame, VIEW_H, VIEW_W } from "./pixel/engine.js";
import { G } from "./pixel/sprites.js";
import { WORLD_ORDER } from "./pixel/maps.js";
import { BIOMES, animalDataUrl } from "./pixel/sprites.js";
import { ART, Animal, FACTS } from "./animals.jsx";
import { cx } from "../util.js";
import "./pixel.css";

const POI = {
  windmill: "A windmill turns slowly. It stands here because your forest has grown into a Forest.",
  cabin: "A cosy cabin. It appears once your land has grown into a Woodland. Someone left the kettle on.",
  campfire: "A campfire crackles. It was lit by your 5th focus session.",
  igloo: "A snug igloo. Travellers warm up here between the peaks.",
  tent: "A striped tent. A camel owner is probably asleep inside.",
};
const SKY_ICON = { bright: "☀", ok: "⛅", gloomy: "☁", fresh: "✨" };

export function Portrait({ id, size = 56, locked = false }) {
  if (ART[id]) return <Animal id={id} size={size} locked={locked} />;
  return <img className="px-portrait" alt="" width={size} height={size} src={animalDataUrl(id, locked, 4)} />;
}

export default function PixelWorld({ f, worldKey, onWorld, weather, night, season, onToast }) {
  const wrap = useRef(null), cv = useRef(null), game = useRef(null), arrival = useRef(null), dlgRef = useRef(null);
  const [dialog, setDialog] = useState(null);
  const [banner, setBanner] = useState(null);
  const worlds = f.worlds, world = worlds.find((w) => w.key === worldKey) || worlds[0];

  const data = useMemo(() => {
    const homeOf = f.home_world || {};
    const animals = f.animals.filter((a) => (homeOf[a.key] || "meadow") === world.key).map((a) => ({ key: a.key, unlocked: a.unlocked, hiding: a.hiding && weather === "drought", thirsty: a.thirsty }));
    const residents = world.residents.map((r) => ({ key: r.key, unlocked: r.unlocked, hiding: r.unlocked && weather === "drought" }));
    return { key: world.key, land: f.land, chests: world.chests.map((c) => ({ key: c.key, open: c.open })), animals, residents };
  }, [f, world, weather]);

  const info = useMemo(() => {
    const m = {}; f.animals.forEach((a) => { m[a.key] = { name: a.name, how: a.how, progress: a.progress, goal: a.goal, stat: a.stat, unlocked: a.unlocked }; });
    worlds.forEach((w) => w.residents.forEach((r) => { m[r.key] = { name: r.name, how: r.how, progress: r.progress, goal: r.goal, label: r.label, unlocked: r.unlocked }; }));
    return m;
  }, [f, worlds]);

  const handle = useCallback((e) => {
    const g = game.current; if (!g) return;
    if (e.type === "enter") { setBanner(world.name); setTimeout(() => setBanner(null), 3200); return; }
    if (e.type === "portal") {
      const to = worlds.find((w) => w.key === e.to);
      if (to && to.open) { arrival.current = e.dir; onWorld(to.key); return; }
      setDialog({ title: to ? `${to.name} is sealed` : "The way is closed", text: to ? `The gate glows, but it will not open yet. Earn ${to.points_to_go} more forest points (focus sessions, goals met, water, notebook pages) to travel to ${to.name}.` : "There is nothing beyond this gate yet.", kind: "gate" });
      g.setPaused(true); return;
    }
    let d = null;
    if (e.type === "animal") {
      const i = info[e.key] || { name: e.key, how: "", progress: 0, goal: 1 };
      if (!e.unlocked) d = { title: "A shadow between the trees…", text: `Something is moving here. You have not met it yet. ${i.how} (${i.progress} of ${i.goal} so far).`, kind: "locked", animal: e.key, locked: true };
      else if (e.hiding || weather === "drought") d = { title: i.name, text: "It is hiding from the drought. Drink some water to bring the rain back and it will come out.", kind: "sad", animal: e.key };
      else if (e.thirsty) d = { title: i.name, text: "It looks thirsty. A glass of water will help the land (and it will thank you).", kind: "sad", animal: e.key };
      else d = { title: i.name, text: FACTS[e.key] || "It seems happy in your forest.", kind: "animal", animal: e.key, foot: `It joined you when you did this: ${String(i.how || "").replace(/\.$/, "").toLowerCase()}.` };
    } else if (e.type === "chest") {
      const c = world.chests.find((x) => x.key === e.key);
      d = c.open ? { title: c.name, text: `Opened! The treasure gave you +${c.bonus} forest points. You reached ${c.target} ${c.label}.`, kind: "chest-open" }
        : { title: c.name, text: `Locked. It opens by itself once you reach ${c.target} ${c.label}. You have ${c.progress} so far.`, kind: "chest", bar: c.progress / c.target };
    } else if (e.type === "sign") {
      d = { title: world.name, text: `${world.blurb} ${f.sky.tip}`, kind: "sign", foot: "Walk to the gates at the edges of the map to travel between worlds." };
    } else if (e.type === "poi") d = { title: e.label[0].toUpperCase() + e.label.slice(1), text: POI[e.label] || "", kind: "sign" };
    if (d) { setDialog(d); g.setPaused(true); }
  }, [world, worlds, info, f.sky, weather, onWorld]);

  useEffect(() => {
    const g = new PixelGame(cv.current, (e) => handleRef.current(e)); game.current = g; g.start();
    const io = new IntersectionObserver(([en]) => { g.visible = en.isIntersecting && !document.hidden; }, { threshold: 0.05 }); io.observe(wrap.current);
    const vis = () => { g.visible = !document.hidden; }; document.addEventListener("visibilitychange", vis);
    return () => { g.stop(); io.disconnect(); document.removeEventListener("visibilitychange", vis); game.current = null; };
  }, []);
  const handleRef = useRef(handle); useEffect(() => { handleRef.current = handle; }, [handle]);

  useEffect(() => { const g = game.current; if (!g) return; g.setWorld(data, arrival.current); arrival.current = null; }, [data]);
  useEffect(() => { game.current?.setEnv({ weather, night, season: season === "classic" ? "none" : season, sky: f.sky?.state }); }, [weather, night, season, f.sky]);
  useEffect(() => { game.current?.setPaused(!!dialog); }, [dialog]);

  const close = () => { setDialog(null); wrap.current?.focus(); };
  const keyName = (k) => ({ ArrowUp: "up", w: "up", W: "up", ArrowDown: "down", s: "down", S: "down", ArrowLeft: "left", a: "left", A: "left", ArrowRight: "right", d: "right", D: "right" }[k]);
  const onKey = (ev, down) => {
    const k = keyName(ev.key);
    if (k) { ev.preventDefault(); if (!dialog) game.current?.press(k, down); return; }
    if (down && (ev.key === " " || ev.key === "Enter" || ev.key === "e" || ev.key === "E")) { ev.preventDefault(); if (dialog) close(); else game.current?.action(); }
    if (down && ev.key === "Escape" && dialog) close();
  };
  const tap = (ev) => { wrap.current?.focus(); if (dialog) return; const r = cv.current.getBoundingClientRect(); game.current?.tapAt(((ev.clientX - r.left) / r.width) * VIEW_W, ((ev.clientY - r.top) / r.height) * VIEW_H); };
  const dpad = (dir, down) => (ev) => { ev.preventDefault(); game.current?.press(dir, down); };

  const bio = BIOMES[world.key];
  return (
    <div ref={wrap} className={cx("pixel-world", `w-${world.key}`)} tabIndex={0} role="application" aria-label={`${world.name}, a 2D map. Use the arrow keys or WASD to walk, Space to talk, or click to walk.`}
      onKeyDown={(e) => onKey(e, true)} onKeyUp={(e) => onKey(e, false)} onBlur={() => game.current?.keys && (game.current.keys = [])} style={{ "--px-sky": bio.sky }}>
      <canvas ref={cv} width={VIEW_W} height={VIEW_H} onClick={tap} />
      <div className="px-hud px-world-name"><b>{world.name}</b><small>{world.chests_open}/{world.chests.length} chests · {world.residents.filter((r) => r.unlocked).length}/{world.residents.length} residents</small></div>
      <div className={cx("px-hud px-sky", f.sky.state)} title={f.sky.tip}><span aria-hidden="true">{SKY_ICON[f.sky.state]}</span><div><b>{f.sky.label}</b><small>{f.sky.tip}</small></div></div>
      <Minimap game={game} data={data} />
      <div className="px-hint"><MousePointerClick size={13} /> Click to walk · Arrows / WASD · Space to talk</div>
      <div className="px-dpad" aria-hidden="true">
        {[["up", ArrowUp], ["left", ArrowLeft], ["right", ArrowRight], ["down", ArrowDown]].map(([d, I]) => <button key={d} className={`d-${d}`} tabIndex={-1} onPointerDown={dpad(d, true)} onPointerUp={dpad(d, false)} onPointerLeave={dpad(d, false)} onPointerCancel={dpad(d, false)}><I size={20} /></button>)}
        <button className="d-act" tabIndex={-1} onPointerDown={(e) => { e.preventDefault(); game.current?.action(); }}>A</button>
      </div>
      {banner && <div className="px-banner" key={banner}><span>{banner}</span></div>}
      {dialog && (
        <div className={cx("px-dialog", dialog.kind)} role="dialog" aria-label={dialog.title} ref={dlgRef}>
          {dialog.animal ? <div className="px-dlg-art"><Portrait id={dialog.animal} size={64} locked={dialog.locked} /></div> : <div className="px-dlg-art ico">{dialog.kind.startsWith("chest") ? "🎁" : dialog.kind === "gate" ? "🌀" : "🪧"}</div>}
          <div className="px-dlg-body"><b>{dialog.title}</b><p>{dialog.text}</p>
            {dialog.bar != null && <div className="px-bar"><i style={{ width: `${Math.round(dialog.bar * 100)}%` }} /></div>}
            {dialog.foot && <small>{dialog.foot}</small>}</div>
          <button className="px-ok" onClick={close} autoFocus>OK ▸</button>
        </div>
      )}
    </div>
  );
}


const MINI = { [G.GRASS]: "#7fb85a", [G.DARK]: "#5f9a48", [G.WATER]: "#5aa8e0", [G.DEEP]: "#3b78c4", [G.SAND]: "#e6d19a", [G.PATH]: "#d9b27a", [G.SNOW]: "#f1f6fb", [G.ICE]: "#bfe3f5", [G.ROCK]: "#8b8f98", [G.PLANK]: "#a9783f" };
function Minimap({ game, data }) {
  const ref = useRef(null), base = useRef(null);
  useEffect(() => {
    const c = ref.current; if (!c) return;
    const draw = () => {
      const g = game.current, m = g?.map; if (!m || !c.isConnected) return;
      if (base.current?.key !== m) {
        const b = document.createElement("canvas"); b.width = m.W; b.height = m.H; const x = b.getContext("2d");
        for (let j = 0; j < m.H; j++) for (let i = 0; i < m.W; i++) { x.fillStyle = MINI[m.ground[j * m.W + i]] || "#7fb85a"; x.fillRect(i, j, 1, 1); }
        m.objects.forEach((o) => { if (o.border || o.deco) return; x.fillStyle = o.type === "chest" ? "#ffd54f" : o.type === "arch" ? "#c778ff" : /tree|pine|palm|cactus/.test(o.type) ? "#3f7d3a" : /cabin|windmill|igloo|tent/.test(o.type) ? "#c0583a" : null; if (x.fillStyle && o.type !== undefined) { if (!/tree|pine|palm|cactus/.test(o.type)) x.fillRect(o.x - 1, o.y - 1, 3, 3); else x.fillRect(o.x, o.y, 1, 1); } });
        base.current = { key: m, cv: b }; c.width = m.W * 2; c.height = m.H * 2;
      }
      const x = c.getContext("2d"); x.imageSmoothingEnabled = false; x.clearRect(0, 0, c.width, c.height); x.drawImage(base.current.cv, 0, 0, c.width, c.height);
      const px = (g.ppx / 16) * 2, py = (g.ppy / 16) * 2, cam = g.cam || { x: 0, y: 0 };
      x.strokeStyle = "rgba(255,255,255,.85)"; x.lineWidth = 1; x.strokeRect((cam.x / 16) * 2 + .5, (cam.y / 16) * 2 + .5, (VIEW_W / 16) * 2, (VIEW_H / 16) * 2);
      x.fillStyle = "#fff"; x.beginPath(); x.arc(px, py, 3.4, 0, 6.3); x.fill(); x.fillStyle = "#e5484d"; x.beginPath(); x.arc(px, py, 2.2, 0, 6.3); x.fill();
    };
    draw(); const id = setInterval(draw, 250); return () => clearInterval(id);
  }, [game, data]);
  return <canvas ref={ref} className="px-mini" aria-label="Overview map of this world" role="img" />;
}

export function WorldMap({ f, worldKey, onWorld, weather }) {
  const worlds = f.worlds, cur = worlds.find((w) => w.key === worldKey) || worlds[0];
  return (
    <section className="worldmap" aria-label="Worlds">
      <div className="wm-row" role="tablist" aria-label="Choose a world">
        {WORLD_ORDER.map((k) => { const w = worlds.find((x) => x.key === k), b = BIOMES[k]; return (
          <button key={k} role="tab" aria-selected={k === cur.key} className={cx("wm-tile", k === cur.key && "on", !w.open && "lock")} disabled={!w.open} onClick={() => onWorld(k)}
            style={{ "--a": b.ground, "--b": b.water, "--c": b.leaf[0] }}>
            <span className="wm-art" aria-hidden="true"><i /><i /><i /></span>
            <b>{w.name}</b>
            <small>{w.open ? `${w.chests_open}/${w.chests.length} chests` : <><Lock size={11} /> {w.points_to_go} points to go</>}</small>
          </button>); })}
      </div>
      <div className="wm-detail">
        <div className="wm-col">
          <h4>Treasure chests <span>+{cur.chests[0]?.bonus} forest points each</span></h4>
          {cur.chests.map((c) => (
            <div key={c.key} className={cx("wm-chest", c.open && "got")}>
              <span className="wm-ico">{c.open ? <Check size={14} strokeWidth={3} /> : <Lock size={13} />}</span>
              <div className="grow"><b>{c.name}</b><small>{c.open ? "Opened" : `Reach ${c.target} ${c.label} (${c.progress}/${c.target})`}</small>
                {!c.open && <div className="px-bar sm"><i style={{ width: `${(c.progress / c.target) * 100}%` }} /></div>}</div>
            </div>))}
        </div>
        <div className="wm-col">
          <h4>Residents of {cur.name}</h4>
          <div className="wm-res">
            {[...cur.animals.map((k) => f.animals.find((a) => a.key === k)).filter(Boolean).map((a) => ({ key: a.key, name: a.name, unlocked: a.unlocked, how: a.how })), ...cur.residents].map((r) => (
              <div key={r.key} className={cx("wm-r", r.unlocked ? "got" : "lock")} title={r.unlocked ? r.name : r.how}>
                <Portrait id={r.key} size={44} locked={!r.unlocked} /><small>{r.unlocked ? r.name : "???"}</small>
              </div>))}
          </div>
          <p className="hint"><Sparkles size={12} /> Walk up to a shadow in the map to find out how to meet it.</p>
        </div>
      </div>
    </section>
  );
}
