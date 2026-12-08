export const SOUNDS = [
  { value: "off", label: "Silence" },
  { value: "rain", label: "Rain on the window" },
  { value: "waves", label: "Slow waves" },
  { value: "fire", label: "Crackling fire" },
  { value: "brown", label: "Brown noise" },
];

let ctx = null;
const noise = (c, kind, sec = 4) => {
  const b = c.createBuffer(1, c.sampleRate * sec, c.sampleRate), d = b.getChannelData(0);
  let last = 0, b0 = 0, b1 = 0, b2 = 0;
  for (let i = 0; i < d.length; i++) {
    const w = Math.random() * 2 - 1;
    if (kind === "brown") { last = (last + 0.02 * w) / 1.02; d[i] = last * 3.5; }
    else { b0 = 0.99765 * b0 + w * 0.099046; b1 = 0.963 * b1 + w * 0.2965164; b2 = 0.57 * b2 + w * 1.0526913; d[i] = (b0 + b1 + b2 + w * 0.1848) * 0.2; }
  }
  const s = c.createBufferSource(); s.buffer = b; s.loop = true; return s;
};

export function startAmbient(kind, vol = 0.4) {
  if (kind === "off") return null;
  const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return null;
  ctx = ctx || new AC(); ctx.resume?.();
  const c = ctx, master = c.createGain(); master.gain.value = 0; master.connect(c.destination);
  master.gain.setTargetAtTime(vol * 0.6, c.currentTime, 0.6);
  const nodes = [], timers = [];
  const add = (n) => { nodes.push(n); return n; };

  if (kind === "rain") {
    const n = add(noise(c, "pink")), hp = c.createBiquadFilter(), bp = c.createBiquadFilter(), g = c.createGain();
    hp.type = "highpass"; hp.frequency.value = 500; bp.type = "peaking"; bp.frequency.value = 3200; bp.gain.value = 5; g.gain.value = 0.9;
    n.connect(hp); hp.connect(bp); bp.connect(g); g.connect(master); n.start();
  } else if (kind === "waves") {
    const n = add(noise(c, "brown")), lp = c.createBiquadFilter(), g = c.createGain(), lfo = add(c.createOscillator()), depth = c.createGain();
    lp.type = "lowpass"; lp.frequency.value = 700; g.gain.value = 0.55; lfo.frequency.value = 0.09; depth.gain.value = 0.4;
    lfo.connect(depth); depth.connect(g.gain); n.connect(lp); lp.connect(g); g.connect(master); n.start(); lfo.start();
  } else if (kind === "fire") {
    const n = add(noise(c, "brown")), lp = c.createBiquadFilter(), g = c.createGain();
    lp.type = "lowpass"; lp.frequency.value = 420; g.gain.value = 0.8; n.connect(lp); lp.connect(g); g.connect(master); n.start();
    const pop = () => {
      const t = c.currentTime, o = c.createBufferSource(), len = Math.floor(c.sampleRate * (0.012 + Math.random() * 0.03)), buf = c.createBuffer(1, len, c.sampleRate), d = buf.getChannelData(0);
      for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3);
      o.buffer = buf; const f = c.createBiquadFilter(), pg = c.createGain(); f.type = "bandpass"; f.frequency.value = 1200 + Math.random() * 3000; pg.gain.value = 0.25 + Math.random() * 0.5;
      o.connect(f); f.connect(pg); pg.connect(master); o.start(t);
      timers.push(setTimeout(pop, 60 + Math.random() * 520));
    };
    timers.push(setTimeout(pop, 200));
  } else {
    const n = add(noise(c, "brown")), g = c.createGain(); g.gain.value = 0.7; n.connect(g); g.connect(master); n.start();
  }

  return {
    setVol: (v) => master.gain.setTargetAtTime(v * 0.6, c.currentTime, 0.15),
    stop: () => {
      timers.forEach(clearTimeout);
      master.gain.setTargetAtTime(0, c.currentTime, 0.2);
      setTimeout(() => { nodes.forEach((n) => { try { n.stop(); } catch {  } }); master.disconnect(); }, 900);
    },
  };
}
