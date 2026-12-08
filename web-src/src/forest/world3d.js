import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

const R = 9.5;
const POND = { x: 4.9, z: 3.0 };
const SITES = { cabin: { x: -2.2, z: -4.6, r: 1.8 }, fire: { x: 1.4, z: -3.2, r: 1.05 }, mill: { x: -6.2, z: 1.6, r: 1.35 } };
const FLAT = [SITES.cabin, SITES.fire, SITES.mill];
const PIX = Math.min(window.devicePixelRatio || 1, 2);

const mulberry = (seed) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const hash = (x, y) => { const h = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return h - Math.floor(h); };
const vnoise = (x, y) => {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const a = hash(xi, yi), b = hash(xi + 1, yi), c = hash(xi, yi + 1), d = hash(xi + 1, yi + 1);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
};
const C = (hex) => new THREE.Color(hex);
const lerp = THREE.MathUtils.lerp;

const PAL = {
  sun:       { grassA: "#79c65b", grassB: "#5fb04e", leaf: "#4caf50", leaf2: "#66bb6a", pine: "#2f8f5b", pine2: "#3aa86b", dry: 0, sky: ["#4fb2f6", "#cdeeff"], sun: "#fff1cf", si: 2.7, hemi: 0.85, fog: 0.012, cloud: "#ffffff", clouds: 5, sunc: "#ffe27a", rain: 0 },
  rain:      { grassA: "#4f9f55", grassB: "#3f8c4c", leaf: "#3b9a4a", leaf2: "#4caf5b", pine: "#25765a", pine2: "#2f8a66", dry: 0, sky: ["#62768c", "#b3c2d0"], sun: "#c8d6e5", si: 1.2, hemi: 0.95, fog: 0.03, cloud: "#7d8b9a", clouds: 8, sunc: "#cfd8e2", rain: 1 },
  mist:      { grassA: "#6fae6a", grassB: "#5c9c5f", leaf: "#58a55a", leaf2: "#6bb56b", pine: "#2f7d62", pine2: "#3a9170", dry: 0, sky: ["#8fa8bb", "#dfe8ee"], sun: "#ffffff", si: 1.6, hemi: 0.95, fog: 0.035, cloud: "#d9e2e9", clouds: 5, sunc: "#fff1b8", rain: 0.35 },
  dry:       { grassA: "#b9b25a", grassB: "#a3a650", leaf: "#9aa448", leaf2: "#b3b855", pine: "#6d8b4a", pine2: "#7d9a55", dry: 0.55, sky: ["#6fb0e6", "#f7dfb4"], sun: "#ffdfa0", si: 2.9, hemi: 0.72, fog: 0.012, cloud: "#fff7e8", clouds: 2, sunc: "#ffc85c", rain: 0 },
  drought:   { grassA: "#cfa766", grassB: "#bb9358", leaf: "#8f7a4a", leaf2: "#a28a55", pine: "#7a6a43", pine2: "#8d7b4e", dry: 1, sky: ["#e69a52", "#fbd9a0"], sun: "#ffb36b", si: 3.1, hemi: 0.62, fog: 0.02, cloud: "#f1d3a8", clouds: 0, sunc: "#ff8a3a", rain: 0 },
  unplanted: { grassA: "#8cc46a", grassB: "#7ab85c", leaf: "#5cb85c", leaf2: "#72c472", pine: "#3a9a64", pine2: "#47ad74", dry: 0, sky: ["#86c8f2", "#e8f6ff"], sun: "#fff6dc", si: 2.4, hemi: 0.85, fog: 0.012, cloud: "#ffffff", clouds: 2, sunc: "#fff3c4", rain: 0 },
};
const SEASONS = {
  classic: null,
  spring: { pal: { grassA: "#92dd78", grassB: "#7ad064", leaf: "#8fd68a", leaf2: "#f6a9cb" }, flake: "#ffc4de", size: 0.1, speed: 0.55, count: 120 },
  summer: { pal: { grassA: "#7bd04a", grassB: "#66c23c", leaf: "#43b244", leaf2: "#5fc957" }, flake: null },
  autumn: { pal: { grassA: "#c8ae4a", grassB: "#b49538", leaf: "#e0702a", leaf2: "#f2a63a", pine: "#476b3d", pine2: "#587f48" }, flake: "#e98a30", size: 0.16, speed: 0.8, count: 150 },
  winter: { pal: { grassA: "#edf3f7", grassB: "#dbe7ef", leaf: "#d3e0e8", leaf2: "#e6eef3", pine: "#2f6b55", pine2: "#3d7f68" }, flake: "#ffffff", size: 0.11, speed: 1.1, count: 260 },
};
export const SEASON_KEYS = Object.keys(SEASONS);
const NIGHT = { sky: ["#0a1330", "#26396f"], sun: "#8fa8ff", si: 0.95, hemi: 0.42, cloud: "#4b5a82" };

const SPOTS = {
  rabbit: { x: -3.2, z: 3.4, h: 1.25, a: "hop" }, bee: { x: -0.4, z: 1.3, h: 0.7, a: "hover", y: 1.4 }, butterfly: { x: 1.8, z: 1.7, h: 0.95, a: "flutter", y: 1.5 },
  hummingbird: { x: -4.7, z: 0.4, h: 0.95, a: "hover", y: 1.9 }, frog: { x: 3.3, z: 1.6, h: 0.85, a: "bob", pad: true }, koi: { x: POND.x, z: POND.z, h: 1.2, a: "swim" },
  deer: { x: -5.6, z: -1.4, h: 2.05, a: "bob" }, fox: { x: -1.6, z: 2.5, h: 1.3, a: "bob" }, bear: { x: 6.0, z: -2.2, h: 1.95, a: "bob" },
  wolf: { x: 2.6, z: -2.4, h: 1.4, a: "bob" }, squirrel: { x: -2.3, z: -1.1, h: 0.95, a: "bob" }, owl: { x: -6.4, z: -3.3, h: 1.0, a: "bob", y: 3.7 }, eagle: { x: 0, z: 0, h: 2.3, a: "glide" },
  ladybug: { x: 2.4, z: 0.6, h: 0.45, a: "bob" }, dragonfly: { x: POND.x + 0.4, z: POND.z - 0.4, h: 0.75, a: "hover", y: 1.1 }, mouse: { x: -1.2, z: 4.3, h: 0.6, a: "hop" },
  bluebird: { x: -4.0, z: -3.0, h: 0.8, a: "hover", y: 3.0 }, woodpecker: { x: -2.8, z: -2.2, h: 1.0, a: "bob", y: 2.4 }, hedgehog: { x: 1.2, z: 3.6, h: 0.75, a: "bob" },
  duck: { x: POND.x - 1.0, z: POND.z + 0.9, h: 0.8, a: "bob", pad: true }, heron: { x: POND.x + 1.8, z: POND.z - 0.6, h: 2.0, a: "bob", pad: true },
  turtle: { x: POND.x - 1.3, z: POND.z - 0.8, h: 0.55, a: "bob", pad: true }, otter: { x: POND.x + 0.3, z: POND.z + 1.4, h: 0.95, a: "bob", pad: true },
};
const FLOWER = ["#f06292", "#ffd54f", "#ba68c8", "#ff8a65", "#ffffff", "#7986cb", "#ff7043"];

