import { T, G, BIOMES, makeGround, makeObjects, makePlayer, makeAnimal, FLYERS, WATER_ONLY, SHORE, hash, rngFrom, strSeed, canvas } from "./sprites.js";
import { buildMap, MAP_W, MAP_H, WORLD_ORDER } from "./maps.js";

export const VIEW_W = 384, VIEW_H = 240;
const DIRS = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const MOVE_TIME = 0.16, ANIMAL_MOVE = 0.55;
const FLOWER = ["#f06292", "#ffd54f", "#ba68c8", "#ffffff", "#ff8a65"];
const spriteCache = new Map();
const animalCache = new Map();
let playerFrames = null;

const GLYPH = { "?": ["01110", "10001", "00001", "00110", "00100", "00000", "00100"], "!": ["00100", "00100", "00100", "00100", "00000", "00100", "00000"], "♥": ["01010", "11111", "11111", "01110", "00100", "00000", "00000"], "z": ["11110", "00010", "00100", "01000", "11110", "00000", "00000"], "~": ["00000", "01000", "10101", "00010", "00000", "00000", "00000"] };
function glyph(ctx, ch, x, y, col, sc = 1) { const g = GLYPH[ch]; if (!g) return; ctx.fillStyle = col; g.forEach((row, j) => [...row].forEach((c, i) => { if (c === "1") ctx.fillRect(x + i * sc, y + j * sc, sc, sc); })); }

function biomeSprites(biome) {
  if (!spriteCache.has(biome)) spriteCache.set(biome, { ground: makeGround(biome), obj: makeObjects(biome) });
  return spriteCache.get(biome);
}
function animalSprite(key) { if (!animalCache.has(key)) animalCache.set(key, makeAnimal(key)); return animalCache.get(key); }

export class PixelGame {
  constructor(cv, onEvent) {
    this.cv = cv; this.ctx = cv.getContext("2d"); this.ctx.imageSmoothingEnabled = false; this.onEvent = onEvent || (() => {});
    this.player = null; this.map = null; this.animals = []; this.keys = []; this.time = 0; this.last = 0; this.raf = 0; this.paused = false; this.visible = true;
    this.env = { weather: "sun", night: false, season: "classic", sky: "ok" }; this.particles = []; this.cam = { x: 0, y: 0 }; this.banner = 0; this.path = []; this.pendingTarget = null; this.cooldown = 0;
    [this.dark, this.dctx] = canvas(VIEW_W, VIEW_H); this.reduced = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    playerFrames = playerFrames || makePlayer();
    this.loop = this.loop.bind(this);
  }

