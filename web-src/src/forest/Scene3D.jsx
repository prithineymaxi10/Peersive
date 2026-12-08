import { memo, useEffect, useRef, useState } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Camera, Layers, Maximize2, Pause, Play } from "lucide-react";
import { ForestWorld } from "./world3d.js";
import { ART } from "./animals.jsx";

function artCanvas(id, px = 256) {
  return new Promise((resolve) => {
    const A = ART[id];
    const svg = renderToStaticMarkup(<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width={px} height={px}><A /></svg>);
    const img = new Image();
    img.onload = () => { const c = document.createElement("canvas"); c.width = c.height = px; c.getContext("2d").drawImage(img, 0, 0, px, px); resolve(c); };
    img.onerror = () => { const c = document.createElement("canvas"); c.width = c.height = 8; resolve(c); };
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  });
}

const Scene3D = memo(function Scene3D({ state, land, unlocked, thirsty, night, season, onPick, picked, onFail, onFlat }) {
  const host = useRef(null), world = useRef(null), cb = useRef({});
  const [auto, setAuto] = useState(true);
  cb.current = { onPick, onFail };
  useEffect(() => {
    let w, dead = false;
    try { w = new ForestWorld(host.current, { onPick: (id) => cb.current.onPick?.(id), reduceMotion: matchMedia("(prefers-reduced-motion: reduce)").matches }); }
    catch (e) { cb.current.onFail?.(e); return undefined; }
    world.current = w; host.current.__world = w;
    w.setLand(land); w.setState(state); w.setNight(night); w.setSeason(season); w.snapLook(); w.setAnimals(unlocked, thirsty);
    Promise.all(Object.keys(ART).map(async (id) => [id, await artCanvas(id)])).then((e) => { if (!dead) w.setImages(Object.fromEntries(e)); });
    return () => { dead = true; w.dispose(); world.current = null; };
  }, []);
  useEffect(() => { world.current?.setState(state); }, [state]);
  useEffect(() => { world.current?.setNight(night); }, [night]);
  useEffect(() => { world.current?.setSeason(season); }, [season]);
  useEffect(() => { world.current?.setLand(land); }, [land]);
  useEffect(() => { world.current?.setAnimals(unlocked, thirsty); }, [unlocked, thirsty]);
  useEffect(() => { world.current?.setPicked(picked); }, [picked]);
  const photo = () => { const w = world.current; if (!w) return; const a = document.createElement("a"); a.href = w.snapshot(); a.download = "my-forest.png"; a.click(); };
  return (
    <div className="scene3d" ref={host}>
      <div className="scene-tools" role="toolbar" aria-label="Forest view">
        <button onClick={() => { const v = !auto; setAuto(v); world.current?.setAutoRotate(v); }} aria-pressed={auto} data-tip={auto ? "Stop turning" : "Turn slowly"}>{auto ? <Pause size={16} /> : <Play size={16} />}</button>
        <button onClick={() => world.current?.resetView()} data-tip="Reset the view"><Maximize2 size={16} /></button>
        <button onClick={photo} data-tip="Save a picture"><Camera size={16} /></button>
        <button onClick={onFlat} data-tip="Switch to the flat 2D view"><Layers size={16} /><span>2D</span></button>
      </div>
      <div className="scene-hint">Drag to look around · scroll to zoom · click an animal</div>
    </div>
  );
});
export default Scene3D;
