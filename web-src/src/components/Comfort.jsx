import { useEffect, useRef, useState } from "react";
import { Armchair, Check, Keyboard, Moon, Square, Timer } from "lucide-react";
import { Seg, Switch } from "./ui.jsx";
import { Dropdown } from "./Combo.jsx";
import { SOUNDS } from "./ambient.js";
import { cx } from "../util.js";

export const PAPERS = [
  { k: "cream", label: "Cream", paper: "#fffdf6", ink: "#2b2a33", line: "#d9e3f1", margin: "#f0a5a5", desk: "#e9e4d8" },
  { k: "sepia", label: "Sepia", paper: "#f4e8d0", ink: "#4a3a24", line: "#e0cfae", margin: "#d58b6c", desk: "#dccfb4" },
  { k: "mint", label: "Mint", paper: "#eaf6ee", ink: "#1f3a2c", line: "#c5e2d0", margin: "#7fc2a0", desk: "#d3e6da" },
  { k: "sky", label: "Sky", paper: "#eaf2fb", ink: "#1d2f4a", line: "#c8d9ee", margin: "#8fb4e6", desk: "#d4e0ee" },
  { k: "rose", label: "Rose", paper: "#fbeef0", ink: "#4a2430", line: "#efd0d6", margin: "#e08a9d", desk: "#ecd9dc" },
  { k: "slate", label: "Slate", paper: "#2a2f3d", ink: "#e6e9f2", line: "#3a4256", margin: "#7a6a99", desk: "#1b1f2a" },
  { k: "night", label: "Midnight", paper: "#12151d", ink: "#cdd3e2", line: "#1f2533", margin: "#5b3b6e", desk: "#07090d" },
];
export const FONTS = [["serif", "Serif"], ["sans", "Sans"], ["hand", "Hand"], ["mono", "Mono"]];
export const SPACING = { snug: 1.6, cozy: 1.9, airy: 2.25 };
export const COMFORT_DEFAULT = { paper: "cream", font: "serif", size: 17, space: "cozy", typewriter: false, note: true, vol: 0.4 };

export const paperVars = (key) => {
  const p = PAPERS.find((x) => x.k === key) || PAPERS[0];
  return { "--paper": p.paper, "--paper-ink": p.ink, "--paper-line": p.line, "--paper-margin": p.margin, "--desk": p.desk };
};
export const lineHeight = (c) => Math.round(c.size * (SPACING[c.space] || 1.9) * (c.font === "hand" ? 0.8 : 1));

export function ComfortPanel({ c, set, zen, setZen, sound, setSound, sprint, startSprint }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  useEffect(() => {
    if (!open) return;
    const down = (e) => { if (!box.current?.contains(e.target) && !e.target.closest?.(".floating")) setOpen(false); };
    const key = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", down); document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", down); document.removeEventListener("keydown", key); };
  }, [open]);
  const p = (patch) => set({ ...c, ...patch });
  return (
    <div className="menu-wrap" ref={box}>
      <button className={cx("btn sm comfort-btn", open && "on")} onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-haspopup="dialog"><Armchair size={15} />Comfort</button>
      {open && (
        <div className="menu comfort" role="dialog" aria-label="Comfort settings">
          <div className="cf-sec"><label className="cf-label">Paper</label>
            <div className="cf-papers" role="group" aria-label="Paper colour">
              {PAPERS.map((x) => (
                <button key={x.k} className={cx("cf-paper", c.paper === x.k && "on")} style={{ background: x.paper, color: x.ink, borderColor: c.paper === x.k ? "var(--accent)" : x.line }} aria-pressed={c.paper === x.k} aria-label={x.label} data-tip={x.label} onClick={() => p({ paper: x.k })}>
                  {c.paper === x.k ? <Check size={14} /> : "Aa"}</button>
              ))}
            </div>
          </div>
          <div className="cf-sec"><label className="cf-label">Typeface</label>
            <div className="cf-fonts" role="group" aria-label="Typeface">
              {FONTS.map(([k, l]) => <button key={k} data-font={k} aria-pressed={c.font === k} className={cx("cf-font", c.font === k && "on")} onClick={() => p({ font: k })}><b>Ag</b><small>{l}</small></button>)}
            </div>
          </div>
          <div className="cf-sec cf-row"><label className="cf-label" htmlFor="cf-size">Text size</label><input id="cf-size" type="range" min="14" max="26" step="1" value={c.size} onChange={(e) => p({ size: +e.target.value })} /><span className="cf-val">{c.size}</span></div>
          <div className="cf-sec cf-row"><label className="cf-label">Spacing</label><Seg size="sm" label="Line spacing" value={c.space} onChange={(v) => p({ space: v })} options={[["snug", "Snug"], ["cozy", "Cozy"], ["airy", "Airy"]]} /></div>
          <div className="cf-sec cf-switches">
            <label><Keyboard size={15} /><span><b>Typewriter scrolling</b><small>Keeps the line you are writing in the middle of the screen</small></span><Switch checked={c.typewriter} onChange={(v) => p({ typewriter: v })} label="Typewriter scrolling" /></label>
            <label><Moon size={15} /><span><b>Zen mode</b><small>Hides everything but the page. Esc to leave</small></span><Switch checked={zen} onChange={setZen} label="Zen mode" /></label>
            <label><Square size={15} /><span><b>Sticky note</b><small>Show that day's numbers beside the page</small></span><Switch checked={c.note} onChange={(v) => p({ note: v })} label="Sticky note" /></label>
          </div>
          <div className="cf-sec"><label className="cf-label">Background sound</label>
            <div className="cf-row">
              <Dropdown id="cf-sound" label="Background sound" value={sound} onChange={setSound} options={SOUNDS} style={{ flex: 1, minWidth: 0 }} />
              <input type="range" min="0" max="1" step="0.05" value={c.vol} onChange={(e) => p({ vol: +e.target.value })} aria-label="Volume" disabled={sound === "off"} className="cf-vol" />
            </div>
          </div>
          <div className="cf-sec"><label className="cf-label"><Timer size={13} /> Writing sprint</label>
            <div className="cf-sprints">
              {[5, 10, 15, 25].map((m) => <button key={m} className={cx("btn sm", sprint?.mins === m && "primary")} onClick={() => { startSprint(m); setOpen(false); }}>{m} min</button>)}
              {sprint && <button className="btn sm quiet" onClick={() => { startSprint(0); setOpen(false); }}>Stop</button>}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