  setWorld(world, arrival) {
    this.world = world; const first = !this.map || this.map.key !== world.key;
    const keep = !first && this.map; if (keep) { this.syncAnimals(world); this.syncChests(world); return; }
    this.map = buildMap(world.key, world.land || {}, world.chests || []); this.sp = biomeSprites(world.key); this.pal = BIOMES[world.key];
    this.arch = { prev: this.sp.obj.arch("prev"), next: this.sp.obj.arch("next") };
    this.renderStatic();
    const m = this.map, s = arrival === "next" ? { x: m.W - 5, y: m.ny } : arrival === "prev" ? { x: 4, y: m.py } : m.start;
    const spot = this.nearestFree(s.x, s.y);
    this.player = { tx: spot[0], ty: spot[1], nx: spot[0], ny: spot[1], t: 1, dir: "down", frame: 0, walk: 0, moving: false };
    this.path = []; this.pendingTarget = null; this.particles = []; this.animals = []; this.syncAnimals(world); this.banner = 3.2; this.cooldown = 0.6;
    this.onEvent({ type: "enter", world: world.key });
  }
  nearestFree(x, y) { const m = this.map; for (let r = 0; r < 8; r++) for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) { const a = x + i, b = y + j; if (this.walkable(a, b, true)) return [a, b]; } return [x, y]; }
  walkable(x, y, ignoreAnimals = false) {
    const m = this.map; if (x < 0 || y < 0 || x >= m.W || y >= m.H) return false; const i = y * m.W + x; if (m.blocked[i]) return false;
    const g = m.ground[i]; if ((g === G.WATER || g === G.DEEP)) return false;
    if (!ignoreAnimals && this.animals.some((a) => !a.fly && a.vis && (a.tx === x && a.ty === y || a.nx === x && a.ny === y))) return false; return true;
  }
  syncChests(world) { const m = this.map; (world.chests || []).forEach((c) => { const o = m.objects.find((q) => q.chest === c.key); if (o) { if (c.open && !o.open) this.burst(o.x * 16 + 8, o.y * 16 - 4, 14, "#ffe27a"); o.open = !!c.open; } }); }
  syncAnimals(world) {
    const m = this.map, want = [...(world.animals || []), ...(world.residents || [])]; const have = new Map(this.animals.map((a) => [a.key, a]));
    want.forEach((w) => {
      let a = have.get(w.key);
      if (!a) {
        const fly = FLYERS.has(w.key), water = WATER_ONLY.has(w.key), shore = SHORE.has(w.key), pool = water ? m.water : shore && m.shore.length ? m.shore : m.land;
        if (!pool.length) return;
        const r = rngFrom(strSeed(w.key + m.key)), p = pool[(r() * pool.length) | 0];
        a = { key: w.key, tx: p[0], ty: p[1], nx: p[0], ny: p[1], t: 1, dir: r() < 0.5 ? 1 : 0, frame: 0, fly, water, shore, idle: r() * 2, fx: p[0] * 16 + 8, fy: p[1] * 16 + 8, gx: p[0] * 16 + 8, gy: p[1] * 16 + 8, ph: r() * 6.28, home: p, pool, rng: r };
        this.animals.push(a);
      }
      a.unlocked = !!w.unlocked; a.hiding = !!w.hiding; a.thirsty = !!w.thirsty; a.vis = !a.hiding;
    });
    this.animals = this.animals.filter((a) => want.some((w) => w.key === a.key));
  }
  setEnv(env) { this.env = { ...this.env, ...env }; }
  setPaused(p) { this.paused = p; if (p) this.keys = []; }

  renderStatic() {
    const m = this.map, [c, x] = canvas(m.W * T, m.H * T); this.stat = c; const draw = this.sp.ground, w = (a, b) => (a < 0 || b < 0 || a >= m.W || b >= m.H ? true : m.ground[b * m.W + a] === G.WATER || m.ground[b * m.W + a] === G.DEEP);
    for (let j = 0; j < m.H; j++) for (let i = 0; i < m.W; i++) {
      const id = m.ground[j * m.W + i], v = m.variant[j * m.W + i]; draw(x, id, v, i * T, j * T);
      if (id === G.WATER || id === G.DEEP) { x.fillStyle = "rgba(255,255,255,.55)"; if (!w(i, j - 1)) x.fillRect(i * T, j * T, T, 2); if (!w(i, j + 1)) x.fillRect(i * T, j * T + T - 2, T, 2); if (!w(i - 1, j)) x.fillRect(i * T, j * T, 2, T); if (!w(i + 1, j)) x.fillRect(i * T + T - 2, j * T, 2, T); }
      if (id === G.SAND || id === G.GRASS || id === G.SNOW) { const dk = "rgba(0,0,0,.10)"; x.fillStyle = dk; if (w(i, j + 1)) x.fillRect(i * T, j * T + T - 1, T, 1); }
    }
    const fl = this.pal.flowers;
    m.decor.forEach((d) => { const col = fl[d.c % fl.length]; x.fillStyle = "#2f7f35"; x.fillRect(d.x + 1, d.y + 1, 1, 3); x.fillStyle = col; x.fillRect(d.x, d.y - 1, 3, 3); x.fillStyle = "#ffe9a0"; x.fillRect(d.x + 1, d.y, 1, 1); });
  }

  press(name, down) {
    if (!(name in DIRS)) return; const i = this.keys.indexOf(name);
    if (down && i < 0) { this.keys.push(name); this.path = []; this.pendingTarget = null; } else if (!down && i >= 0) this.keys.splice(i, 1);
  }
  action() { if (this.paused || !this.player) return; const e = this.findInteraction(); if (e) { this.onEvent(e); } }
  tapAt(px, py) {
    if (this.paused || !this.map) return; const tx = Math.floor((px + this.cam.x) / T), ty = Math.floor((py + this.cam.y) / T);
    const e = this.interactionAt(tx, ty);
    if (e) {
      const near = Math.abs(tx - this.player.tx) + Math.abs(ty - this.player.ty) === 1 || (e.type === "animal" && Math.hypot(tx - this.player.tx, ty - this.player.ty) < 1.6);
      if (near) { this.face(tx, ty); this.onEvent(e); return; }
      const adj = [[1, 0], [-1, 0], [0, 1], [0, -1]].map(([dx, dy]) => [tx + dx, ty + dy]).filter(([a, b]) => this.walkable(a, b, true)).sort((p, q) => Math.hypot(p[0] - this.player.tx, p[1] - this.player.ty) - Math.hypot(q[0] - this.player.tx, q[1] - this.player.ty))[0];
      if (adj) { this.path = this.findPath(adj[0], adj[1]); this.pendingTarget = { x: tx, y: ty }; }
      return;
    }
    this.path = this.findPath(tx, ty); this.pendingTarget = null;
  }
  face(tx, ty) { const p = this.player, dx = tx - p.tx, dy = ty - p.ty; p.dir = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : dy > 0 ? "down" : "up"; }
  findPath(gx, gy) {
    const m = this.map, p = this.player; if (!this.walkable(gx, gy, true)) return []; const start = p.moving ? [p.nx, p.ny] : [p.tx, p.ty];
    const prev = new Int32Array(m.W * m.H).fill(-1), q = [start]; prev[start[1] * m.W + start[0]] = start[1] * m.W + start[0];
    for (let h = 0; h < q.length; h++) { const [x, y] = q[h]; if (x === gx && y === gy) break; for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const a = x + dx, b = y + dy; if (a < 0 || b < 0 || a >= m.W || b >= m.H || prev[b * m.W + a] >= 0 || !this.walkable(a, b, true)) continue; prev[b * m.W + a] = y * m.W + x; q.push([a, b]); } }
    if (prev[gy * m.W + gx] < 0) return []; const out = []; let c = gy * m.W + gx; while (c !== start[1] * m.W + start[0]) { out.push([c % m.W, (c / m.W) | 0]); c = prev[c]; } return out.reverse();
  }

  interactionAt(x, y) {
    const m = this.map;
    const an = this.animals.find((a) => !a.fly ? ((a.tx === x && a.ty === y) || (a.nx === x && a.ny === y)) : (Math.floor(a.fx / T) === x && Math.floor(a.fy / T) === y));
    if (an && (an.vis || !an.unlocked)) return { type: "animal", key: an.key, unlocked: an.unlocked, hiding: an.hiding, thirsty: an.thirsty };
    const hiddenOne = this.animals.find((a) => a.hiding && a.tx === x && a.ty === y); if (hiddenOne) return { type: "animal", key: hiddenOne.key, unlocked: true, hiding: true };
    const o = m.objects.find((q) => !q.border && q.x === x && q.y === y && (q.chest || q.sign || q.portal));
    if (o?.chest) return { type: "chest", key: o.chest, open: !!o.open }; if (o?.sign) return { type: "sign", sign: o.sign }; if (o?.portal) return { type: "portal", dir: o.sub, to: WORLD_ORDER[WORLD_ORDER.indexOf(m.key) + (o.sub === "next" ? 1 : -1)] };
    const poi = m.pois.find((q) => q.x === x && q.y === y + 0); if (poi) return { type: "poi", label: poi.label };
    return null;
  }
  findInteraction() {
    const p = this.player, [dx, dy] = DIRS[p.dir], fx = p.tx + dx, fy = p.ty + dy; let e = this.interactionAt(fx, fy);
    if (e) return e;
    for (const [a, b] of [[0, -1], [0, 1], [-1, 0], [1, 0], [1, 1], [-1, -1], [1, -1], [-1, 1]]) { e = this.interactionAt(p.tx + a, p.ty + b); if (e && e.type !== "portal") { this.face(p.tx + a, p.ty + b); return e; } }
    return this.interactionAt(p.tx, p.ty);
  }
  nearby() {
    const p = this.player, out = [];
    for (const [a, b] of [[0, -1], [0, 1], [-1, 0], [1, 0], [1, 1], [-1, -1], [1, -1], [-1, 1]]) { const e = this.interactionAt(p.tx + a, p.ty + b); if (e && e.type !== "portal") out.push([p.tx + a, p.ty + b, e]); }
    return out;
  }

  start() { if (this.raf) return; this.last = performance.now(); this.raf = requestAnimationFrame(this.loop); }
  stop() { cancelAnimationFrame(this.raf); this.raf = 0; }
  loop(now) { this.raf = requestAnimationFrame(this.loop); const dt = Math.min(0.05, (now - this.last) / 1000); this.last = now; if (!this.visible || !this.map) return; this.update(dt); this.render(); }

  update(dt) {
    this.time += dt; const m = this.map, p = this.player; if (this.cooldown > 0) this.cooldown -= dt; if (this.banner > 0) this.banner -= dt;
    if (!this.paused) {
      if (p.moving) {
        p.t += dt / MOVE_TIME; p.walk += dt * 9; if (p.t >= 1) {
          p.t = 1; p.tx = p.nx; p.ty = p.ny; p.moving = false;
          const e = this.interactionAt(p.tx, p.ty); if (e?.type === "portal" && this.cooldown <= 0) { this.cooldown = 1; this.keys = []; this.path = []; this.onEvent(e); }
          if (!p.moving && this.pendingTarget && !this.path.length) { const t = this.pendingTarget; this.pendingTarget = null; this.face(t.x, t.y); const ev = this.interactionAt(t.x, t.y); if (ev) this.onEvent(ev); }
        }
      }
      if (!p.moving) {
        let dir = this.keys[this.keys.length - 1];
        if (!dir && this.path.length) { const [nx, ny] = this.path[0]; if (!this.walkable(nx, ny)) { this.path = []; } else { dir = nx > p.tx ? "right" : nx < p.tx ? "left" : ny > p.ty ? "down" : "up"; this.path.shift(); } }
        if (dir) { p.dir = dir; const [dx, dy] = DIRS[dir], nx = p.tx + dx, ny = p.ty + dy; if (this.walkable(nx, ny)) { p.nx = nx; p.ny = ny; p.t = 0; p.moving = true; } else p.walk = 0; }
        else p.walk = 0;
      }
    }
    this.animals.forEach((a) => this.updateAnimal(a, dt));
    const ppx = p.tx * T + 8 + (p.nx - p.tx) * T * (p.moving ? p.t : 0), ppy = p.ty * T + 8 + (p.ny - p.ty) * T * (p.moving ? p.t : 0);
    const cx = Math.max(0, Math.min(m.W * T - VIEW_W, ppx - VIEW_W / 2)), cy = Math.max(0, Math.min(m.H * T - VIEW_H, ppy - VIEW_H / 2));
    const k = Math.min(1, dt * 8); this.cam.x += (cx - this.cam.x) * (this.cam.init ? k : 1); this.cam.y += (cy - this.cam.y) * (this.cam.init ? k : 1); this.cam.init = true;
    this.ppx = ppx; this.ppy = ppy;
    this.updateParticles(dt);
  }

  updateAnimal(a, dt) {
    const m = this.map; a.ph += dt;
    if (a.fly) {
      a.idle -= dt; if (a.idle <= 0) { const r = a.rng; a.gx = Math.max(24, Math.min(m.W * T - 24, a.gx + (r() - 0.5) * 120)); a.gy = Math.max(24, Math.min(m.H * T - 24, a.gy + (r() - 0.5) * 80)); a.idle = 1.2 + r() * 2.5; }
      const sp = (a.key === "eagle" ? 22 : 16); const dx = a.gx - a.fx, dy = a.gy - a.fy, d = Math.hypot(dx, dy) || 1; if (d > 2) { a.fx += (dx / d) * sp * dt; a.fy += (dy / d) * sp * dt; a.dir = dx > 0 ? 1 : 0; }
      a.tx = Math.floor(a.fx / T); a.ty = Math.floor(a.fy / T); a.frame = (a.ph * 10) % 2 | 0; return;
    }
    if (a.t < 1) { a.t += dt / ANIMAL_MOVE; if (a.t >= 1) { a.t = 1; a.tx = a.nx; a.ty = a.ny; } a.frame = (a.t * 4) % 2 | 0; return; }
    a.frame = 0; a.idle -= dt; if (a.idle > 0) return;
    const r = a.rng; a.idle = 0.8 + r() * 3.2; const opts = [[1, 0], [-1, 0], [0, 1], [0, -1]].sort(() => r() - 0.5);
    for (const [dx, dy] of opts) {
      const nx = a.tx + dx, ny = a.ty + dy; if (nx < 2 || ny < 2 || nx >= m.W - 2 || ny >= m.H - 2) continue; const i = ny * m.W + nx;
      if (Math.hypot(nx - a.home[0], ny - a.home[1]) > 7) continue;
      const g = m.ground[i], isW = g === G.WATER || g === G.DEEP;
      if (a.water ? !isW || m.blocked[i] : (isW || m.blocked[i] || g === G.PLANK && r() < 0.8)) continue;
      if (this.animals.some((o) => o !== a && !o.fly && (o.tx === nx && o.ty === ny || o.nx === nx && o.ny === ny)) || (this.player.tx === nx && this.player.ty === ny) || (this.player.nx === nx && this.player.ny === ny)) continue;
      a.nx = nx; a.ny = ny; a.t = 0; a.dir = dx > 0 ? 1 : dx < 0 ? 0 : a.dir; break;
    }
  }

  burst(x, y, n, col) { for (let i = 0; i < n; i++) this.particles.push({ kind: "spark", x, y, vx: (Math.random() - 0.5) * 50, vy: -20 - Math.random() * 40, life: 0.8 + Math.random() * 0.6, col }); }
  updateParticles(dt) {
    const e = this.env, W = VIEW_W, H = VIEW_H, k = this.map.key, pf = this.reduced ? 0.35 : 1, wanted = new Set();
    const want = (kind, n) => { wanted.add(kind); const c = this.particles.filter((p) => p.kind === kind).length; for (let i = c; i < Math.round(n * pf); i++) this.spawn(kind); };
    if (e.weather === "rain") want("rain", 60); else if (e.weather === "mist") want("rain", 18);
    if (k === "frost" || e.season === "winter") want("snow", k === "frost" ? 34 : 18);
    if (e.weather === "drought" || e.weather === "dry") want("dust", e.weather === "drought" ? 16 : 6);
    if (e.season === "autumn" || k === "amber") want("leaf", 8);
    if (e.season === "spring") want("petal", 8);
    if (e.night || k === "starlight") want("fly", k === "starlight" ? 18 : 10);
    if (e.sky === "bright" && !e.night && e.weather !== "rain") want("glint", 6);
    const keep = [];
    for (const p of this.particles) {
      p.x += p.vx * dt; p.y += p.vy * dt;
      if (p.kind === "spark") { p.life -= dt; p.vy += 90 * dt; if (p.life > 0) keep.push(p); continue; }
      if (!wanted.has(p.kind)) continue;
      if (p.kind === "snow" || p.kind === "petal" || p.kind === "leaf") p.x += Math.sin(this.time * 2 + p.ph) * 8 * dt;
      if (p.kind === "fly" || p.kind === "glint") { p.vx = Math.max(-14, Math.min(14, p.vx + (Math.random() - 0.5) * 30 * dt)); p.vy = Math.max(-14, Math.min(14, p.vy + (Math.random() - 0.5) * 30 * dt)); }
      if (p.y > H + 6) { p.y = -6; p.x = Math.random() * (W + 20); } if (p.y < -8) p.y = H + 4; if (p.x < -12) p.x = W + 10; if (p.x > W + 12) p.x = -10;
      keep.push(p);
    }
    this.particles = keep;
  }
  spawn(kind, top = false) {
    const W = VIEW_W, H = VIEW_H, r = Math.random, base = { kind, ph: r() * 6.28, life: 5 + r() * 4 };
    if (kind === "rain") this.particles.push({ ...base, x: r() * (W + 30), y: top ? -8 : r() * H, vx: -26, vy: 150 + r() * 40, life: 3 });
    else if (kind === "snow") this.particles.push({ ...base, x: r() * W, y: top ? -4 : r() * H, vx: -4, vy: 14 + r() * 12 });
    else if (kind === "dust") this.particles.push({ ...base, x: r() * W, y: top ? H * (0.4 + r() * 0.6) : r() * H, vx: 18 + r() * 14, vy: -2 + r() * 4 });
    else if (kind === "leaf") this.particles.push({ ...base, x: r() * W, y: top ? -4 : r() * H, vx: 10, vy: 12 + r() * 10, col: ["#d9741f", "#e8a02a", "#b5481b"][(r() * 3) | 0] });
    else if (kind === "petal") this.particles.push({ ...base, x: r() * W, y: top ? -4 : r() * H, vx: 8, vy: 10 + r() * 8, col: "#ffc1d6" });
    else if (kind === "fly") this.particles.push({ ...base, x: r() * W, y: r() * H, vx: 0, vy: 0, life: 6 + r() * 6 });
    else if (kind === "glint") this.particles.push({ ...base, x: r() * W, y: r() * H, vx: 0, vy: 0, life: 4 + r() * 4 });
  }

  objSprite(o) {
    const O = this.sp.obj;
    if (o.type === "arch") return this.arch[o.sub]; if (o.type === "treeAutumn") return O.treeAutumn[o.v || 0];
    if (o.type === "chest") return o.open ? O.chestOpen : O.chestClosed; return O[o.type];
  }
  render() {
    const c = this.ctx, m = this.map, cam = { x: Math.round(this.cam.x), y: Math.round(this.cam.y) }, e = this.env, t = this.time;
    c.setTransform(1, 0, 0, 1, 0, 0); c.fillStyle = this.pal.deep; c.fillRect(0, 0, VIEW_W, VIEW_H);
    c.drawImage(this.stat, cam.x, cam.y, VIEW_W, VIEW_H, 0, 0, VIEW_W, VIEW_H);
    c.save(); c.translate(-cam.x, -cam.y);
    const x0 = Math.max(0, (cam.x / T | 0) - 1), x1 = Math.min(m.W, ((cam.x + VIEW_W) / T | 0) + 2), y0 = Math.max(0, (cam.y / T | 0) - 1), y1 = Math.min(m.H, ((cam.y + VIEW_H) / T | 0) + 2);
    for (let j = y0; j < y1; j++) for (let i = x0; i < x1; i++) { const g = m.ground[j * m.W + i]; if (g === G.WATER || g === G.DEEP) { const ph = (Math.floor(t * 1.6) + i * 3 + j * 5) % 6; if (ph === 0) { c.fillStyle = "rgba(255,255,255,.7)"; c.fillRect(i * T + ((hash(i, j) * 9) | 0) + 2, j * T + 4 + ((hash(j, i) * 7) | 0), 4, 1); } else if (ph === 3) { c.fillStyle = "rgba(255,255,255,.35)"; c.fillRect(i * T + 8, j * T + 10, 3, 1); } } }
    m.objects.forEach((o) => { if (o.water && o.type === "lily") { const s = this.sp.obj.lily; c.drawImage(s.c, o.x * T - s.ox + 8, o.y * T - s.oy + 8 + Math.sin(t * 1.5 + o.x) * 0.6); } });
    const list = [];
    m.objects.forEach((o) => { if (o.water && o.type === "lily") return; const fy = o.y * T + 15; if (o.x * T < cam.x - 60 || o.x * T > cam.x + VIEW_W + 60 || fy < cam.y - 10 || fy > cam.y + VIEW_H + 70) return; list.push({ fy, o }); });
    this.animals.forEach((a) => { if (!(a.vis || !a.unlocked)) return; const [x, y] = this.animalPos(a); list.push({ fy: y + 8 + (a.fly ? -12 : 0), a, x, y }); });
    const p = this.player; list.push({ fy: this.ppy + 8, pl: true });
    list.sort((u, v) => u.fy - v.fy);
    list.forEach((it) => { if (it.o) this.drawObject(c, it.o, t); else if (it.a) this.drawAnimal(c, it.a, it.x, it.y, t); else this.drawPlayer(c, p); });
    this.nearby().forEach(([x, y]) => { const b = Math.sin(t * 6) * 1.2; glyph(c, "!", x * T + 5, y * T - 9 + b, "#fff", 1); glyph(c, "!", x * T + 5, y * T - 10 + b, "#ff5252", 1); });
    this.drawParticlesWorld(c);
    c.restore();
    this.drawLight(c, cam);
    this.drawParticlesScreen(c);
    this.drawTint(c);
  }
  animalPos(a) {
    if (a.fly) return [a.fx, a.fy + Math.sin(a.ph * 4) * 2 - 6];
    const k = a.t < 1 ? a.t : 1, x = a.tx * T + 8 + (a.nx - a.tx) * T * k, y = a.ty * T + 8 + (a.ny - a.ty) * T * k; return [x, y];
  }
  drawObject(c, o, t) {
    const s = this.objSprite(o); if (!s) return; const fx = o.x * T + 8, fy = o.y * T + 15, sway = (o.type.startsWith("tree") || o.type === "palm") ? Math.sin(t * 1.2 + o.x * 1.7) * 0.5 : 0;
    c.drawImage(s.c, Math.round(fx - s.ox + sway), fy - s.oy + 1);
    if (o.type === "windmill") { const b = this.sp.obj.windmillBlades; c.save(); c.translate(fx, fy - 36); c.rotate(t * 0.8); c.drawImage(b.c, -b.ox, -b.oy); c.restore(); c.fillStyle = "#5a3b1c"; c.fillRect(fx - 2, fy - 38, 4, 4); }
    if (o.type === "chest" && o.open && Math.floor(t * 3) % 4 === 0) { c.fillStyle = "#ffe27a"; c.fillRect(fx - 2 + ((t * 20) % 5), fy - 16 - ((t * 13) % 6), 1, 1); }
    if (o.type === "campfire") { c.fillStyle = "rgba(255,200,80,.9)"; c.fillRect(fx - 1 + Math.round(Math.sin(t * 14) * 1.2), fy - 18 - Math.round((t * 9) % 4), 2, 2); }
    if (o.type === "boat") {  }
    if (o.type === "crystal" && Math.floor(t * 2 + o.x) % 3 === 0) { const st = this.sp.obj.star; c.drawImage(st.c, fx - 3 + (o.x % 3) * 3, fy - 20 - (o.y % 3) * 2); }
  }
  drawAnimal(c, a, x, y, t) {
    const sp = animalSprite(a.key), locked = !a.unlocked, f = a.frame % 2, spr = locked ? sp.sil[f] : sp.frames[a.dir ? 1 : 0][f];
    const hov = a.fly ? 0 : 0, bob = (!a.fly && a.t < 1 && f) ? -1 : 0, sx = Math.round(x - 8), sy = Math.round(y - 14 + bob + hov);
    if (a.fly) { c.fillStyle = "rgba(0,0,0,.15)"; c.fillRect(Math.round(x - 3), Math.round(y + 12), 6, 2); }
    if (a.water) { c.save(); c.globalAlpha = 0.95; c.drawImage(spr, sx, sy + 3, 16, 13, sx, sy + 3, 16, 13); c.restore(); c.fillStyle = "rgba(255,255,255,.5)"; c.fillRect(sx + 2, sy + 15, 12, 1); }
    else { c.save(); if (locked) c.globalAlpha = 0.62; c.drawImage(spr, sx, sy); c.restore(); }
    if (locked) glyph(c, "?", sx + 5, sy - 6 + Math.sin(t * 3 + a.ph) * 1, "#e9f2ff", 1);
    else if (a.thirsty) { glyph(c, "~", sx + 5, sy - 6, "#7ec8ff", 1); }
    else if (a.fly === false && a.idle > 2.5 && a.t >= 1 && Math.hypot(a.tx - this.player.tx, a.ty - this.player.ty) < 3) glyph(c, "♥", sx + 5, sy - 7, "#ff6f91", 1);
  }
  drawPlayer(c, p) {
    const d = p.dir === "down" ? 0 : p.dir === "up" ? 1 : 2, w = p.moving ? (Math.floor(p.walk) % 2) + 1 : 0, fr = playerFrames[d][w], px = Math.round(this.ppx - 8), py = Math.round(this.ppy - 11) - (p.moving && w ? 1 : 0);
    if (p.dir === "left") { c.save(); c.translate(px + 16, py); c.scale(-1, 1); c.drawImage(fr, 0, 0); c.restore(); } else c.drawImage(fr, px, py);
  }
  drawParticlesWorld(c) { this.particles.forEach((p) => { if (p.kind === "spark") { c.fillStyle = p.col; c.globalAlpha = Math.max(0, p.life); c.fillRect(Math.round(p.x), Math.round(p.y), 2, 2); c.globalAlpha = 1; } }); }
  drawParticlesScreen(c) {
    c.setTransform(1, 0, 0, 1, 0, 0);
    this.particles.forEach((p) => {
      if (p.kind === "rain") { c.fillStyle = "rgba(190,220,255,.75)"; c.fillRect(Math.round(p.x), Math.round(p.y), 1, 4); }
      else if (p.kind === "snow") { c.fillStyle = "#fff"; c.fillRect(Math.round(p.x), Math.round(p.y), 2, 2); }
      else if (p.kind === "dust") { c.fillStyle = "rgba(210,170,90,.5)"; c.fillRect(Math.round(p.x), Math.round(p.y), 2, 1); }
      else if (p.kind === "leaf" || p.kind === "petal") { c.fillStyle = p.col; c.fillRect(Math.round(p.x), Math.round(p.y), 3, 2); }
      else if (p.kind === "fly") { const a = 0.4 + 0.6 * Math.abs(Math.sin(this.time * 2 + p.ph)); c.fillStyle = `rgba(232,255,106,${a})`; c.fillRect(Math.round(p.x), Math.round(p.y), 2, 2); c.fillStyle = `rgba(232,255,106,${a * 0.25})`; c.fillRect(Math.round(p.x) - 1, Math.round(p.y) - 1, 4, 4); }
      else if (p.kind === "glint") { const a = Math.abs(Math.sin(this.time * 1.5 + p.ph)); c.fillStyle = `rgba(255,248,200,${a * 0.9})`; c.fillRect(Math.round(p.x), Math.round(p.y), 1, 1); }
    });
  }
  drawLight(c, cam) {
    const e = this.env, k = this.map.key, base = e.night ? 0.58 : k === "starlight" ? 0.42 : 0; if (base <= 0) return;
    const d = this.dctx; d.setTransform(1, 0, 0, 1, 0, 0); d.globalCompositeOperation = "source-over"; d.clearRect(0, 0, VIEW_W, VIEW_H); d.fillStyle = k === "starlight" ? `rgba(14,18,60,${base})` : `rgba(10,16,48,${base})`; d.fillRect(0, 0, VIEW_W, VIEW_H);
    d.globalCompositeOperation = "destination-out";
    const hole = (x, y, r, a = 1) => { const sx = x - cam.x, sy = y - cam.y; if (sx < -r || sy < -r || sx > VIEW_W + r || sy > VIEW_H + r) return; const g = d.createRadialGradient(sx, sy, 2, sx, sy, r); g.addColorStop(0, `rgba(0,0,0,${a})`); g.addColorStop(1, "rgba(0,0,0,0)"); d.fillStyle = g; d.fillRect(sx - r, sy - r, r * 2, r * 2); };
    hole(this.ppx, this.ppy - 2, 34, 0.85);
    this.map.objects.forEach((o) => { if (o.type === "lantern") hole(o.x * T + 8, o.y * T - 6, 40, 1); else if (o.type === "campfire") hole(o.x * T + 8, o.y * T, 52 + Math.sin(this.time * 9) * 3, 1); else if (o.type === "cabin") hole(o.x * T + 8, o.y * T - 6, 36, 0.8); else if (o.type === "crystal") hole(o.x * T + 8, o.y * T - 8, 34, 0.9); else if (o.type === "arch") hole(o.x * T + 8, o.y * T - 6, 30, 0.8); else if (o.chest && !o.open) hole(o.x * T + 8, o.y * T, 20, 0.6); });
    this.animals.forEach((a) => { if (a.key === "firefly") { const [x, y] = this.animalPos(a); hole(x, y, 26, 0.9); } });
    d.globalCompositeOperation = "source-over"; c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(this.dark, 0, 0);
  }
  drawTint(c) {
    const e = this.env; c.setTransform(1, 0, 0, 1, 0, 0);
    const wash = (col) => { c.fillStyle = col; c.fillRect(0, 0, VIEW_W, VIEW_H); };
    if (e.weather === "drought") wash("rgba(196,150,70,.30)"); else if (e.weather === "dry") wash("rgba(230,200,120,.12)"); else if (e.weather === "rain") wash("rgba(50,70,110,.16)"); else if (e.weather === "mist") wash("rgba(190,205,225,.12)");
    if (e.sky === "gloomy") wash("rgba(70,78,98,.24)"); else if (e.sky === "bright" && !e.night) wash("rgba(255,240,170,.06)");
    const s = e.season; if (s === "spring") wash("rgba(255,170,205,.05)"); else if (s === "summer") wash("rgba(255,215,120,.07)"); else if (s === "autumn") wash("rgba(255,140,40,.08)"); else if (s === "winter") wash("rgba(215,235,255,.12)");
    if (this.map.key === "starlight" && e.night === false) {  }
    const g = c.createRadialGradient(VIEW_W / 2, VIEW_H / 2, 110, VIEW_W / 2, VIEW_H / 2, 240); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,.22)"); c.fillStyle = g; c.fillRect(0, 0, VIEW_W, VIEW_H);
  }
}