export class ForestWorld {
  constructor(host, { onPick, reduceMotion = false } = {}) {
    this.host = host; this.onPick = onPick; this.reduce = reduceMotion;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(PIX);
    this.renderer.shadowMap.enabled = true; this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping; this.renderer.toneMappingExposure = 1.05;
    this.canvas = this.renderer.domElement; this.canvas.className = "scene3d-canvas"; this.canvas.tabIndex = 0;
    this.canvas.setAttribute("aria-label", "Your forest in 3D. Drag to look around, scroll to zoom, click an animal to meet it.");
    host.appendChild(this.canvas);

    this.scene = new THREE.Scene(); this.scene.fog = new THREE.FogExp2("#cdeeff", 0.012);
    this.camera = new THREE.PerspectiveCamera(40, 1, 0.1, 200); this.camera.position.set(14.5, 9.5, 16.5);
    this.controls = new OrbitControls(this.camera, this.canvas);
    Object.assign(this.controls, { enableDamping: true, dampingFactor: 0.07, enablePan: false, minDistance: 9, maxDistance: 30, minPolarAngle: 0.35, maxPolarAngle: 1.47, autoRotate: !reduceMotion, autoRotateSpeed: 0.45 });
    this.controls.target.set(0, 0.6, 0); this.goal = new THREE.Vector3(0, 0.6, 0); this.home = { pos: this.camera.position.clone(), target: this.goal.clone() };
    this.userAuto = !reduceMotion; this.lastTouch = 0;
    this.controls.addEventListener("start", () => { this.controls.autoRotate = false; this.lastTouch = performance.now(); });
    this.controls.addEventListener("end", () => { this.lastTouch = performance.now(); });

    this.state = "sun"; this.night = false; this.land = { trees: 4, flowers: 0, bushes: 0, pond: 0, level: 0 };
    this.unlocked = []; this.thirsty = []; this.picked = null; this.pondLvl = -1; this.pondR = 0;
    this.cur = this.target(); this.tt = 0; this.dirty = true; this.nightK = 0; this.waterK = 1; this.visible = true; this.t = 0;
    this.anims = []; this.glows = []; this.lights = []; this.animals = {}; this.images = {}; this.hover = null; this.paintClock = 0;

    this.rig = new THREE.Group(); this.scene.add(this.rig);
    this.mats(); this.lighting(); this.sky(); this.buildTerrain(); this.buildWater(); this.buildClouds(); this.buildWeather();
    this.props = new THREE.Group(); this.rig.add(this.props); this.rebuildProps();
    this.buildRing();

    this.ro = new ResizeObserver(() => this.resize()); this.ro.observe(host); this.resize();
    this.io = new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; }, { threshold: 0.01 }); this.io.observe(host);
    this.onDown = (e) => { this.down = { x: e.clientX, y: e.clientY }; };
    this.onUp = (e) => { if (this.down && Math.hypot(e.clientX - this.down.x, e.clientY - this.down.y) < 6) this.click(e); this.down = null; };
    this.onMove = (e) => this.hoverAt(e);
    this.canvas.addEventListener("pointerdown", this.onDown); this.canvas.addEventListener("pointerup", this.onUp); this.canvas.addEventListener("pointermove", this.onMove);
    this.clock = new THREE.Clock(); this.raf = requestAnimationFrame(() => this.loop());
  }

  target() {
    let p = PAL[this.state] || PAL.sun; const n = this.night, sz = SEASONS[this.season || "classic"];
    if (sz && sz.pal && p.dry < 0.3) p = { ...p, ...sz.pal };
    const t = { grassA: C(p.grassA), grassB: C(p.grassB), leaf: C(p.leaf), leaf2: C(p.leaf2), pine: C(p.pine), pine2: C(p.pine2), cloud: C(n ? NIGHT.cloud : p.cloud),
      sky0: C(n ? NIGHT.sky[0] : p.sky[0]), sky1: C(n ? NIGHT.sky[1] : p.sky[1]), sun: C(n ? NIGHT.sun : p.sun), sunc: C(p.sunc), si: n ? NIGHT.si : p.si, hemi: n ? NIGHT.hemi : p.hemi, fog: p.fog, dry: p.dry };
    return t;
  }
  setState(s) { this.state = PAL[s] ? s : "sun"; this.tg = this.target(); this.weatherK(); this.applyTrees(); }
  setSeason(k) { this.season = SEASONS[k] !== undefined ? k : "classic"; this.tg = this.target(); this.dirty = true; const f = SEASONS[this.season]; if (f?.flake && this.flakes) { this.flakes.material.color.set(f.flake); this.flakes.material.size = f.size; } }
  setNight(b) { this.night = !!b; this.tg = this.target(); }
  setLand(land) {
    const prevPond = this.land.pond; this.land = { ...this.land, ...land };
    if (this.land.pond !== prevPond || this.pondLvl !== this.land.pond) { this.buildTerrain(); this.buildWater(); }
    this.rebuildProps(); this.placeAnimals();
  }
  setAnimals(unlocked, thirsty) { this.unlocked = unlocked || []; this.thirsty = thirsty || []; this.syncAnimals(); }
  setPicked(id) {
    this.picked = id || null; const a = id && this.animals[id];
    if (a && a.root.visible) { this.goal.set(a.root.position.x, Math.max(0.8, a.root.position.y + a.sp.h * 0.4), a.root.position.z); this.controls.autoRotate = false; } else this.goal.copy(this.home.target);
  }
  snapLook() { this.tg = this.target(); for (const k of Object.keys(this.tg)) { if (this.tg[k]?.isColor) this.cur[k].copy(this.tg[k]); else this.cur[k] = this.tg[k]; } this.nightK = this.night ? 1 : 0; this.waterK = this.state === "drought" ? 0 : this.state === "dry" ? 0.72 : 1; this.dirty = true; }
  setAutoRotate(b) { this.userAuto = b; this.controls.autoRotate = b && !this.reduce; }
  resetView() { this.picked = null; this.goal.copy(this.home.target); this.flyTo = { pos: this.home.pos.clone(), k: 0 }; }

  mats() {
    const std = (color, o = {}) => new THREE.MeshStandardMaterial({ color, flatShading: true, roughness: 0.9, metalness: 0, ...o });
    this.m = { trunk: std("#6b4a2e"), leaf: std("#4caf50"), leaf2: std("#66bb6a"), pine: std("#2f8f5b"), pine2: std("#3aa86b"), bush: std("#4caf50"), tuft: std("#5fb04e", { side: THREE.DoubleSide }),
      rock: std("#9aa0a6"), rock2: std("#808890"), dirt: std("#8a6440"), cliff: std("#6f5f52"), wood: std("#b98a5b"), roof: std("#b4533c"), stone: std("#c9c4b8"), white: std("#f4f1e6"),
      mushCap: std("#e24b3b"), mushStem: std("#f1e8d6"), stem: std("#3f9a4f", { side: THREE.DoubleSide }), wilt: std("#8a6a3a"), cloud: new THREE.MeshStandardMaterial({ color: "#ffffff", emissive: "#ffffff", emissiveIntensity: 0.55, flatShading: true, roughness: 1, transparent: true, opacity: 0.95 }) };
    this.fl = FLOWER.map((c) => std(c, { roughness: 0.6 }));
  }

  lighting() {
    this.hemi = new THREE.HemisphereLight("#cfe9ff", "#6b5a3c", 0.85); this.scene.add(this.hemi);
    this.sunL = new THREE.DirectionalLight("#fff1cf", 2.7); this.sunL.position.set(9, 14, 7); this.sunL.castShadow = true;
    this.sunL.shadow.mapSize.set(2048, 2048); const sc = this.sunL.shadow.camera; Object.assign(sc, { left: -13, right: 13, top: 13, bottom: -13, near: 1, far: 50 }); this.sunL.shadow.bias = -0.0006; this.sunL.shadow.normalBias = 0.03;
    this.scene.add(this.sunL);
    this.tg = this.target(); this.cur = this.target();
  }

  sky() {
    const glow = (hex) => { const c = document.createElement("canvas"); c.width = c.height = 128; const g = c.getContext("2d"); const r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, hex); r.addColorStop(0.35, hex + "99"); r.addColorStop(1, hex + "00"); g.fillStyle = r; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); };
    this.sunMesh = new THREE.Mesh(new THREE.SphereGeometry(1.5, 24, 16), new THREE.MeshBasicMaterial({ color: "#ffe27a", fog: false })); this.sunMesh.position.set(24, 26, 6);
    this.sunGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow("#ffe27a"), transparent: true, depthWrite: false, fog: false, blending: THREE.AdditiveBlending })); this.sunGlow.scale.set(16, 16, 1); this.sunMesh.add(this.sunGlow);
    this.moon = new THREE.Mesh(new THREE.SphereGeometry(1.3, 24, 16), new THREE.MeshBasicMaterial({ color: "#f4f1de", fog: false })); this.moon.position.set(-22, 24, -14);
    const mg = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow("#cfd8ff"), transparent: true, depthWrite: false, fog: false, blending: THREE.AdditiveBlending })); mg.scale.set(11, 11, 1); this.moon.add(mg);
    this.scene.add(this.sunMesh, this.moon);
    const r = mulberry(3), n = 420, a = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { const th = r() * Math.PI * 2, ph = Math.acos(r() * 0.9 + 0.08), rad = 70; a[i * 3] = rad * Math.sin(ph) * Math.cos(th); a[i * 3 + 1] = rad * Math.cos(ph); a[i * 3 + 2] = rad * Math.sin(ph) * Math.sin(th); }
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(a, 3));
    this.stars = new THREE.Points(g, new THREE.PointsMaterial({ color: "#ffffff", size: 0.42, transparent: true, opacity: 0, fog: false, depthWrite: false })); this.scene.add(this.stars);
  }

  heightAt(x, z) {
    const r = Math.hypot(x, z), edge = 1 - smooth(R - 2.8, R, r);
    let h = ((vnoise(x * 0.26 + 3.1, z * 0.26 + 7.7) - 0.5) * 1.5 + (vnoise(x * 0.75, z * 0.75) - 0.5) * 0.4 + 0.25) * edge;
    if (this.pondR > 0) { const d = Math.hypot(x - POND.x, z - POND.z) / this.pondR; h = lerp(h, -0.58, 1 - smooth(0.78, 1.45, d)); }
    for (const s of FLAT) { const d = Math.hypot(x - s.x, z - s.z) / s.r; if (d < 1) h = lerp(h, 0.14, 1 - smooth(0.5, 1, d)); }
    return h;
  }

  buildTerrain() {
    this.pondLvl = this.land.pond; this.pondR = this.land.pond > 1 ? 2.9 : this.land.pond > 0 ? 2.15 : 0;
    if (this.terrain) { this.rig.remove(this.terrain); this.terrain.geometry.dispose(); }
    const rings = 36, seg = 84, pos = [], idx = [];
    pos.push(0, this.heightAt(0, 0), 0);
    for (let i = 1; i <= rings; i++) { const rr = (R * i) / rings; for (let j = 0; j < seg; j++) { const a = (j / seg) * Math.PI * 2, x = Math.cos(a) * rr, z = Math.sin(a) * rr; pos.push(x, i === rings ? 0 : this.heightAt(x, z), z); } }
    for (let j = 0; j < seg; j++) idx.push(0, 1 + ((j + 1) % seg), 1 + j);
    for (let i = 1; i < rings; i++) for (let j = 0; j < seg; j++) {
      const a = 1 + (i - 1) * seg + j, b = 1 + (i - 1) * seg + ((j + 1) % seg), c = 1 + i * seg + j, d = 1 + i * seg + ((j + 1) % seg); idx.push(a, b, c, b, d, c);
    }
    let g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g = g.toNonIndexed(); g.computeVertexNormals();
    g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 3), 3));
    this.terrain = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ vertexColors: true, flatShading: true, roughness: 0.95 })); this.terrain.receiveShadow = true; this.rig.add(this.terrain);
    this.paintTerrain();
    if (!this.under) {
      this.under = new THREE.Group();
      const side = new THREE.Mesh(new THREE.CylinderGeometry(R + 0.02, R * 0.88, 1.7, 84, 3, true), this.m.dirt); side.position.y = -0.85; side.receiveShadow = true; this.under.add(side);
      const cone = new THREE.ConeGeometry(R * 0.88, 6.4, 20, 6), p = cone.attributes.position, rj = mulberry(5);
      for (let i = 0; i < p.count; i++) { const y = p.getY(i); if (y > -3.1) { p.setX(i, p.getX(i) * (1 + (rj() - 0.5) * 0.18)); p.setZ(i, p.getZ(i) * (1 + (rj() - 0.5) * 0.18)); } }
      cone.computeVertexNormals(); const bottom = new THREE.Mesh(cone, this.m.cliff); bottom.rotation.x = Math.PI; bottom.position.y = -1.7 - 3.2; this.under.add(bottom);
      this.floaters = [];
      [[-6.5, -5.2, 1.6, 0.5], [5.6, -6.2, 2.2, 0.35], [1.2, -8.5, 1.8, 0.28], [-2.5, -7.6, 3, 0.4]].forEach(([x, y0, z, s], i) => { const f = new THREE.Mesh(new THREE.IcosahedronGeometry(s, 0), this.m.cliff); f.position.set(x * 0.7, y0, z - 1); f.userData = { y0, ph: i * 1.7 }; f.castShadow = true; this.under.add(f); this.floaters.push(f); });
      this.rig.add(this.under);
    }
  }

  paintTerrain() {
    const g = this.terrain.geometry, p = g.attributes.position, col = g.attributes.color, a = this.cur.grassA, b = this.cur.grassB, tmp = new THREE.Color(), sand = C("#cdb680"), mud = C("#8f7249"), rim = C("#7a5c3a"), dry = this.cur.dry;
    for (let i = 0; i < p.count; i += 3) {
      const cx = (p.getX(i) + p.getX(i + 1) + p.getX(i + 2)) / 3, cz = (p.getZ(i) + p.getZ(i + 1) + p.getZ(i + 2)) / 3, cy = (p.getY(i) + p.getY(i + 1) + p.getY(i + 2)) / 3;
      tmp.copy(a).lerp(b, vnoise(cx * 0.9, cz * 0.9)); tmp.offsetHSL(0, 0, (vnoise(cx * 2.2 + 9, cz * 2.2) - 0.5) * 0.06 + (cy > 0.35 ? 0.04 : 0));
      if (this.pondR > 0) { const d = Math.hypot(cx - POND.x, cz - POND.z) / this.pondR; if (d < 1.4) tmp.lerp(d < 1 ? mud : sand, 0.85 * (1 - smooth(1, 1.4, d)) + (d < 1 ? 0.15 : 0)); }
      const r = Math.hypot(cx, cz); if (r > R - 0.7) tmp.lerp(rim, smooth(R - 0.7, R, r) * 0.7);
      if (dry > 0.7) tmp.lerp(mud, (vnoise(cx * 3.1, cz * 3.1) > 0.62 ? 0.22 : 0) * dry);
      for (let k = 0; k < 3; k++) col.setXYZ(i + k, tmp.r, tmp.g, tmp.b);
    }
    col.needsUpdate = true;
  }

  buildWater() {
    ["water", "mudDisc", "ripples"].forEach((k) => { if (this[k]) { this.rig.remove(this[k]); this[k].traverse?.((o) => { o.geometry?.dispose(); }); this[k] = null; } });
    if (!this.pondR) return;
    this.water = new THREE.Mesh(new THREE.CircleGeometry(this.pondR * 1.02, 48), new THREE.MeshStandardMaterial({ color: "#46a6e8", roughness: 0.12, metalness: 0.15, transparent: true, opacity: 0.86, flatShading: true }));
    this.water.rotation.x = -Math.PI / 2; this.water.position.set(POND.x, -0.2, POND.z); this.water.receiveShadow = true; this.rig.add(this.water);
    this.mudDisc = new THREE.Mesh(new THREE.CircleGeometry(this.pondR * 0.98, 32), new THREE.MeshStandardMaterial({ color: "#8a6a44", roughness: 1, flatShading: true })); this.mudDisc.rotation.x = -Math.PI / 2; this.mudDisc.position.set(POND.x, -0.5, POND.z); this.rig.add(this.mudDisc);
    this.ripples = new THREE.Group(); for (let i = 0; i < 5; i++) { const r = new THREE.Mesh(new THREE.RingGeometry(0.9, 1, 28), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0, depthWrite: false })); r.rotation.x = -Math.PI / 2; r.userData = { ph: i / 5, x: 0, z: 0 }; this.ripples.add(r); }
    this.ripples.position.set(POND.x, -0.17, POND.z); this.rig.add(this.ripples);
  }

  buildClouds() {
    this.cloudRing = new THREE.Group(); this.clouds = []; const r = mulberry(8);
    for (let i = 0; i < 8; i++) {
      const c = new THREE.Group(); const n = 3 + Math.floor(r() * 3);
      for (let k = 0; k < n; k++) { const s = 1.1 + r() * 1.1, m = new THREE.Mesh(new THREE.IcosahedronGeometry(s, 1), this.m.cloud); m.position.set((k - n / 2) * 1.3, r() * 0.5, (r() - 0.5) * 1.2); m.scale.y = 0.7; c.add(m); }
      const ang = (i / 8) * Math.PI * 2 + r() * 0.4, rad = 12 + r() * 5; c.scale.setScalar(0.8); c.position.set(Math.cos(ang) * rad, 8.5 + r() * 3.5, Math.sin(ang) * rad); c.userData = { k: i }; this.cloudRing.add(c); this.clouds.push(c);
    }
    this.scene.add(this.cloudRing);
  }
  buildWeather() {
    const n = 560, a = new Float32Array(n * 6), r = mulberry(21); this.rainSpeed = new Float32Array(n);
    for (let i = 0; i < n; i++) { const ang = r() * Math.PI * 2, rad = Math.sqrt(r()) * 13, x = Math.cos(ang) * rad, z = Math.sin(ang) * rad, y = r() * 11; a.set([x, y, z, x - 0.12, y - 0.55, z], i * 6); this.rainSpeed[i] = 0.8 + r() * 0.5; }
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(a, 3));
    this.rain = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: "#d8e8f8", transparent: true, opacity: 0.6, depthWrite: false })); this.rain.frustumCulled = false; this.scene.add(this.rain); this.rainN = n;
    const mk = (count, color, size, additive) => { const p = new Float32Array(count * 3), rr = mulberry(count); for (let i = 0; i < count; i++) p.set([(rr() - 0.5) * 18, rr() * 4, (rr() - 0.5) * 18], i * 3); const gg = new THREE.BufferGeometry(); gg.setAttribute("position", new THREE.BufferAttribute(p, 3)); const pts = new THREE.Points(gg, new THREE.PointsMaterial({ color, size, transparent: true, opacity: 0, depthWrite: false, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending })); pts.frustumCulled = false; this.scene.add(pts); return pts; };
    this.flakes = mk(260, "#ffffff", 0.11, false); this.flakes.geometry.attributes.position.array.forEach((v, i) => { if (i % 3 === 1) this.flakes.geometry.attributes.position.array[i] = (i * 7.3) % 9; });
    this.dust = mk(90, "#e6c79a", 0.09, false); this.flies = mk(46, "#ffee88", 0.2, true);
    this.cracks = (() => { const rr = mulberry(13), v = []; for (let i = 0; i < 26; i++) { let x = (rr() - 0.5) * 16, z = (rr() - 0.5) * 16, ang = rr() * 6.28; for (let k = 0; k < 5; k++) { const nx = x + Math.cos(ang) * (0.4 + rr() * 0.5), nz = z + Math.sin(ang) * (0.4 + rr() * 0.5); if (Math.hypot(x, z) < R - 1 && Math.hypot(nx, nz) < R - 1) v.push(x, this.heightAt(x, z) + 0.03, z, nx, this.heightAt(nx, nz) + 0.03, nz); x = nx; z = nz; ang += (rr() - 0.5) * 1.2; } } const gg = new THREE.BufferGeometry(); gg.setAttribute("position", new THREE.Float32BufferAttribute(v, 3)); const l = new THREE.LineSegments(gg, new THREE.LineBasicMaterial({ color: "#5d4328", transparent: true, opacity: 0 })); this.rig.add(l); return l; })();
    this.weatherK();
  }
  weatherK() { const p = PAL[this.state]; this.rainTarget = p.rain; this.dustTarget = this.state === "drought" ? 0.7 : this.state === "dry" ? 0.25 : 0; this.cloudN = p.clouds; }

  spots() { return Object.entries(SPOTS).filter(([k]) => !["bee", "butterfly", "hummingbird", "eagle", "koi"].includes(k)).map(([, s]) => s); }
  free(x, z, minD = 1.2) {
    if (Math.hypot(x - POND.x, z - POND.z) < 3.0 + minD * 0.5) return false;
    if (FLAT.some((s) => Math.hypot(x - s.x, z - s.z) < s.r + 0.5)) return false;
    if (this.spots().some((s) => Math.hypot(x - s.x, z - s.z) < 1.3)) return false;
    return Math.hypot(x, z) < R - 1.3;
  }
  scatter(seed, count, { minD = 1.2, rMin = 0, rMax = R - 1.6, ok = () => true } = {}) {
    const r = mulberry(seed), out = []; let guard = 0;
    while (out.length < count && guard++ < 3000) {
      const ang = r() * Math.PI * 2, rad = rMin + Math.sqrt(r()) * (rMax - rMin), x = Math.cos(ang) * rad, z = Math.sin(ang) * rad;
      if (!this.free(x, z, minD) || !ok(x, z) || out.some((o) => Math.hypot(o.x - x, o.z - z) < minD)) continue;
      out.push({ x, z, r: r(), r2: r() });
    }
    return out;
  }

  rebuildProps() {
    this.props.traverse((o) => { o.geometry?.dispose?.(); });
    this.props.clear(); this.anims = []; this.glows = []; this.lights.forEach((l) => l.parent?.remove(l)); this.lights = []; this.treeList = [];
    const L = this.land, put = (obj, x, z, dy = 0) => { obj.position.set(x, this.heightAt(x, z) + dy, z); this.props.add(obj); return obj; };
    const trunkG = new THREE.CylinderGeometry(0.11, 0.16, 1, 6), coneG = new THREE.ConeGeometry(1, 1, 7), blobG = new THREE.IcosahedronGeometry(1, 0); [trunkG, coneG, blobG].forEach((g) => { g.userData = { shared: true }; });
    const cast = (o) => { o.traverse((m) => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } }); return o; };

    const treeSpots = this.scatter(7, 40, { minD: 1.55, rMin: 2.4, ok: (x, z) => !(x > -6 && x < 1 && z > 1.8 && z < 5.6 && hash(x, z) < 0.86) });
    treeSpots.slice(0, L.trees).forEach((s, i) => {
      const t = new THREE.Group(), sc = 0.78 + s.r * 0.55, pine = s.r2 < 0.36, canopy = new THREE.Group();
      const trunk = new THREE.Mesh(trunkG, this.m.trunk); trunk.scale.set(1, pine ? 1 : 1.25, 1); trunk.position.y = pine ? 0.5 : 0.62; t.add(trunk);
      if (pine) [[0.95, 1.0, 1.15, "pine"], [0.72, 0.95, 1.75, "pine2"], [0.5, 0.9, 2.3, "pine"]].forEach(([r, h, y, m]) => { const c = new THREE.Mesh(coneG, this.m[m]); c.scale.set(r, h, r); c.position.y = y; canopy.add(c); });
      else [[0.95, 1.75, 0, 0], [0.7, 1.45, 0.62, 0.15], [0.62, 1.5, -0.55, -0.2], [0.55, 2.2, 0.05, 0.05]].forEach(([r, y, x, z], k) => { const b = new THREE.Mesh(blobG, this.m[k % 2 ? "leaf2" : "leaf"]); b.scale.set(r, r * 0.92, r); b.position.set(x, y, z); canopy.add(b); });
      t.add(canopy); t.scale.setScalar(sc); t.rotation.y = s.r2 * 6; t.userData = { canopy, ph: i * 1.3, sc }; this.treeList.push(t); put(cast(t), s.x, s.z);
    });
    { const t = new THREE.Group(), trunk = new THREE.Mesh(trunkG, this.m.trunk), canopy = new THREE.Group(); trunk.scale.set(2.3, 3.4, 2.3); trunk.position.y = 1.7; t.add(trunk);
      [[2.0, 4.1, 0, 0, "leaf"], [1.5, 3.7, 1.4, 0.5, "leaf2"], [1.45, 3.7, -1.4, -0.4, "leaf"], [1.2, 5.0, 0.2, 0.3, "leaf2"]].forEach(([r, y, x, z, m]) => { const b = new THREE.Mesh(blobG, this.m[m]); b.scale.set(r, r * 0.9, r); b.position.set(x, y, z); canopy.add(b); });
      t.add(canopy); t.userData = { canopy, ph: 0.4, sc: 1, big: true }; this.treeList.push(t); put(cast(t), -6.4, -3.3); }
    this.applyTrees();

    this.scatter(9, 16, { minD: 0.9, rMin: 1.5 }).slice(0, L.bushes).forEach((s) => { const g = new THREE.Group(); for (let k = 0; k < 3; k++) { const b = new THREE.Mesh(blobG, this.m.bush); const q = 0.32 + s.r * 0.22 - k * 0.04; b.scale.set(q, q * 0.8, q); b.position.set((k - 1) * 0.3, q * 0.6, (k % 2) * 0.12); g.add(b); } put(cast(g), s.x, s.z); });
    this.scatter(11, 14, { minD: 1, rMin: 1 }).slice(0, L.rocks || 0).forEach((s) => { const m = new THREE.Mesh(new THREE.DodecahedronGeometry(0.28 + s.r * 0.3, 0), s.r2 > 0.5 ? this.m.rock : this.m.rock2); m.scale.y = 0.65; m.rotation.set(s.r * 3, s.r2 * 6, 0); put(cast(m), s.x, s.z, 0.1); });
    this.scatter(15, 14, { minD: 0.7, rMin: 2.5 }).slice(0, L.mushrooms || 0).forEach((s) => { const g = new THREE.Group(); const st = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.07, 0.2, 6), this.m.mushStem); st.position.y = 0.1; const cap = new THREE.Mesh(new THREE.SphereGeometry(0.16, 8, 6, 0, Math.PI * 2, 0, Math.PI / 2), this.m.mushCap); cap.position.y = 0.19; g.add(st, cap); g.scale.setScalar(0.8 + s.r * 0.7); put(cast(g), s.x, s.z); });
    this.flowerList = []; this.scatter(21, 34, { minD: 0.42, rMin: 0.8, ok: (x, z) => x > -6.4 && x < 2.8 && z > 0.6 && z < 6.3 || hash(x, z) > 0.75 }).slice(0, L.flowers).forEach((s, i) => {
      const f = new THREE.Group(), hgt = 0.35 + s.r * 0.25, st = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.018, hgt, 4), this.m.stem), head = new THREE.Mesh(new THREE.DodecahedronGeometry(0.075, 0), this.fl[i % this.fl.length]);
      st.position.y = hgt / 2; head.position.y = hgt + 0.03; f.add(st, head); f.userData = { head, st, hgt, ph: i }; this.flowerList.push(f); put(f, s.x, s.z);
    });
    this.applyTrees();

    if (L.cabin) this.addCabin(put, cast); if (L.campfire) this.addFire(put); if (L.windmill) this.addMill(put, cast);
    if (L.path) this.addPath(put); if (L.bridge && this.pondR) this.addBridge(cast); if (L.boat && this.pondR) this.addBoat(cast);
    if (L.lanterns) this.addLanterns(L.lanterns, put, cast); if (L.flags) this.addFlags(L.flags, put); if (L.balloon) this.addBalloon(cast);
    this.glowClock();
  }

  applyTrees() {
    const dry = this.tg ? this.tg.dry : 0, f = 1 - 0.55 * dry;
    (this.treeList || []).forEach((t) => t.userData.canopy.scale.setScalar(t.userData.big ? 1 - 0.5 * dry : f));
    (this.flowerList || []).forEach((fl) => { const w = dry > 0.8, d = dry > 0.3; fl.userData.head.scale.setScalar(w ? 0.55 : d ? 0.85 : 1); fl.userData.head.material = w ? this.m.wilt : fl.userData.head.material; });
    if (this.flowerList?.length && dry <= 0.8) this.flowerList.forEach((fl, i) => { fl.userData.head.material = this.fl[i % this.fl.length]; });
  }

  addCabin(put, cast) {
    const g = new THREE.Group(), walls = new THREE.Mesh(new THREE.BoxGeometry(2, 1.25, 1.6), this.m.wood); walls.position.y = 0.62;
    const roof = new THREE.Mesh(new THREE.ConeGeometry(1.75, 1, 4), this.m.roof); roof.rotation.y = Math.PI / 4; roof.scale.set(1.1, 1, 0.9); roof.position.y = 1.7;
    const door = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.75, 0.06), new THREE.MeshStandardMaterial({ color: "#6b4a2e" })); door.position.set(-0.35, 0.38, 0.82);
    const winM = new THREE.MeshStandardMaterial({ color: "#b8dcf5", emissive: "#ffcf7a", emissiveIntensity: 0 }); this.glows.push([winM, 1.6]);
    const win = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.38, 0.06), winM); win.position.set(0.55, 0.75, 0.82);
    const chim = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.7, 0.3), this.m.stone); chim.position.set(0.65, 2.0, -0.2);
    g.add(walls, roof, door, win, chim); g.rotation.y = 0.5; put(cast(g), SITES.cabin.x, SITES.cabin.z, 0);
    const smoke = []; for (let i = 0; i < 6; i++) { const s = new THREE.Mesh(new THREE.IcosahedronGeometry(0.16, 0), new THREE.MeshBasicMaterial({ color: "#d9dde2", transparent: true, opacity: 0.5, depthWrite: false })); s.userData = { ph: i / 6 }; g.add(s); smoke.push(s); }
    this.anims.push((t) => smoke.forEach((s) => { const k = (t * 0.22 + s.userData.ph) % 1; s.position.set(0.65 + Math.sin(k * 6 + s.userData.ph * 9) * 0.18 + k * 0.45, 2.4 + k * 1.7, -0.2); s.scale.setScalar(0.5 + k * 1.6); s.material.opacity = 0.5 * (1 - k); }));
  }
  addFire(put) {
    const g = new THREE.Group();
    for (let i = 0; i < 7; i++) { const s = new THREE.Mesh(new THREE.DodecahedronGeometry(0.13, 0), this.m.rock2); const a = (i / 7) * 6.28; s.position.set(Math.cos(a) * 0.42, 0.06, Math.sin(a) * 0.42); g.add(s); }
    for (let i = 0; i < 3; i++) { const l = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.6, 6), this.m.trunk); l.rotation.z = Math.PI / 2; l.rotation.y = i * 1.05; l.position.y = 0.1; g.add(l); }
    const fm = new THREE.MeshBasicMaterial({ color: "#ff9a2e" }), flame = new THREE.Mesh(new THREE.ConeGeometry(0.2, 0.55, 6), fm), inner = new THREE.Mesh(new THREE.ConeGeometry(0.11, 0.35, 6), new THREE.MeshBasicMaterial({ color: "#ffe27a" }));
    flame.position.y = 0.38; inner.position.y = 0.3; g.add(flame, inner);
    const pl = new THREE.PointLight("#ff9a4a", 0, 7, 1.6); pl.position.set(0, 0.7, 0); g.add(pl); this.lights.push(pl); this.fireLight = pl;
    put(g, SITES.fire.x, SITES.fire.z, 0.02); this.anims.push((t) => { const f = 1 + Math.sin(t * 14) * 0.12 + Math.sin(t * 23) * 0.08; flame.scale.set(1, f, 1); inner.scale.set(1, 1.1 - (f - 1), 1); pl.intensity = (0.8 + this.nightK * 14) * (0.9 + (f - 1)); });
  }
  addMill(put, cast) {
    const g = new THREE.Group(), tower = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.85, 2.6, 8), this.m.white); tower.position.y = 1.3;
    const cap = new THREE.Mesh(new THREE.ConeGeometry(0.75, 0.8, 8), this.m.roof); cap.position.y = 2.95;
    const hub = new THREE.Group(); hub.position.set(0, 2.55, 0.75); const hubM = new THREE.Mesh(new THREE.SphereGeometry(0.14, 8, 6), this.m.trunk); hub.add(hubM);
    for (let i = 0; i < 4; i++) { const b = new THREE.Mesh(new THREE.BoxGeometry(0.28, 1.6, 0.04), this.m.wood); b.position.y = 0.85; const arm = new THREE.Group(); arm.rotation.z = (i * Math.PI) / 2; arm.add(b); hub.add(arm); }
    g.add(tower, cap, hub); g.rotation.y = 0.9; put(cast(g), SITES.mill.x, SITES.mill.z, 0); this.anims.push((t) => { hub.rotation.z = t * (this.state === "rain" ? 1.6 : 0.7); });
  }
  addPath(put) {
    const pts = [[SITES.cabin.x + 0.5, SITES.cabin.z + 1.3], [-1.1, -2.6], [0.2, -2.7], [SITES.fire.x - 0.5, SITES.fire.z + 0.2], [2.4, -1.4], [3.1, -0.2], [3.9, 0.9]];
    for (let i = 0; i < pts.length - 1; i++) for (let k = 0; k < 3; k++) { const f = k / 3, x = lerp(pts[i][0], pts[i + 1][0], f) + (hash(i, k) - 0.5) * 0.2, z = lerp(pts[i][1], pts[i + 1][1], f); if (Math.hypot(x - POND.x, z - POND.z) < this.pondR + 0.2) continue; const s = new THREE.Mesh(new THREE.CylinderGeometry(0.2 + hash(k, i) * 0.08, 0.22, 0.07, 7), this.m.stone); s.receiveShadow = true; put(s, x, z, 0.02); }
  }
  addBridge(cast) {
    const g = new THREE.Group(), len = this.pondR * 2.35;
    for (let i = 0; i < 12; i++) { const p = new THREE.Mesh(new THREE.BoxGeometry(len / 11, 0.07, 0.8), this.m.wood); const u = i / 11 - 0.5; p.position.set(u * len, 0.18 + Math.cos(u * 2.4) * 0.2 - 0.18, 0); p.rotation.z = -u * 0.5; g.add(p); }
    for (const s of [-1, 1]) { const rail = new THREE.Mesh(new THREE.BoxGeometry(len, 0.05, 0.05), this.m.trunk); rail.position.set(0, 0.62, s * 0.4); g.add(rail); for (const e of [-0.5, 0.5]) { const post = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.5, 0.07), this.m.trunk); post.position.set(e * len * 0.96, 0.36, s * 0.4); g.add(post); } }
    g.position.set(POND.x, 0.05, POND.z - 0.1); g.rotation.y = 0.12; cast(g); this.props.add(g);
  }
  addBoat(cast) {
    const g = new THREE.Group(), hull = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.18, 0.38), this.m.wood), mast = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.9, 4), this.m.trunk), sail = new THREE.Mesh(new THREE.ConeGeometry(0.34, 0.75, 3), this.m.white);
    mast.position.y = 0.55; sail.position.set(0.1, 0.58, 0); sail.rotation.set(0, 0, 0); sail.scale.z = 0.12; g.add(hull, mast, sail); cast(g); this.props.add(g);
    this.anims.push((t) => { const a = t * 0.25; g.position.set(POND.x + Math.cos(a) * this.pondR * 0.5, -0.12 + Math.sin(t * 1.6) * 0.03, POND.z + Math.sin(a) * this.pondR * 0.38); g.rotation.set(0, -a + Math.PI, Math.sin(t * 1.4) * 0.06); g.visible = this.waterK > 0.5; });
  }
  addLanterns(n, put, cast) {
    const spots = [[-0.4, -2.2], [3.3, -1.0], [-4.1, -2.2], [-2.8, 0.7], [1.0, 1.0], [-5.2, 3.2]].slice(0, n);
    spots.forEach(([x, z], i) => { const g = new THREE.Group(), post = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 1.1, 6), this.m.trunk); post.position.y = 0.55; const lm = new THREE.MeshStandardMaterial({ color: "#ffe9b0", emissive: "#ffcf6a", emissiveIntensity: 0.15 }); this.glows.push([lm, 3]); const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.26, 0.2), lm); lamp.position.y = 1.2; const cap = new THREE.Mesh(new THREE.ConeGeometry(0.17, 0.14, 4), this.m.roof); cap.position.y = 1.4; cap.rotation.y = Math.PI / 4; g.add(post, lamp, cap);
      if (i < 3) { const pl = new THREE.PointLight("#ffcf7a", 0, 5, 1.8); pl.position.y = 1.2; g.add(pl); this.lights.push(pl); this.anims.push(() => { pl.intensity = this.nightK * 5; }); }
      put(cast(g), x, z); });
  }
  addFlags(n, put) {
    const cols = ["#ef4444", "#f59e0b", "#22c55e", "#3b82f6", "#a855f7", "#ec4899"];
    for (let i = 0; i < n; i++) { const a = 0.55 + i * 0.42, x = Math.cos(a) * 7.6, z = Math.sin(a) * 7.6 - 0.2; const g = new THREE.Group(), pole = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 1.5, 5), this.m.trunk); pole.position.y = 0.75; const fl = new THREE.Mesh(new THREE.PlaneGeometry(0.55, 0.34), new THREE.MeshStandardMaterial({ color: cols[i % 6], side: THREE.DoubleSide, flatShading: true })); fl.position.set(0.28, 1.3, 0); g.add(pole, fl); put(g, x, z); this.anims.push((t) => { fl.rotation.y = Math.sin(t * 3 + i) * 0.3; fl.scale.x = 0.9 + Math.sin(t * 5 + i) * 0.1; }); }
  }
  addBalloon(cast) {
    const g = new THREE.Group(), cols = ["#ef4444", "#fbbf24", "#3b82f6", "#22c55e"];
    for (let i = 0; i < 4; i++) { const m = new THREE.Mesh(new THREE.SphereGeometry(1.2, 10, 8, (i * Math.PI) / 2, Math.PI / 2), new THREE.MeshStandardMaterial({ color: cols[i], flatShading: true, side: THREE.DoubleSide })); m.scale.y = 1.15; g.add(m); }
    const basket = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.35, 0.5), this.m.wood); basket.position.y = -2; g.add(basket); for (const [x, z] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) { const r = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.01, 1.8, 3), this.m.trunk); r.position.set(x * 0.2, -1.1, z * 0.2); g.add(r); }
    g.scale.setScalar(0.9); cast(g); this.props.add(g); this.anims.push((t) => { const a = t * 0.08 + 1; g.position.set(Math.cos(a) * 13, 9 + Math.sin(t * 0.6) * 0.4, Math.sin(a) * 13); g.rotation.y = -a; });
  }
  glowClock() { this.glows.forEach(([m, k]) => { m.emissiveIntensity = 0.1 + this.nightK * k; }); }

  setImages(map) { this.images = map; this.placeAnimals(); }
  placeAnimals() {
    Object.entries(this.images).forEach(([id, canvas]) => {
      if (this.animals[id] || !SPOTS[id]) return;
      const sp = SPOTS[id], tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
      const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.25, side: THREE.DoubleSide, fog: false }), mesh = new THREE.Mesh(new THREE.PlaneGeometry(sp.h * 1.4, sp.h * 1.4), mat);
      mesh.userData = { id }; const root = new THREE.Group(); root.add(mesh);
      const shadow = new THREE.Mesh(new THREE.CircleGeometry(sp.h * 0.36, 18), new THREE.MeshBasicMaterial({ color: "#000", transparent: true, opacity: 0.28, depthWrite: false })); shadow.rotation.x = -Math.PI / 2; root.add(shadow);
      const drop = new THREE.Mesh(new THREE.PlaneGeometry(0.34, 0.42), new THREE.MeshBasicMaterial({ map: this.dropTex(), transparent: true, depthWrite: false })); drop.visible = false; root.add(drop);
      this.rig.add(root); this.animals[id] = { id, sp, root, mesh, mat, shadow, drop, appear: 0, hov: 0, ph: id.length * 1.7 };
    });
    this.syncAnimals();
  }
  dropTex() { if (this._drop) return this._drop; const c = document.createElement("canvas"); c.width = 64; c.height = 80; const g = c.getContext("2d"); g.fillStyle = "#5eb6f4"; g.beginPath(); g.moveTo(32, 4); g.quadraticCurveTo(8, 38, 12, 54); g.arc(32, 54, 20, Math.PI, 0, true); g.quadraticCurveTo(56, 38, 32, 4); g.fill(); g.fillStyle = "rgba(255,255,255,.5)"; g.beginPath(); g.ellipse(24, 50, 4, 8, 0.4, 0, 6.3); g.fill(); this._drop = new THREE.CanvasTexture(c); this._drop.colorSpace = THREE.SRGBColorSpace; return this._drop; }
  syncAnimals() { Object.values(this.animals).forEach((a) => { a.want = this.unlocked.includes(a.id); a.thirst = this.thirsty.includes(a.id); }); }
  buildRing() { this.ring = new THREE.Mesh(new THREE.RingGeometry(0.55, 0.7, 40), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.9, depthWrite: false, side: THREE.DoubleSide })); this.ring.rotation.x = -Math.PI / 2; this.ring.visible = false; this.rig.add(this.ring); }

  pick(e) {
    const r = this.canvas.getBoundingClientRect(), v = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    const rc = new THREE.Raycaster(); rc.setFromCamera(v, this.camera);
    const meshes = Object.values(this.animals).filter((a) => a.appear > 0.5).map((a) => a.mesh), hit = rc.intersectObjects(meshes, false)[0];
    return hit ? hit.object.userData.id : null;
  }
  click(e) { const id = this.pick(e); if (id) { this.setPicked(id === this.picked ? null : id); this.onPick?.(id); } }
  hoverAt(e) { if (e.buttons) return; const id = this.pick(e); if (id !== this.hover) { this.hover = id; this.canvas.style.cursor = id ? "pointer" : "grab"; } }

  resize() { const w = this.host.clientWidth || 800, h = this.host.clientHeight || 440; this.renderer.setSize(w, h, false); this.camera.aspect = w / h; this.camera.fov = w / h < 1.2 ? 52 : 40; this.camera.updateProjectionMatrix(); }

  loop() {
    this.raf = requestAnimationFrame(() => this.loop());
    if (!this.visible || document.hidden) { this.clock.getDelta(); return; }
    const dt = Math.min(0.05, this.clock.getDelta()); this.t += dt; const t = this.t, ease = 1 - Math.exp(-dt * 2.6);
    const c = this.cur, g = this.tg; let moving = false;
    for (const k of ["grassA", "grassB", "leaf", "leaf2", "pine", "pine2", "cloud", "sky0", "sky1", "sun", "sunc"]) { const before = c[k].getHex(); c[k].lerp(g[k], ease); if (c[k].getHex() !== before) moving = true; }
    for (const k of ["si", "hemi", "fog", "dry"]) { const nv = lerp(c[k], g[k], ease); if (Math.abs(nv - c[k]) > 1e-4) moving = true; c[k] = nv; }
    this.nightK = lerp(this.nightK, this.night ? 1 : 0, ease); this.waterK = lerp(this.waterK, this.state === "drought" ? 0 : this.state === "dry" ? 0.72 : 1, ease);
    if (moving || this.dirty || Math.abs(this.nightK - (this.night ? 1 : 0)) > 0.01) {
      this.m.leaf.color.copy(c.leaf); this.m.leaf2.color.copy(c.leaf2); this.m.bush.color.copy(c.leaf); this.m.pine.color.copy(c.pine); this.m.pine2.color.copy(c.pine2); this.m.tuft.color.copy(c.grassB);
      this.m.cloud.color.copy(c.cloud); this.m.cloud.emissive.copy(c.cloud); this.hemi.intensity = c.hemi; this.hemi.color.copy(c.sky1); this.sunL.color.copy(c.sun); this.sunL.intensity = c.si; this.scene.fog.color.copy(c.sky1); this.scene.fog.density = c.fog; this.sunMesh.material.color.copy(c.sunc);
      this.host.style.background = `linear-gradient(180deg, #${c.sky0.getHexString()} 0%, #${c.sky1.getHexString()} 100%)`;
      this.paintClock += dt; if (this.paintClock > 0.08 || this.dirty) { this.paintClock = 0; this.paintTerrain(); }
      this.dirty = false;
      const d = c.dry; this.applyTreesSmooth(d);
    }
    const nk = this.nightK, sunUp = 1 - nk; this.sunMesh.visible = sunUp > 0.05 && this.state !== "rain"; this.sunMesh.scale.setScalar(this.state === "drought" ? 1.5 : 1); this.moon.visible = nk > 0.05; this.stars.material.opacity = nk * 0.9;
    this.sunL.position.set(lerp(9, -8, nk), lerp(14, 12, nk), lerp(7, 6, nk)); this.glowClock();

    this.rain.visible = this.rainTarget > 0.01 || (this.rain.material.opacity > 0.02);
    this.rain.material.opacity = lerp(this.rain.material.opacity, this.rainTarget * 0.62, ease);
    if (this.rain.visible) { const a = this.rain.geometry.attributes.position, speed = this.state === "rain" ? 17 : 7, cnt = Math.floor(this.rainN * (this.state === "rain" ? 1 : 0.35)); this.rain.geometry.setDrawRange(0, cnt * 2);
      for (let i = 0; i < cnt; i++) { const dy = speed * this.rainSpeed[i] * dt; let y0 = a.getY(i * 2) - dy; if (y0 < -0.3) y0 += 11.5; a.setY(i * 2, y0); a.setY(i * 2 + 1, y0 - 0.55); } a.needsUpdate = true; }
    { const f = SEASONS[this.season || "classic"], on = !!(f && f.flake) && this.state !== "drought" && this.state !== "dry"; this.flakes.material.opacity = lerp(this.flakes.material.opacity, on ? 0.9 : 0, ease);
      if (this.flakes.material.opacity > 0.02 && f?.flake) { const a = this.flakes.geometry.attributes.position, cnt = Math.min(a.count, f.count); this.flakes.geometry.setDrawRange(0, cnt);
        for (let i = 0; i < cnt; i++) { let y = a.getY(i) - dt * f.speed * (0.7 + (i % 5) * 0.12); if (y < -0.3) y += 9.3; a.setY(i, y); a.setX(i, a.getX(i) + Math.sin(t * 0.8 + i) * dt * 0.35); } a.needsUpdate = true; } }
    this.dust.material.opacity = lerp(this.dust.material.opacity, this.dustTarget, ease);
    if (this.dust.material.opacity > 0.02) { const a = this.dust.geometry.attributes.position; for (let i = 0; i < a.count; i++) { a.setX(i, a.getX(i) + dt * (0.8 + (i % 5) * 0.2)); a.setY(i, 0.3 + ((a.getY(i) + dt * 0.25) % 3)); if (a.getX(i) > 9) a.setX(i, -9); } a.needsUpdate = true; }
    this.flies.material.opacity = lerp(this.flies.material.opacity, this.night && this.state !== "drought" ? 0.9 : 0, ease);
    if (this.flies.material.opacity > 0.02) { const a = this.flies.geometry.attributes.position; for (let i = 0; i < a.count; i++) { const ph = i * 1.9; a.setXYZ(i, Math.sin(t * 0.3 + ph) * (4 + (i % 7)) * 0.9, 0.5 + (Math.sin(t * 0.8 + ph * 2) * 0.5 + 0.5) * 2.2, Math.cos(t * 0.25 + ph * 1.3) * (4 + (i % 5)) * 0.9); } a.needsUpdate = true; }
    this.cracks.material.opacity = lerp(this.cracks.material.opacity, this.state === "drought" ? 0.7 : 0, ease);
    this.clouds.forEach((cl, i) => { cl.visible = i < this.cloudN; }); this.cloudRing.rotation.y += dt * (this.reduce ? 0 : 0.018);

    if (this.water) { const wk = this.waterK; this.water.scale.setScalar(Math.max(0.001, wk)); this.water.visible = wk > 0.02; this.water.position.y = -0.2 + Math.sin(t * 1.3) * 0.012; this.water.material.color.set(this.state === "rain" ? "#4a93cf" : "#46a6e8");
      if (this.ripples) this.ripples.children.forEach((r) => { const raining = this.state === "rain" || this.state === "mist"; const k = (t * 0.55 + r.userData.ph) % 1; if (k < 0.02) { r.userData.x = (Math.random() - 0.5) * this.pondR * 1.1; r.userData.z = (Math.random() - 0.5) * this.pondR * 0.9; } r.position.set(r.userData.x, 0, r.userData.z); r.scale.setScalar(0.1 + k * 0.7); r.material.opacity = raining ? (1 - k) * 0.5 * wk : 0; }); }

    const sway = this.state === "rain" ? 0.05 : 0.022; this.treeList.forEach((tr) => { tr.userData.canopy.rotation.z = Math.sin(t * 1.1 + tr.userData.ph) * sway; tr.userData.canopy.rotation.x = Math.cos(t * 0.9 + tr.userData.ph) * sway * 0.6; });
    this.flowerList?.forEach((f) => { const dr = this.cur.dry; f.rotation.z = Math.sin(t * 1.6 + f.userData.ph) * 0.06 + dr * 0.5 * (f.userData.ph % 2 ? 1 : -1); });
    if (!this.reduce) { this.rig.position.y = Math.sin(t * 0.7) * 0.1; this.floaters?.forEach((f) => { f.position.y = f.userData.y0 + Math.sin(t * 0.8 + f.userData.ph) * 0.25; f.rotation.y += dt * 0.2; }); }
    this.anims.forEach((fn) => fn(t));
    this.animateAnimals(dt, t);

    if (!this.controls.autoRotate && this.userAuto && !this.picked && performance.now() - this.lastTouch > 6000 && !this.reduce) this.controls.autoRotate = true;
    this.controls.target.lerp(this.goal, 1 - Math.exp(-dt * 3));
    if (this.flyTo) { this.flyTo.k = Math.min(1, this.flyTo.k + dt * 1.4); this.camera.position.lerp(this.flyTo.pos, 0.08); if (this.flyTo.k >= 1) this.flyTo = null; }
    this.controls.update(); this.renderer.render(this.scene, this.camera);
  }
  applyTreesSmooth(d) { const f = 1 - 0.55 * d; this.treeList.forEach((t) => t.userData.canopy.scale.setScalar(t.userData.big ? 1 - 0.5 * d : f)); this.flowerList?.forEach((fl) => { fl.userData.head.scale.setScalar(d > 0.8 ? 0.55 : d > 0.3 ? 0.85 : 1); }); if (this.flowerList?.length) this.flowerList.forEach((fl, i) => { fl.userData.head.material = d > 0.8 ? this.m.wilt : this.fl[i % this.fl.length]; }); }

  animateAnimals(dt, t) {
    const cam = this.camera.position;
    for (const a of Object.values(this.animals)) {
      const sp = a.sp; a.appear = lerp(a.appear, a.want ? 1 : 0, 1 - Math.exp(-dt * 4)); a.root.visible = a.appear > 0.02;
      if (!a.root.visible) continue;
      a.hov = lerp(a.hov, this.hover === a.id || this.picked === a.id ? 1 : 0, 1 - Math.exp(-dt * 10));
      let x = sp.x, z = sp.z, y = this.heightAt(sp.x, sp.z) + (sp.y ?? 0), roll = 0, flat = false;
      const ph = a.ph;
      switch (sp.a) {
        case "hop": { const k = Math.abs(Math.sin(t * 2.6 + ph)); const cyc = (t * 2.6 + ph) / Math.PI; y += k * 0.4 * (Math.floor(cyc) % 4 === 0 ? 1 : 0.0); x += Math.sin(t * 0.3 + ph) * 0.5; break; }
        case "bob": y += Math.sin(t * 2 + ph) * 0.03; break;
        case "hover": { const rad = 0.9; x += Math.cos(t * 0.9 + ph) * rad; z += Math.sin(t * 1.3 + ph) * rad; y += Math.sin(t * 6 + ph) * 0.06 + Math.sin(t * 0.7 + ph) * 0.25; break; }
        case "flutter": { x += Math.sin(t * 0.5 + ph) * 2.2; z += Math.sin(t * 0.8 + ph) * 1.2; y += Math.sin(t * 3 + ph) * 0.18 + Math.sin(t * 0.6) * 0.3; roll = Math.sin(t * 9) * 0.25; break; }
        case "swim": { const rr = this.pondR * 0.52, ang = t * 0.5 + ph; x = POND.x + Math.cos(ang) * rr; z = POND.z + Math.sin(ang) * rr * 0.75; y = -0.16; flat = true; a.dir = ang; break; }
        case "glide": { const ang = t * 0.12 + ph; x = Math.cos(ang) * 12; z = Math.sin(ang) * 12; y = 8.5 + Math.sin(t * 0.5) * 0.6; roll = Math.sin(t * 0.5) * 0.12; break; }
        default: break;
      }
      if (sp.pad) y = Math.max(y, 0.02) - 0.02;
      a.root.position.set(x, y + (flat ? 0 : sp.h * 0.7 * (0.2 + 0.8 * a.appear)), z);
      const sc = (0.2 + 0.8 * a.appear) * (1 + a.hov * 0.12); a.mesh.scale.setScalar(sc);
      if (flat) { a.mesh.rotation.set(-Math.PI / 2, 0, -(a.dir || 0) - Math.PI / 2); a.mesh.position.y = 0; }
      else { a.mesh.rotation.set(0, Math.atan2(cam.x - x, cam.z - z), roll); a.mesh.position.y = 0; }
      a.shadow.position.y = -(a.root.position.y - this.heightAt(x, z)) + 0.03; a.shadow.scale.setScalar(1.3); a.shadow.visible = !flat && sp.a !== "glide"; a.shadow.scale.setScalar(1 - Math.min(0.5, (a.root.position.y - sp.h * 0.5 - this.heightAt(x, z)) * 0.25));
      const tint = lerp(1, 0.55, this.nightK); a.mat.color.setRGB(tint, tint, lerp(1, 0.72, this.nightK) + 0.1 * this.nightK); a.mat.opacity = Math.min(1, a.appear * 1.4);
      a.drop.visible = a.thirst; if (a.thirst) { a.drop.position.set(0, sp.h * 0.55 + 0.25 + Math.sin(t * 3 + ph) * 0.06, 0); a.drop.rotation.y = a.mesh.rotation.y; }
    }
    const p = this.picked && this.animals[this.picked];
    this.ring.visible = !!(p && p.root.visible && p.sp.a !== "glide"); if (this.ring.visible) { this.ring.position.set(p.root.position.x, this.heightAt(p.root.position.x, p.root.position.z) + 0.05, p.root.position.z); this.ring.scale.setScalar(p.sp.h * 0.9 * (1 + Math.sin(t * 4) * 0.06)); }
  }

  snapshot() {
    this.renderer.render(this.scene, this.camera);
    const w = this.canvas.width, h = this.canvas.height, out = document.createElement("canvas"); out.width = w; out.height = h; const g = out.getContext("2d");
    const grd = g.createLinearGradient(0, 0, 0, h); grd.addColorStop(0, "#" + this.cur.sky0.getHexString()); grd.addColorStop(1, "#" + this.cur.sky1.getHexString()); g.fillStyle = grd; g.fillRect(0, 0, w, h); g.drawImage(this.canvas, 0, 0);
    return out.toDataURL("image/png");
  }

  dispose() {
    cancelAnimationFrame(this.raf); this.ro.disconnect(); this.io.disconnect();
    this.canvas.removeEventListener("pointerdown", this.onDown); this.canvas.removeEventListener("pointerup", this.onUp); this.canvas.removeEventListener("pointermove", this.onMove);
    this.controls.dispose();
    this.scene.traverse((o) => { o.geometry?.dispose?.(); const m = o.material; (Array.isArray(m) ? m : m ? [m] : []).forEach((x) => { x.map?.dispose?.(); x.dispose?.(); }); });
    this.renderer.dispose(); this.renderer.forceContextLoss?.(); this.canvas.remove();
  }
}
