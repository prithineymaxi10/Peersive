import { G, hash, rngFrom, strSeed } from "./sprites.js";

export const MAP_W = 72, MAP_H = 48;
export const WORLD_ORDER = ["meadow", "woods", "lake", "dunes", "amber", "frost", "starlight"];

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
function valueNoise(seed, scale) {
  const g = (x, y) => hash(x, y, seed);
  return (x, y) => {
    const fx = x / scale, fy = y / scale, x0 = Math.floor(fx), y0 = Math.floor(fy), tx = fx - x0, ty = fy - y0;
    const s = (t) => t * t * (3 - 2 * t), a = g(x0, y0), b = g(x0 + 1, y0), c = g(x0, y0 + 1), d = g(x0 + 1, y0 + 1);
    return (a + (b - a) * s(tx)) * (1 - s(ty)) + (c + (d - c) * s(tx)) * s(ty);
  };
}

export function buildMap(key, land, chests) {
  const W = MAP_W, H = MAP_H, idx = WORLD_ORDER.indexOf(key), seed = strSeed(key), r = rngFrom(seed);
  const X = (x) => Math.round((x * W) / 40), Y = (y) => Math.round((y * H) / 28), SX = W / 40, AREA = (W * H) / (40 * 28);
  const ground = new Uint8Array(W * H), variant = new Uint8Array(W * H), blocked = new Uint8Array(W * H), protect = new Uint8Array(W * H);
  const objects = [], decor = [], portals = [], pois = [];
  const at = (x, y) => y * W + x, inside = (x, y) => x >= 0 && y >= 0 && x < W && y < H;
  const set = (x, y, id) => { if (inside(x, y)) ground[at(x, y)] = id; };
  const get = (x, y) => (inside(x, y) ? ground[at(x, y)] : G.DEEP);
  const isWater = (x, y) => { const g = get(x, y); return g === G.WATER || g === G.DEEP; };
  for (let i = 0; i < W * H; i++) variant[i] = (hash(i, seed) * 4) | 0;

  const n1 = valueNoise(seed, 5), n2 = valueNoise(seed + 9, 3);
  const baseId = key === "frost" ? G.SNOW : G.GRASS;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) ground[at(x, y)] = baseId === G.SNOW ? (n1(x, y) > 0.62 ? G.GRASS : G.SNOW) : (n1(x, y) > 0.6 && key !== "dunes" ? G.DARK : G.GRASS);
  if (key === "dunes") for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (n2(x, y) > 0.7) ground[at(x, y)] = G.SAND;
  if (key === "amber") for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (n2(x, y) > 0.66) ground[at(x, y)] = G.DARK;

  const hasPrev = idx > 0, hasNext = idx < WORLD_ORDER.length - 1;
  const py = 9 + ((r() * (H - 18)) | 0), ny = 9 + ((r() * (H - 18)) | 0);
  const start = { x: hasPrev ? 4 : 5, y: py }, end = { x: W - 5, y: ny };
  const mark = (x, y, rad = 1) => { for (let j = -rad; j <= rad; j++) for (let i = -rad; i <= rad; i++) if (inside(x + i, y + j)) protect[at(x + i, y + j)] = 1; };
  let cx = 2, cy = py; const pathTiles = [];
  while (cx < W - 2) {
    pathTiles.push([cx, cy]);
    const prog = (cx - 2) / (W - 4), target = py + (ny - py) * prog + Math.sin(cx / 6 + seed % 7) * 5;
    if (r() < 0.45) cy += Math.sign(target - cy) || (r() < 0.5 ? 1 : -1); cy = clamp(cy, 4, H - 5); cx++;
  }
  pathTiles.forEach(([x, y]) => { for (let j = 0; j < 2; j++) { set(x, y + j - (r() < 0.2 ? 1 : 0), G.PATH); mark(x, y + j, 1); } });

  const lake = (cxx, cyy, rx, ry, wob = 0.25, id = G.WATER) => { const nz = valueNoise(seed + cxx * 7 + cyy, 2.5); for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const d = ((x - cxx) / rx) ** 2 + ((y - cyy) / ry) ** 2 + (nz(x, y) - 0.5) * wob * 2; if (d < 1 && !protect[at(x, y)]) set(x, y, d < 0.55 && id === G.WATER ? G.DEEP : id); } };
  const lowerHalf = (py + ny) / 2 < H / 2;
  const wy = lowerHalf ? H - 8 : 7;
  if (key === "meadow") { if (land.pond >= 1) lake(X(31), wy, (land.pond > 1 ? 7 : 5) * SX, (land.pond > 1 ? 4 : 3) * SX); }
  else if (key === "woods") { for (let x = 0; x < W; x++) { const y = Math.round((lowerHalf ? H - 6 : 5) + Math.sin(x / 6 + 1) * 3); for (let j = 0; j < 2; j++) if (!protect[at(x, y + j)]) set(x, y + j, G.WATER); } }
  else if (key === "lake") { lake(X(20), lowerHalf ? H - 8 : 9, 15 * SX, 6 * SX, 0.3); lake(X(6), lowerHalf ? 8 : H - 8, 4 * SX, 3 * SX, 0.2); lake(X(33), lowerHalf ? 10 : H - 10, 3.5 * SX, 2.5 * SX, 0.25); }
  else if (key === "dunes") { lake(X(30), wy, 4.5 * SX, 3 * SX, 0.2); lake(X(10), H - wy, 2.5 * SX, 1.8 * SX, 0.2); }
  else if (key === "amber") { lake(X(10), wy, 5 * SX, 3 * SX, 0.25); lake(X(30), H - wy, 3 * SX, 2 * SX, 0.25); }
  else if (key === "frost") { lake(X(14), wy, 6 * SX, 3.5 * SX, 0.3, G.ICE); lake(X(32), H - wy, 3.5 * SX, 2.5 * SX, 0.3, G.ICE); }
  else if (key === "starlight") {
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const d = Math.min(x, W - 1 - x, y, H - 1 - y); const nz = n2(x, y) * 2; if (d < 3 + nz && !protect[at(x, y)]) set(x, y, d < 1.5 + nz ? G.DEEP : G.WATER); }
    lake(X(24), Y(20), 5 * SX, 3 * SX, 0.3); lake(X(12), Y(8), 3.5 * SX, 2.4 * SX, 0.3);
  }
  const shore = [];
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (!isWater(x, y) && [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => isWater(x + dx, y + dy)) && get(x, y) !== G.PATH && get(x, y) !== G.ICE && key !== "frost") shore.push([x, y]);
  shore.forEach(([x, y]) => set(x, y, key === "dunes" ? G.SAND : G.SAND));

  pathTiles.forEach(([x, y]) => { for (let j = -1; j <= 2; j++) if (isWater(x, y + j)) set(x, y + j, G.PLANK); });
  if (key === "meadow" && land.pond > 1 && land.bridge) for (let y = wy - 3; y <= wy + 3; y++) if (isWater(X(27), y) || isWater(X(27) + 1, y)) { set(X(27), y, G.PLANK); set(X(27) + 1, y, G.PLANK); }
  let pier = null;
  if (key === "lake") { const dir = lowerHalf ? -1 : 1, y0 = lowerHalf ? H - 8 : 9; const px0 = X(12); let yy = y0; for (let i = 0; i < 6; i++) { yy = y0 + dir * -i; if (inside(px0, yy)) { set(px0, yy, G.PLANK); set(px0 + 1, yy, G.PLANK); } } pier = { x: px0, y: yy }; }

  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (x < 1 || y < 1 || x >= W - 1 || y >= H - 1) blocked[at(x, y)] = 1;
  const edge = (x, y) => x < 2 || y < 2 || x >= W - 2 || y >= H - 2;

  const free = (x, y, rad = 0) => { for (let j = -rad; j <= rad; j++) for (let i = -rad; i <= rad; i++) { const a = x + i, b = y + j; if (!inside(a, b) || blocked[at(a, b)] || protect[at(a, b)] || isWater(a, b) || get(a, b) === G.PLANK) return false; } return true; };
  const place = (o, rad = 0, block = true) => { objects.push(o); if (block) for (let j = -rad; j <= rad; j++) for (let i = -rad; i <= rad; i++) if (inside(o.x + i, o.y + j)) blocked[at(o.x + i, o.y + j)] = 1; return o; };
  const scatter = (n, make, rad = 0, tries = 400, edgeOnly = false) => { let c = 0; for (let t = 0; t < tries && c < n; t++) { const x = 2 + ((r() * (W - 4)) | 0), y = 2 + ((r() * (H - 4)) | 0); if (edgeOnly && !(x < 5 || y < 5 || x > W - 6 || y > H - 6)) continue; if (!free(x, y, rad)) continue; place(make(x, y, c), rad); c++; } };

  const gapL = new Set([py - 1, py, py + 1]), gapR = new Set([ny - 1, ny, ny + 1]);
  const borderType = { meadow: "treeRound", woods: "pine", lake: "treeRound", dunes: "cactus", amber: "treeAutumn", frost: "pineSnow", starlight: null }[key];
  if (borderType) for (let y = 0; y < H; y += 1) for (let x = 0; x < W; x++) { const onEdge = x < 1 || y < 1 || x >= W - 1 || y >= H - 1; if (!onEdge) continue; if ((x === 0 && gapL.has(y)) || (x === W - 1 && gapR.has(y))) continue; if (x % 2 === 0 || y % 2 === 0) objects.push({ type: borderType, x, y, v: (hash(x, y, seed) * 3) | 0, border: true }); }
  if (key === "starlight") for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (x < 1 || y < 1 || x >= W - 1 || y >= H - 1) { if ((x === 0 && gapL.has(y)) || (x === W - 1 && gapR.has(y))) continue; set(x, y, G.DEEP); }

  if (hasPrev) { portals.push({ x: 1, y: py, to: WORLD_ORDER[idx - 1], dir: "prev" }); objects.push({ type: "arch", sub: "prev", x: 1, y: py, portal: true }); blocked[at(0, py)] = 0; for (let j = -1; j <= 1; j++) blocked[at(0, py + j)] = 1; blocked[at(0, py)] = 1; }
  if (hasNext) { portals.push({ x: W - 2, y: ny, to: WORLD_ORDER[idx + 1], dir: "next" }); objects.push({ type: "arch", sub: "next", x: W - 2, y: ny, portal: true }); }
  for (let y = py - 1; y <= py + 1; y++) blocked[at(1, clamp(y, 1, H - 2))] = 0;
  for (let y = ny - 1; y <= ny + 1; y++) blocked[at(W - 2, clamp(y, 1, H - 2))] = 0;
  for (let x = 1; x < 4; x++) { blocked[at(x, py)] = 0; blocked[at(W - 1 - x, ny)] = 0; }
  mark(1, py, 2); mark(W - 2, ny, 2); mark(start.x, start.y, 2);

  const side = (n) => (n % 2 ? 1 : -1);
  const bld = (type, ax, ay, rw, rh) => { for (let t = 0; t < 300; t++) { const x = clamp(ax + ((r() * 9 - 4) | 0), 6, W - 8), y = clamp(ay + ((r() * 7 - 3) | 0), 8, H - 5); let ok = true; for (let j = -rh; j <= 0 && ok; j++) for (let i = -rw; i <= rw; i++) if (!free(x + i, y + j)) { ok = false; break; } if (!ok) continue; objects.push({ type, x, y }); for (let j = -rh; j <= 0; j++) for (let i = -rw; i <= rw; i++) blocked[at(x + i, y + j)] = 1; mark(x, y + 1, 1); return { x, y }; } return null; };
  const poiNear = (p, label, to) => p && pois.push({ x: p.x, y: p.y + 1, label, to });
  if (key === "meadow") { if (land.windmill) poiNear(bld("windmill", X(14), lowerHalf ? 8 : H - 8, 1, 2), "windmill"); if (land.cabin) poiNear(bld("cabin", X(26), lowerHalf ? 10 : H - 9, 2, 2), "cabin"); }
  if (key === "woods") { if (land.cabin) poiNear(bld("cabin", X(12), lowerHalf ? 9 : H - 9, 2, 2), "cabin"); if (land.campfire) { const f = bld("campfire", X(22), lowerHalf ? 12 : H - 11, 0, 0); if (f) pois.push({ x: f.x, y: f.y + 1, label: "campfire" }); } }
  if (key === "amber") { poiNear(bld("windmill", X(28), lowerHalf ? 9 : H - 9, 1, 2), "windmill"); poiNear(bld("cabin", X(12), lowerHalf ? 9 : H - 9, 2, 2), "cabin"); }
  if (key === "frost") poiNear(bld("igloo", X(28), lowerHalf ? 9 : H - 9, 1, 1), "igloo");
  if (key === "dunes") poiNear(bld("tent", X(14), lowerHalf ? 9 : H - 9, 1, 1), "tent");
  if (key === "lake") { poiNear(bld("cabin", X(8), lowerHalf ? 9 : H - 9, 2, 2), "cabin"); }
  if (key === "starlight") scatter(Math.round(5 * AREA), (x, y) => ({ type: "crystal", x, y }), 0, 600, false);


  if (key === "meadow" || key === "woods" || key === "amber") poiNear(bld("cabin", X(30), lowerHalf ? H - 10 : 10, 2, 2), "cabin");
  if (key === "lake") poiNear(bld("tent", X(30), lowerHalf ? 10 : H - 10, 1, 1), "tent");
  if (key === "dunes") poiNear(bld("tent", X(30), lowerHalf ? 10 : H - 10, 1, 1), "tent");
  if (key === "frost") poiNear(bld("igloo", X(10), lowerHalf ? H - 10 : 10, 1, 1), "igloo");

  const slots = [[X(8 + ((r() * 4) | 0)), Y(5 + ((r() * 5) | 0))], [X(18 + ((r() * 5) | 0)), H - Y(6 + ((r() * 4) | 0))], [X(30 + ((r() * 4) | 0)), Y(6 + ((r() * 5) | 0))], [X(10), H - Y(8)], [X(26), Y(14)], [X(34), H - Y(7)]];
  const chestObjs = [];
  chests.forEach((c, i) => {
    const [sx, sy] = slots[i % slots.length]; let best = null;
    for (let rad = 0; rad < 14 && !best; rad++) for (let j = -rad; j <= rad && !best; j++) for (let k = -rad; k <= rad; k++) { const x = sx + k, y = sy + j; if (inside(x, y) && !edge(x, y) && free(x, y, 0) && !objects.some((o) => o.chest && Math.hypot(o.x - x, o.y - y) < 9)) { best = [x, y]; break; } }
    if (best) { const o = { type: "chest", x: best[0], y: best[1], chest: c.key, open: !!c.open, blockedTile: true }; objects.push(o); blocked[at(best[0], best[1])] = 1; chestObjs.push(o); mark(best[0], best[1], 1); }
  });

  const lush = clamp(land.trees / 38, 0, 1);
  const nTrees = Math.round((10 + land.trees * 0.95) * AREA), nBush = Math.round((5 + (land.bushes | 0)) * AREA), nRock = Math.round((3 + (land.rocks | 0)) * AREA), nFl = Math.round((14 + (land.flowers | 0) * 2) * AREA), nMush = Math.round((3 + (land.mushrooms | 0)) * AREA);
  const treeFor = (x, y, i) => ({ meadow: () => ({ type: "treeRound" }), woods: () => ({ type: i % 3 ? "pine" : "treeRound" }), lake: () => ({ type: "treeRound" }), dunes: () => ({ type: (x + y) % 3 ? "cactus" : "palm" }),
    amber: () => ({ type: "treeAutumn", v: i % 3 }), frost: () => ({ type: i % 3 ? "pineSnow" : "treeSnow" }), starlight: () => ({ type: "treeNight" }) }[key]());
  const woodsBoost = key === "woods" ? 1.5 : key === "dunes" ? 0.5 : key === "starlight" ? 0.7 : 1;
  scatter(Math.round(nTrees * woodsBoost), (x, y, i) => ({ ...treeFor(x, y, i), x, y }), 0, 3000);
  if (key === "dunes" || key === "meadow" || key === "lake") scatter(Math.round(3 * AREA), (x, y) => ({ type: key === "dunes" ? "cactus" : "treeRound", x, y }), 0, 600, true);
  scatter(nBush, (x, y) => ({ type: "bush", x, y }), 0, 900);
  scatter(nRock, (x, y) => ({ type: key === "frost" ? "rockSnow" : "rock", x, y }), 0, 900);
  scatter(Math.round(Math.min(6, 2 + (land.rocks | 0) / 2) * AREA), (x, y) => ({ type: "stump", x, y }), 0, 600);
  for (let t = 0, c = 0; t < 2000 && c < nMush; t++) { const x = 2 + ((r() * (W - 4)) | 0), y = 2 + ((r() * (H - 4)) | 0); if (free(x, y) && key !== "frost" && key !== "dunes") { objects.push({ type: "mushroom", x, y, deco: true }); c++; } }
  for (let t = 0, c = 0; t < 3000 && c < nFl; t++) { const x = 2 + ((r() * (W - 4)) | 0), y = 2 + ((r() * (H - 4)) | 0); const g = get(x, y); if (!free(x, y) || (g !== G.GRASS && g !== G.DARK && g !== G.SNOW)) continue; decor.push({ x: x * 16 + 2 + ((r() * 10) | 0), y: y * 16 + 4 + ((r() * 9) | 0), c: (r() * 5) | 0 }); c++; }
  if (key === "lake" || key === "meadow" || key === "dunes") for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) { if (get(x, y) === G.WATER && r() < 0.05 && key !== "dunes") objects.push({ type: "lily", x, y, deco: true, water: true }); }
  if (key === "lake" || key === "woods" || key === "dunes") for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) if (get(x, y) === G.SAND && [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => get(x + dx, y + dy) === G.WATER) && r() < 0.25 && !protect[at(x, y)]) objects.push({ type: "reed", x, y, deco: true });
  if (key === "lake" && land.boat) { for (let t = 0; t < 600; t++) { const x = X(8) + ((r() * X(24)) | 0), y = 6 + ((r() * (H - 12)) | 0); if (get(x, y) === G.DEEP) { objects.push({ type: "boat", x, y, deco: true, water: true }); break; } } }

  const nL = land.lanterns | 0;
  for (let i = 0; i < nL; i++) { const p = pathTiles[Math.floor(((i + 1) / (nL + 1)) * pathTiles.length)]; if (!p) continue; const x = p[0], y = p[1] - 1; if (!blocked[at(x, y)] && !isWater(x, y)) { objects.push({ type: "lantern", x, y, light: true }); blocked[at(x, y)] = 1; } }
  for (let i = 0; i < (land.flags | 0); i++) { const x = start.x + 2 + i * 2, y = start.y - 3; if (inside(x, y) && !blocked[at(x, y)] && !isWater(x, y)) { objects.push({ type: "flag", x, y, deco: true }); } }
  const sx = clamp(start.x + 2, 3, W - 4), sy = clamp(start.y - 2, 3, H - 4); if (!blocked[at(sx, sy)] && !isWater(sx, sy)) { objects.push({ type: "sign", x: sx, y: sy, sign: "welcome" }); blocked[at(sx, sy)] = 1; }

  const reach = () => { const seen = new Uint8Array(W * H), q = [[start.x, start.y]]; seen[at(start.x, start.y)] = 1; while (q.length) { const [x, y] = q.pop(); for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const a = x + dx, b = y + dy; if (!inside(a, b) || seen[at(a, b)]) continue; if (blocked[at(a, b)] || (isWater(a, b) && get(a, b) !== G.PLANK)) continue; seen[at(a, b)] = 1; q.push([a, b]); } } return seen; };
  const targets = [...chestObjs.map((o) => [o.x, o.y + 1]), ...portals.map((p) => [p.x, p.y]), ...pois.map((p) => [p.x, p.y])];
  let seen = reach();
  targets.forEach(([tx, ty]) => {
    if (seen[at(tx, ty)]) return;
    let x = tx, y = ty, guard = 0;
    while (!seen[at(x, y)] && guard++ < 120) { if (isWater(x, y)) set(x, y, G.PLANK); if (!(x === tx && y === ty && chestObjs.some((o) => o.x === x && o.y === y - 1) === false)) blocked[at(x, y)] = 0; blocked[at(x, y)] = 0; objects.forEach((o) => { if (!o.border && !o.chest && !o.portal && o.x === x && o.y === y) o.gone = true; }); const dx = start.x - x, dy = start.y - y; if (Math.abs(dx) > Math.abs(dy)) x += Math.sign(dx); else y += Math.sign(dy); }
    seen = reach();
  });
  const alive = objects.filter((o) => !o.gone);
  objects.length = 0; objects.push(...alive);
  const land_ = [], water_ = [], shore_ = [];
  for (let y = 2; y < H - 2; y++) for (let x = 2; x < W - 2; x++) { const i = at(x, y); if (seen[i] && !blocked[i] && get(x, y) !== G.PLANK) land_.push([x, y]); if ((get(x, y) === G.WATER || get(x, y) === G.DEEP) && !blocked[i]) water_.push([x, y]); if (get(x, y) === G.SAND && !blocked[i] && seen[i] && [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => isWater(x + dx, y + dy))) shore_.push([x, y]); }
  return { key, W, H, ground, variant, blocked, objects, decor, portals, pois, start, land: land_, water: water_, shore: shore_, py, ny, pathTiles, lowerHalf, reachable: seen };
}
