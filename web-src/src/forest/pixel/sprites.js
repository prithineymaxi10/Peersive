export const T = 16;

export const hash = (a, b = 0, c = 0) => { let h = (a * 374761393 + b * 668265263 + c * 2147483647) | 0; h = (h ^ (h >>> 13)) * 1274126177; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
export const rngFrom = (seed) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
export const strSeed = (s) => { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; };

export function canvas(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; const x = c.getContext("2d"); x.imageSmoothingEnabled = false; return [c, x]; }
const px = (x, a, b, w, h, col) => { x.fillStyle = col; x.fillRect(a, b, w, h); };
const disc = (x, cx, cy, r, col) => { x.fillStyle = col; for (let j = -r; j <= r; j++) { const w = Math.floor(Math.sqrt(r * r + 0.5 - j * j)); x.fillRect(cx - w, cy + j, w * 2 + 1, 1); } };
const shade = (hex, k) => { const n = parseInt(hex.slice(1), 16); const f = (v) => Math.max(0, Math.min(255, Math.round(v * k))); return `rgb(${f(n >> 16)},${f((n >> 8) & 255)},${f(n & 255)})`; };
const mix = (a, b, t) => { const p = (h) => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)]; const A = p(a), B = p(b); return `rgb(${A.map((v, i) => Math.round(v + (B[i] - v) * t)).join(",")})`; };

export const BIOMES = {
  meadow: { ground: "#7cc55a", alt: "#6bb34c", dark: "#58a043", water: "#4aa3df", deep: "#2f7fc0", sand: "#e9d9a0", path: "#d9b982", leaf: ["#3f9f3f", "#58b84a", "#2f7f35"], trunk: "#7a5230", pine: false, sky: "#bfe8ff", flowers: ["#f06292", "#ffd54f", "#ba68c8", "#ffffff", "#ff8a65"] },
  woods: { ground: "#4f9a4a", alt: "#438b44", dark: "#35763a", water: "#3f94a8", deep: "#2d7084", sand: "#cdbd8a", path: "#b79a6a", leaf: ["#2d7a3a", "#3e9448", "#215f2e"], trunk: "#5f4026", pine: true, sky: "#cfe9d8", flowers: ["#ffd54f", "#ffffff", "#9575cd"] },
  lake: { ground: "#86c968", alt: "#76bb5c", dark: "#62a54c", water: "#4fb3e8", deep: "#2b86cb", sand: "#efe0a8", path: "#dcc08a", leaf: ["#46a24a", "#62bb54", "#35863b"], trunk: "#7a5230", pine: false, sky: "#c9ecff", flowers: ["#f8bbd0", "#ffffff", "#ffe082"] },
  dunes: { ground: "#e7c777", alt: "#dcb865", dark: "#cfa755", water: "#38b6c9", deep: "#238fa5", sand: "#f1d58c", path: "#c9a063", leaf: ["#5b9a4a", "#74b25a", "#477f3a"], trunk: "#8a6a3c", pine: false, sky: "#ffe6b0", flowers: ["#ff8a65", "#ffd54f"] },
  amber: { ground: "#c9a04a", alt: "#bb9140", dark: "#a67f36", water: "#4f95b8", deep: "#37789b", sand: "#e3cb8a", path: "#a98456", leaf: ["#d9741f", "#e8a02a", "#b5481b"], trunk: "#6b4328", pine: false, sky: "#ffe3b3", flowers: ["#ff7043", "#ffca28", "#8d6e63"] },
  frost: { ground: "#e6f1f7", alt: "#d6e6f0", dark: "#c3d8e6", water: "#8fd0ee", deep: "#5fa8d3", sand: "#dfe9ef", path: "#b8c9d6", leaf: ["#2f7f68", "#3f9a80", "#216653"], trunk: "#6b5240", pine: true, sky: "#d6ecff", flowers: ["#90caf9", "#ffffff"] },
  starlight: { ground: "#3d6a8a", alt: "#355f7e", dark: "#2c5170", water: "#2d6fb3", deep: "#1f4f8e", sand: "#9ab6c8", path: "#7aa0b8", leaf: ["#5b6fd6", "#7c8cf0", "#4656b8"], trunk: "#4a3f6b", pine: false, sky: "#1b2a55", flowers: ["#ffe082", "#b39ddb", "#80deea"] },
};

export const G = { GRASS: 0, DARK: 1, WATER: 2, DEEP: 3, SAND: 4, PATH: 5, SNOW: 6, ICE: 7, ROCK: 8, PLANK: 9 };
export const SOLID_GROUND = new Set([G.WATER, G.DEEP]);

function paintGround(x, id, pal, r, biome) {
  const base = { [G.GRASS]: pal.ground, [G.DARK]: pal.dark, [G.WATER]: pal.water, [G.DEEP]: pal.deep, [G.SAND]: pal.sand, [G.PATH]: pal.path, [G.SNOW]: "#f4fafe", [G.ICE]: "#bfe4f5", [G.ROCK]: "#9aa3a8", [G.PLANK]: "#a9763e" }[id];
  px(x, 0, 0, T, T, base);
  if (id === G.GRASS || id === G.DARK) {
    const hi = id === G.GRASS ? pal.alt : pal.ground, lo = id === G.GRASS ? pal.dark : shade(pal.dark, 0.9);
    for (let i = 0; i < 9; i++) px(x, (r() * 14) | 0, (r() * 14) | 0, 2, 1, r() < 0.5 ? hi : lo);
    if (biome === "dunes") { px(x, 2, 4, 7, 1, lo); px(x, 6, 11, 8, 1, lo); px(x, 3, 12, 3, 1, hi); }
    else if (biome === "frost") { px(x, 3, 5, 5, 1, "#ffffff"); px(x, 8, 12, 5, 1, "#ffffff"); }
    else for (let i = 0; i < 3; i++) { const a = (r() * 13) | 0, b = 2 + ((r() * 12) | 0); px(x, a, b, 1, 2, lo); px(x, a + 1, b - 1, 1, 1, lo); }
  } else if (id === G.SAND) {
    const lo = shade(pal.sand, 0.93), hi = shade(pal.sand, 1.05);
    for (let i = 0; i < 10; i++) px(x, (r() * 15) | 0, (r() * 15) | 0, 1, 1, r() < 0.6 ? lo : hi);
    if (biome === "dunes") { px(x, 1, 5, 6, 1, lo); px(x, 8, 11, 6, 1, lo); }
  } else if (id === G.PATH) {
    const lo = shade(pal.path, 0.9), hi = shade(pal.path, 1.08);
    for (let i = 0; i < 9; i++) px(x, (r() * 14) | 0, (r() * 14) | 0, 2, 1, r() < 0.5 ? lo : hi);
    for (let i = 0; i < 2; i++) px(x, (r() * 13) | 0, (r() * 13) | 0, 2, 2, "#b8a687");
  } else if (id === G.SNOW) {
    for (let i = 0; i < 9; i++) px(x, (r() * 14) | 0, (r() * 14) | 0, 2, 1, r() < 0.6 ? "#dcecf6" : "#ffffff");
  } else if (id === G.ICE) {
    for (let i = 0; i < 4; i++) { const a = (r() * 10) | 0, b = (r() * 14) | 0; px(x, a, b, 4 + ((r() * 3) | 0), 1, "#e9f7ff"); }
    px(x, 3, 3, 1, 5, "#95c8e0");
  } else if (id === G.ROCK) {
    for (let i = 0; i < 8; i++) px(x, (r() * 14) | 0, (r() * 14) | 0, 2, 2, r() < 0.5 ? "#868e93" : "#aeb6ba");
  } else if (id === G.WATER || id === G.DEEP) {
    const hi = id === G.WATER ? shade(pal.water, 1.18) : shade(pal.deep, 1.2);
    for (let i = 0; i < 3; i++) px(x, (r() * 10) | 0, 2 + ((r() * 12) | 0), 4, 1, hi);
  } else if (id === G.PLANK) {
    for (let i = 0; i < 4; i++) { px(x, 0, i * 4, T, 1, "#7d5428"); px(x, 0, i * 4 + 1, T, 3, i % 2 ? "#b4813f" : "#a9763e"); }
    px(x, 0, 0, 1, T, "#7d5428"); px(x, 15, 0, 1, T, "#7d5428");
  }
}

export function makeGround(biome) {
  const pal = BIOMES[biome], ids = Object.values(G), [c, x] = canvas(T * 4, T * ids.length);
  ids.forEach((id) => { for (let v = 0; v < 4; v++) { x.save(); x.translate(v * T, id * T); x.beginPath(); x.rect(0, 0, T, T); x.clip(); paintGround(x, id, pal, rngFrom(id * 97 + v * 13 + strSeed(biome)), biome); x.restore(); } });
  return (ctx, id, v, dx, dy) => ctx.drawImage(c, v * T, id * T, T, T, dx, dy, T, T);
}

function sprite(w, h, ox, oy, fn) { const [c, x] = canvas(w, h); fn(x); return { c, w, h, ox, oy }; }

export function makeObjects(biome) {
  const pal = BIOMES[biome], L = pal.leaf, o = {};
  const roundTree = (leaf, snow) => sprite(24, 32, 12, 30, (x) => {
    x.fillStyle = "rgba(0,0,0,.18)"; x.fillRect(4, 28, 16, 3);
    px(x, 10, 18, 4, 12, pal.trunk); px(x, 10, 18, 1, 12, shade(pal.trunk, 0.75)); px(x, 13, 18, 1, 12, shade(pal.trunk, 1.15)); px(x, 8, 28, 8, 2, pal.trunk);
    disc(x, 12, 10, 10, shade(leaf[2], 0.8)); disc(x, 12, 10, 9, leaf[0]); disc(x, 7, 13, 6, leaf[0]); disc(x, 17, 13, 6, leaf[0]);
    disc(x, 9, 7, 5, leaf[1]); disc(x, 15, 9, 4, leaf[1]); px(x, 7, 5, 3, 2, shade(leaf[1], 1.2)); px(x, 16, 8, 2, 2, shade(leaf[1], 1.2));
    px(x, 5, 16, 3, 2, leaf[2]); px(x, 15, 17, 4, 2, leaf[2]); px(x, 10, 14, 2, 2, leaf[2]);
    if (snow) { px(x, 6, 3, 8, 2, "#fff"); px(x, 10, 1, 4, 2, "#fff"); px(x, 14, 8, 4, 2, "#fff"); px(x, 4, 12, 3, 2, "#fff"); }
  });
  const pine = (snow) => sprite(20, 32, 10, 30, (x) => {
    x.fillStyle = "rgba(0,0,0,.18)"; x.fillRect(3, 28, 14, 3);
    px(x, 8, 24, 4, 6, pal.trunk); px(x, 8, 24, 1, 6, shade(pal.trunk, 0.75));
    const tiers = [[18, 20, 4], [12, 16, 10], [6, 12, 16], [0, 8, 22]];
    tiers.forEach(([top, hw, bot], i) => { for (let j = 0; j < 9; j++) { const w = Math.round(2 + (hw - 2) * j / 8); x.fillStyle = j > 5 ? L[2] : L[i % 2 ? 1 : 0]; x.fillRect(10 - w / 2, top + j + 1, w, 1); if (j === 4 || j === 7) { x.fillStyle = L[2]; x.fillRect(10 + w / 2 - 2, top + j + 1, 2, 1); } } });
    if (snow) { px(x, 8, 2, 4, 2, "#fff"); px(x, 5, 9, 4, 2, "#fff"); px(x, 11, 14, 5, 2, "#fff"); px(x, 3, 20, 4, 2, "#fff"); px(x, 12, 24, 4, 2, "#fff"); }
  });
  o.treeRound = roundTree(L, false); o.treeSnow = roundTree([ "#6aa58f", "#86bda7", "#4f8d78"], true); o.pine = pine(false); o.pineSnow = pine(true);
  o.treeAutumn = [roundTree(["#d9741f", "#e8a02a", "#b5481b"], false), roundTree(["#c63e1c", "#e86a2a", "#9b2c14"], false), roundTree(["#e0a928", "#f2c94c", "#bd8420"], false)];
  o.treeNight = roundTree(["#5b6fd6", "#8e9cf5", "#4050b0"], false);
  o.palm = sprite(24, 32, 12, 30, (x) => {
    x.fillStyle = "rgba(0,0,0,.16)"; x.fillRect(5, 28, 14, 3);
    for (let i = 0; i < 20; i++) px(x, 11 + Math.round(Math.sin(i / 7) * 2), 29 - i, 3, 1, i % 4 ? "#9c6b3c" : "#7e5530");
    const fr = [[-9, -3], [-6, -7], [6, -7], [9, -3], [0, -9]]; fr.forEach(([dx, dy]) => { for (let t = 0; t <= 8; t++) px(x, 12 + Math.round(dx * t / 8), 8 + Math.round(dy * t / 8 + (t * t) / 22), 3, 2, t % 2 ? "#4ea04a" : "#3b8a3d"); });
    px(x, 11, 8, 4, 3, "#2f6f35"); px(x, 12, 11, 2, 2, "#7a5230");
  });
  o.cactus = sprite(16, 24, 8, 23, (x) => { x.fillStyle = "rgba(0,0,0,.16)"; x.fillRect(2, 20, 12, 3); px(x, 6, 4, 4, 18, "#3f9a4a"); px(x, 6, 4, 1, 18, "#2f7c3a"); px(x, 2, 9, 4, 3, "#3f9a4a"); px(x, 2, 6, 3, 4, "#3f9a4a"); px(x, 10, 11, 4, 3, "#3f9a4a"); px(x, 11, 8, 3, 4, "#3f9a4a"); px(x, 5, 3, 6, 2, "#52b35a"); [[8, 7], [7, 14], [12, 9], [3, 8]].forEach(([a, b]) => px(x, a, b, 1, 1, "#e8f2c0")); px(x, 7, 2, 2, 2, "#ff6f91"); });
  o.rock = sprite(16, 14, 8, 13, (x) => { x.fillStyle = "rgba(0,0,0,.18)"; x.fillRect(1, 11, 14, 3); disc(x, 8, 8, 6, "#6f787d"); disc(x, 8, 7, 5, "#939ca1"); px(x, 5, 4, 4, 2, "#b9c1c5"); px(x, 9, 9, 4, 2, "#7d868b"); });
  o.rockSnow = sprite(16, 14, 8, 13, (x) => { x.fillStyle = "rgba(0,0,0,.14)"; x.fillRect(1, 11, 14, 3); disc(x, 8, 8, 6, "#7d8a93"); disc(x, 8, 7, 5, "#a5b2ba"); px(x, 4, 3, 8, 3, "#fff"); });
  o.bush = sprite(16, 14, 8, 13, (x) => { x.fillStyle = "rgba(0,0,0,.15)"; x.fillRect(1, 11, 14, 3); disc(x, 8, 8, 6, shade(L[2], 0.9)); disc(x, 5, 8, 4, L[0]); disc(x, 11, 8, 4, L[0]); disc(x, 8, 6, 4, L[1]); px(x, 6, 4, 2, 1, shade(L[1], 1.2)); if (biome !== "frost") [[4, 8], [10, 7], [8, 10]].forEach(([a, b], i) => px(x, a, b, 2, 2, pal.flowers[i % pal.flowers.length])); });
  o.stump = sprite(16, 14, 8, 13, (x) => { x.fillStyle = "rgba(0,0,0,.15)"; x.fillRect(2, 11, 12, 3); px(x, 4, 5, 8, 7, pal.trunk); px(x, 4, 4, 8, 3, "#c79a5e"); px(x, 6, 5, 4, 1, "#a37a45"); });
  o.mushroom = sprite(16, 16, 8, 14, (x) => { px(x, 7, 9, 3, 4, "#f4efe6"); disc(x, 8, 8, 4, "#d94f4f"); px(x, 4, 8, 9, 2, "#d94f4f"); px(x, 6, 6, 2, 2, "#fff"); px(x, 10, 8, 2, 2, "#fff"); disc(x, 3, 12, 2, "#e07b5a"); px(x, 3, 12, 1, 2, "#f4efe6"); });
  o.lily = sprite(16, 16, 8, 8, (x) => { disc(x, 8, 8, 5, "#2f9c52"); px(x, 8, 8, 6, 1, "rgba(0,0,0,0)"); x.clearRect(8, 7, 6, 2); px(x, 6, 6, 2, 2, "#ffb3c7"); px(x, 5, 6, 1, 1, "#ff80a6"); });
  o.reed = sprite(16, 20, 8, 19, (x) => { [[4, 4], [7, 1], [10, 5], [12, 8]].forEach(([a, b]) => { px(x, a, b, 1, 17 - b, "#6f9a3c"); px(x, a - 1, b, 3, 4, "#8a5a32"); px(x, a, b - 1, 1, 1, "#8a5a32"); }); });
  o.sign = sprite(16, 20, 8, 19, (x) => { x.fillStyle = "rgba(0,0,0,.15)"; x.fillRect(3, 17, 10, 3); px(x, 7, 9, 2, 9, "#7a5230"); px(x, 2, 2, 12, 8, "#b4813f"); px(x, 2, 2, 12, 1, "#e0b46a"); px(x, 2, 9, 12, 1, "#7a5230"); px(x, 4, 4, 8, 1, "#5a3b1c"); px(x, 4, 6, 6, 1, "#5a3b1c"); });
  o.lantern = sprite(12, 24, 6, 23, (x) => { x.fillStyle = "rgba(0,0,0,.15)"; x.fillRect(1, 21, 10, 3); px(x, 5, 8, 2, 14, "#4a4a55"); px(x, 3, 3, 6, 6, "#ffe27a"); px(x, 4, 4, 4, 4, "#fff4c0"); px(x, 2, 2, 8, 1, "#3d3d48"); px(x, 2, 9, 8, 1, "#3d3d48"); px(x, 3, 1, 6, 1, "#3d3d48"); });
  o.flag = sprite(14, 24, 7, 23, (x) => { px(x, 6, 3, 1, 20, "#6b5a45"); px(x, 7, 3, 7, 5, "#ef5a6f"); px(x, 7, 5, 5, 1, "#ff93a2"); px(x, 6, 2, 3, 1, "#ffd54f"); });
  o.campfire = sprite(16, 18, 8, 16, (x) => { [[2, 12], [11, 12], [4, 14], [9, 14]].forEach(([a, b]) => px(x, a, b, 4, 2, "#6f4a2a")); px(x, 3, 13, 10, 2, "#4a3320"); px(x, 6, 5, 4, 8, "#ff8c1a"); px(x, 5, 8, 6, 5, "#ff8c1a"); px(x, 7, 7, 2, 6, "#ffd23f"); px(x, 7, 3, 2, 3, "#ff5a1a"); });
  o.chestClosed = sprite(16, 16, 8, 15, (x) => { x.fillStyle = "rgba(0,0,0,.2)"; x.fillRect(1, 13, 14, 3); px(x, 2, 6, 12, 8, "#9a5a24"); px(x, 2, 3, 12, 4, "#b8722e"); px(x, 2, 3, 12, 1, "#d6944a"); px(x, 2, 6, 12, 1, "#6f3d14"); px(x, 7, 5, 2, 5, "#ffd54f"); px(x, 7, 8, 2, 1, "#c8960b"); px(x, 2, 3, 1, 11, "#7a4416"); px(x, 13, 3, 1, 11, "#7a4416"); });
  o.chestOpen = sprite(16, 20, 8, 19, (x) => { x.fillStyle = "rgba(0,0,0,.2)"; x.fillRect(1, 17, 14, 3); px(x, 2, 10, 12, 8, "#9a5a24"); px(x, 2, 10, 12, 1, "#6f3d14"); px(x, 3, 11, 10, 2, "#3c2108"); px(x, 3, 1, 10, 4, "#b8722e"); px(x, 3, 4, 10, 4, "#7a4416"); px(x, 5, 8, 6, 3, "#ffe27a"); px(x, 6, 7, 2, 2, "#fff4c0"); px(x, 10, 8, 2, 2, "#ffd54f"); });
  o.cabin = sprite(48, 48, 24, 46, (x) => {
    x.fillStyle = "rgba(0,0,0,.18)"; x.fillRect(3, 42, 42, 5);
    px(x, 5, 20, 38, 26, "#b37c45"); for (let i = 0; i < 6; i++) px(x, 5, 20 + i * 4 + 3, 38, 1, "#8a5a2c");
    px(x, 5, 20, 2, 26, "#8a5a2c"); px(x, 41, 20, 2, 26, "#8a5a2c");
    for (let j = 0; j < 16; j++) { const w = 46 - j * 2; px(x, 24 - w / 2, 4 + j, w, 1, j % 4 === 3 ? "#7a2f2f" : "#b94a48"); } px(x, 3, 19, 42, 2, "#7a2f2f");
    px(x, 19, 28, 10, 18, "#6f4420"); px(x, 20, 29, 8, 17, "#8b5a2b"); px(x, 26, 38, 2, 2, "#ffd54f");
    px(x, 8, 26, 8, 8, "#e9f6ff"); px(x, 8, 26, 8, 1, "#6f4420"); px(x, 8, 33, 8, 1, "#6f4420"); px(x, 12, 26, 1, 8, "#6f4420"); px(x, 32, 26, 8, 8, "#ffe9a0"); px(x, 36, 26, 1, 8, "#6f4420");
    px(x, 34, 2, 5, 10, "#8a5a2c"); px(x, 34, 2, 5, 2, "#6f4420");
  });
  o.windmill = sprite(40, 56, 20, 54, (x) => {
    x.fillStyle = "rgba(0,0,0,.18)"; x.fillRect(4, 50, 32, 5);
    for (let j = 0; j < 36; j++) { const w = 22 - Math.floor(j / 3); px(x, 20 - w / 2, 18 + j, w, 1, j % 6 === 0 ? "#cfc2a8" : "#ece3cf"); } px(x, 14, 40, 12, 14, "#7a5230");
    for (let j = 0; j < 8; j++) px(x, 20 - (14 - j) / 2, 12 + j, 14 - j, 1, "#b94a48"); px(x, 18, 17, 4, 4, "#5a3b1c");
  });
  o.windmillBlades = sprite(40, 40, 20, 20, (x) => { x.translate(20, 20); [0, 1, 2, 3].forEach((i) => { x.save(); x.rotate((i * Math.PI) / 2); px(x, -1, -18, 2, 18, "#8b6b3d"); px(x, 1, -17, 7, 8, "#fff7e0"); px(x, 1, -17, 7, 1, "#cdb98a"); x.restore(); }); disc(x, 0, 0, 2, "#5a3b1c"); });
  o.boat = sprite(24, 14, 12, 12, (x) => { px(x, 2, 7, 20, 4, "#8a5a2c"); px(x, 4, 11, 16, 1, "#6f4420"); px(x, 12, 1, 1, 7, "#6f4420"); px(x, 13, 1, 6, 5, "#fff3d6"); px(x, 1, 6, 22, 1, "#b4813f"); });
  o.igloo = sprite(32, 26, 16, 25, (x) => { x.fillStyle = "rgba(0,0,0,.14)"; x.fillRect(2, 22, 28, 4); disc(x, 16, 16, 13, "#d9edf7"); x.clearRect(0, 17, 32, 9); px(x, 3, 17, 26, 8, "#d9edf7"); disc(x, 16, 14, 11, "#f4fafe"); for (let i = 0; i < 3; i++) px(x, 6, 8 + i * 5, 20, 1, "#bcd9e8"); px(x, 12, 15, 8, 10, "#2e4a63"); disc(x, 16, 15, 4, "#2e4a63"); });
  o.tent = sprite(32, 28, 16, 27, (x) => { x.fillStyle = "rgba(0,0,0,.14)"; x.fillRect(2, 24, 28, 4); for (let j = 0; j < 22; j++) { const w = 4 + j * 1.2; px(x, 16 - w / 2, 4 + j, w, 1, j % 5 === 0 ? "#b0742f" : "#d89b4c"); } px(x, 13, 16, 6, 10, "#5a3b1c"); px(x, 15, 1, 2, 4, "#7a5230"); });
  o.star = sprite(7, 7, 3, 3, (x) => { px(x, 3, 0, 1, 7, "#fff4c0"); px(x, 0, 3, 7, 1, "#fff4c0"); px(x, 2, 2, 3, 3, "#fff"); });
  o.crystal = sprite(16, 22, 8, 21, (x) => { x.fillStyle = "rgba(0,0,0,.2)"; x.fillRect(2, 18, 12, 3); [[4, 6, 5, 14, "#6ea8ff"], [8, 1, 5, 19, "#9cc4ff"], [11, 8, 4, 12, "#5a8fe6"]].forEach(([a, b, w, h, c]) => { for (let j = 0; j < h; j++) px(x, a + (j < 3 ? 1 : 0), b + j, j < 3 ? w - 2 : w, 1, c); px(x, a + 1, b + 3, 1, h - 6, "#e5f1ff"); }); });
  o.pier = sprite(16, 16, 8, 14, (x) => { px(x, 2, 4, 3, 10, "#6f4420"); px(x, 11, 4, 3, 10, "#6f4420"); });
  o.arch = (label) => sprite(24, 32, 12, 30, (x) => {
    x.fillStyle = "rgba(0,0,0,.2)"; x.fillRect(2, 27, 20, 4); px(x, 2, 10, 4, 20, "#8b93a1"); px(x, 18, 10, 4, 20, "#8b93a1"); px(x, 2, 10, 1, 20, "#b7bfcc"); px(x, 18, 10, 1, 20, "#b7bfcc");
    for (let j = 0; j < 9; j++) { const w = 20 - j * 0.5 | 0; px(x, 12 - w / 2, 2 + j, w, 1, "#a2abba"); } x.clearRect(6, 10, 12, 22); px(x, 6, 10, 12, 20, "rgba(180,120,255,.55)"); px(x, 8, 12, 8, 16, "rgba(220,190,255,.7)"); px(x, 11, 14, 2, 12, "rgba(255,255,255,.7)");
    px(x, 10, 3, 4, 3, label === "next" ? "#ffd54f" : "#7dd3fc");
  });
  return o;
}

export function makePlayer() {
  const frames = [];
  const skin = "#f2c49b", hair = "#5a3a1e", shirt = "#2f8f6b", shirt2 = "#27775a", pants = "#3c4f8a", boots = "#3b2a1c", cap = "#e8553b", pack = "#d98a2b";
  for (let d = 0; d < 3; d++) {
    frames[d] = [];
    for (let f = 0; f < 3; f++) {
      const [c, x] = canvas(16, 20); const bob = f === 1 ? 0 : f === 2 ? 0 : 0; const leg = f === 1 ? 1 : f === 2 ? -1 : 0;
      x.fillStyle = "rgba(0,0,0,.2)"; x.fillRect(3, 17, 10, 3);
      if (d === 0) {
        px(x, 4, 14 + (leg > 0 ? 0 : 1), 3, 4 - (leg > 0 ? 0 : 1) + 0, pants); px(x, 9, 14 + (leg < 0 ? 0 : 1), 3, 4 - (leg < 0 ? 0 : 1), pants); px(x, 4, 17 - (leg > 0 ? 0 : 0), 3, 2, boots); px(x, 9, 17, 3, 2, boots);
        px(x, 3, 8 + bob, 10, 7, shirt); px(x, 3, 12 + bob, 10, 1, shirt2); px(x, 2, 9 + bob, 2, 5, shirt); px(x, 12, 9 + bob, 2, 5, shirt); px(x, 2, 13, 2, 2, skin); px(x, 12, 13, 2, 2, skin);
        px(x, 4, 1, 8, 8, skin); px(x, 3, 0, 10, 3, cap); px(x, 3, 3, 10, 1, "#c4432b"); px(x, 5, 5, 2, 2, "#2a2a35"); px(x, 9, 5, 2, 2, "#2a2a35"); px(x, 7, 8, 2, 1, "#d9937a");
      } else if (d === 1) {
        px(x, 4, 14 + (leg > 0 ? 1 : 0), 3, 4 - (leg > 0 ? 1 : 0), pants); px(x, 9, 14 + (leg < 0 ? 1 : 0), 3, 4 - (leg < 0 ? 1 : 0), pants); px(x, 4, 17, 3, 2, boots); px(x, 9, 17, 3, 2, boots);
        px(x, 3, 8, 10, 7, shirt); px(x, 2, 9, 2, 5, shirt); px(x, 12, 9, 2, 5, shirt); px(x, 4, 9, 8, 7, pack); px(x, 4, 9, 8, 1, "#f0aa4a"); px(x, 6, 12, 4, 3, "#b87320");
        px(x, 4, 1, 8, 8, hair); px(x, 3, 0, 10, 3, cap); px(x, 3, 3, 10, 1, "#c4432b");
      } else {
        px(x, 5, 14, 3, 4 + (leg > 0 ? 0 : 0), pants); px(x, 8 + leg, 14, 3, 4, pants); px(x, 5 - (leg > 0 ? 0 : 0), 17, 4, 2, boots); px(x, 8 + leg, 17, 4, 2, boots);
        px(x, 5, 8, 7, 7, shirt); px(x, 5, 12, 7, 1, shirt2); px(x, 3, 8, 4, 8, pack); px(x, 3, 8, 4, 1, "#f0aa4a"); px(x, 8 + leg, 9, 3, 5, shirt); px(x, 8 + leg, 13, 3, 2, skin);
        px(x, 5, 1, 8, 8, skin); px(x, 4, 0, 9, 3, cap); px(x, 3, 2, 3, 2, cap); px(x, 4, 3, 9, 1, "#c4432b"); px(x, 10, 5, 2, 2, "#2a2a35"); px(x, 5, 3, 3, 6, hair); px(x, 12, 7, 2, 1, "#d9937a");
      }
      frames[d][f] = c;
    }
  }
  return frames;
}

export const ANIMAL_LOOK = {
  rabbit: { kind: "rabbit", body: "#e9dfd0", belly: "#fff", accent: "#f2a0a6" }, mouse: { kind: "quad", s: 0.6, body: "#b59a7a", belly: "#e7d9c2", ears: "round", tail: "thin", accent: "#e8a3a3" },
  pony: { kind: "quad", s: 1.15, body: "#c58a52", belly: "#d7a370", ears: "point", tail: "bushy", mane: "#5a3a1e", tailcol: "#5a3a1e", accent: "#fff" },
  bee: { kind: "insect", body: "#ffd23f", stripe: "#2b2b2b", wing: "#dff3ff" }, butterfly: { kind: "insect", body: "#6b4a8a", wing: "#ff8fb1", wing2: "#ffd1e0", big: true }, hummingbird: { kind: "bird", s: 0.55, body: "#2fa87a", belly: "#e8f6ee", beak: "long", accent: "#e8423b", hover: true },
  ladybug: { kind: "round", s: 0.5, body: "#e53935", belly: "#2b2b2b", dots: true, legs: "#2b2b2b" }, dragonfly: { kind: "insect", body: "#27a3c9", wing: "#cdeeff", long: true, hover: true },
  frog: { kind: "frog", body: "#5fbf4a", belly: "#c9ec9a" }, koi: { kind: "fish", body: "#ff7b3a", belly: "#fff", accent: "#ffffff" }, duck: { kind: "bird", body: "#f4f0e6", belly: "#fff", head: "#1d8a5e", beak: "#f2b632", water: true },
  heron: { kind: "bird", tall: true, body: "#9fb2c6", belly: "#eef2f6", beak: "long", beakcol: "#e7a63a", legcol: "#c78f3a" }, turtle: { kind: "round", s: 0.9, body: "#5f8f4a", belly: "#8ec36c", shell: true, legs: "#78a85a" },
  otter: { kind: "quad", s: 0.9, body: "#7a5539", belly: "#e6cfae", ears: "round", tail: "thin", long: true }, swan: { kind: "bird", tall: true, body: "#f7f7f7", belly: "#fff", beak: "short", beakcol: "#f09a38", water: true, neck: true },
  beaver: { kind: "quad", s: 0.95, body: "#8a5a35", belly: "#b98a5a", ears: "round", tail: "flat", teeth: true }, seal: { kind: "quad", s: 1.05, body: "#8e9aa8", belly: "#d9e0e8", ears: "none", tail: "none", long: true, water: true },
  deer: { kind: "quad", s: 1.1, body: "#b5773b", belly: "#e6c79a", ears: "point", tail: "short", horns: "antlers", spots: true, tall: true }, stag: { kind: "quad", s: 1.25, body: "#8a5a2e", belly: "#cfa56e", ears: "point", tail: "short", horns: "bigantlers", tall: true },
  fox: { kind: "quad", body: "#e67e22", belly: "#fff3e0", ears: "point", tail: "bushy", tailtip: "#fff", legs: "#3d2a1a" }, wolf: { kind: "quad", s: 1.15, body: "#8d949c", belly: "#d3d8dd", ears: "point", tail: "bushy", legs: "#5e646b" },
  bear: { kind: "quad", s: 1.4, body: "#6b4a33", belly: "#8a6446", ears: "round", tail: "short", legs: "#52382a", big: true }, hedgehog: { kind: "hedge", body: "#8a6a4a", spikes: "#4a3a2a", belly: "#e7c9a5" },
  squirrel: { kind: "squirrel", body: "#c0602b", belly: "#f4dfc4", tailcol: "#d77a3a" }, owl: { kind: "owl", body: "#8b6a4a", belly: "#e8d5b5", face: "#f4e8d0" }, snowy_owl: { kind: "owl", body: "#f2f4f6", belly: "#ffffff", face: "#ffffff", spots: "#8a949e", eyes: "#ffcc33" },
  bluebird: { kind: "bird", s: 0.7, body: "#3f7fd6", belly: "#f1b57a", beak: "short", beakcol: "#2b2b2b" }, woodpecker: { kind: "bird", s: 0.8, body: "#2b2b30", belly: "#f4f4f4", beak: "long", crown: "#e8423b", beakcol: "#555" },
  eagle: { kind: "bird", s: 1.25, body: "#5a3b22", belly: "#8a6040", head: "#f4f1ea", beak: "hook", beakcol: "#f2b632", wings: true }, pheasant: { kind: "bird", s: 0.95, body: "#b0662c", belly: "#7a3f18", head: "#1c7a5e", beak: "short", beakcol: "#d9c98f", longtail: true, ring: true },
  boar: { kind: "quad", s: 1.1, body: "#5d4a3e", belly: "#7a6455", ears: "point", tail: "thin", tusk: true, big: true }, raccoon: { kind: "quad", s: 0.9, body: "#8a8f94", belly: "#c9cdd1", ears: "round", tail: "ring", mask: true },
  camel: { kind: "quad", s: 1.3, body: "#d3a566", belly: "#e8c690", ears: "round", tail: "thin", hump: true, tall: true }, fennec: { kind: "quad", s: 0.75, body: "#e8cf9f", belly: "#fff6e3", ears: "big", tail: "bushy" },
  lizard: { kind: "lizard", body: "#b9a64a", belly: "#e9dc9a" }, badger: { kind: "quad", s: 0.95, body: "#6f7378", belly: "#4b4f54", ears: "round", tail: "short", stripe: true },
  arctic_fox: { kind: "quad", s: 0.9, body: "#f6fafc", belly: "#ffffff", ears: "point", tail: "bushy", legs: "#d8e3ea" }, goat: { kind: "quad", s: 1.0, body: "#f1ede3", belly: "#ffffff", ears: "point", tail: "short", horns: "horns", beard: true },
  firefly: { kind: "insect", s: 0.5, body: "#3d3d4a", glow: "#e8ff6a", wing: "#cfe6ff", fly: true }, bat: { kind: "bat", body: "#4a3a5e", wing: "#6b5a85" }, crab: { kind: "crab", body: "#e5503f", belly: "#f08a6a" },
};
export const FLYERS = new Set(["bee", "butterfly", "hummingbird", "dragonfly", "eagle", "firefly", "bat", "bluebird"]);
export const WATER_ONLY = new Set(["koi", "swan", "duck", "seal"]);
export const SHORE = new Set(["turtle", "otter", "frog", "beaver", "heron", "crab"]);

function drawAnimal(x, look, f, dir) {
  const k = look.kind, b = look.body, bl = look.belly || shade(b, 1.2), dk = shade(b, 0.7), eye = "#1b1b24", up = f ? 1 : 0;
  x.fillStyle = "rgba(0,0,0,.18)"; const sw = look.big ? 12 : look.s && look.s < 0.7 ? 5 : 9; x.fillRect(8 - sw / 2, 14, sw, 2);
  if (k === "quad") {
    const s = look.s || 1, W = Math.round(9 * Math.min(s, 1.3)), H = Math.round(5 * Math.min(s, 1.25)), bx = 3, by = 14 - H - (look.tall ? 4 : 2) - (s > 1.2 ? 1 : 0), legc = look.legs || dk, lh = 14 - (by + H);
    const lw = look.long ? 3 : 2;
    px(x, bx + 1, by + H, 2, lh - (up ? 1 : 0), legc); px(x, bx + W - 3, by + H, 2, lh - (up ? 0 : 1), legc); px(x, bx + 3, by + H, 2, lh - (up ? 0 : 1), shade(legc, 0.85)); px(x, bx + W - 5, by + H, 2, lh - (up ? 1 : 0), shade(legc, 0.85));
    if (look.tail === "bushy") { px(x, bx - 3, by - 1, 4, 3, look.tailcol || b); px(x, bx - 4, by, 2, 2, look.tailtip || shade(look.tailcol || b, 1.15)); }
    else if (look.tail === "ring") { px(x, bx - 3, by, 4, 3, "#777c80"); px(x, bx - 2, by, 1, 3, "#2b2b30"); px(x, bx - 1, by, 1, 3, "#2b2b30"); }
    else if (look.tail === "flat") px(x, bx - 4, by + 2, 5, 2, "#5a3b22"); else if (look.tail === "thin") px(x, bx - 3, by + 1, 4, 1, shade(b, 0.8)); else if (look.tail === "short") px(x, bx - 1, by, 2, 2, bl);
    px(x, bx, by, W, H, b); px(x, bx + 1, by + H - 2, W - 2, 2, bl); px(x, bx, by, W, 1, shade(b, 1.12));
    if (look.hump) { disc(x, bx + 4, by - 1, 3, b); px(x, bx + 2, by, 5, 2, b); }
    if (look.stripe) { px(x, bx + 1, by + 1, W, 1, "#f1f1f1"); px(x, bx + 1, by + 2, W, 1, "#f1f1f1"); }
    if (look.spots) [[4, 2], [6, 3], [8, 2]].forEach(([a, c]) => px(x, bx + a, by + c, 1, 1, "#fff3dc"));
    if (look.mane) px(x, bx + W - 3, by - 2, 3, 3, look.mane);
    const hx = bx + W - 1, hy = by - (look.tall ? 3 : 1), hs = look.big ? 6 : 5;
    px(x, hx - (look.tall ? 0 : 1), hy + 2, 3, 3, b); if (look.tall) px(x, hx, hy + 2, 3, 4, b);
    px(x, hx, hy, hs, hs - 1, b); px(x, hx + hs - 2, hy + 2, 3, 2, bl); px(x, hx + hs, hy + 2, 1, 1, "#2b2b30");
    px(x, hx + 3, hy + 1, 1, 1, eye); if (look.mask) px(x, hx + 1, hy + 1, 4, 2, "#2b2b30"), px(x, hx + 3, hy + 1, 1, 1, "#fff");
    if (look.tusk) px(x, hx + hs - 1, hy + 4, 1, 2, "#fff4d6");
    if (look.teeth) px(x, hx + hs - 1, hy + 4, 1, 1, "#fff");
    if (look.beard) px(x, hx + 2, hy + 4, 1, 2, "#fff");
    if (look.ears === "point") px(x, hx + 1, hy - 2, 1, 2, b), px(x, hx + 3, hy - 2, 1, 2, b), px(x, hx + 1, hy - 1, 1, 1, "#f2a0a6");
    else if (look.ears === "round") px(x, hx, hy - 1, 2, 2, dk), px(x, hx + 3, hy - 1, 2, 2, dk);
    else if (look.ears === "big") { px(x, hx, hy - 4, 2, 4, b); px(x, hx + 2, hy - 4, 2, 4, b); px(x, hx + 1, hy - 3, 1, 2, "#f2a0a6"); }
    if (look.horns === "antlers") { px(x, hx + 1, hy - 4, 1, 4, "#e8d3a3"); px(x, hx, hy - 4, 1, 1, "#e8d3a3"); px(x, hx + 3, hy - 4, 1, 4, "#e8d3a3"); px(x, hx + 4, hy - 4, 1, 1, "#e8d3a3"); }
    if (look.horns === "bigantlers") { px(x, hx + 1, hy - 6, 1, 6, "#e8d3a3"); px(x, hx - 1, hy - 6, 2, 1, "#e8d3a3"); px(x, hx, hy - 4, 1, 1, "#e8d3a3"); px(x, hx + 3, hy - 6, 1, 6, "#e8d3a3"); px(x, hx + 4, hy - 6, 2, 1, "#e8d3a3"); px(x, hx + 4, hy - 4, 1, 1, "#e8d3a3"); }
    if (look.horns === "horns") { px(x, hx + 1, hy - 3, 1, 3, "#d9cfa8"); px(x, hx + 3, hy - 3, 1, 3, "#d9cfa8"); px(x, hx, hy - 3, 1, 1, "#d9cfa8"); }
    void lw;
  } else if (k === "rabbit") {
    const hop = up ? 2 : 0; px(x, 3, 8 - hop, 8, 6, b); px(x, 4, 12 - hop, 6, 2, bl); px(x, 1, 9 - hop, 3, 3, "#fff"); px(x, 10, 5 - hop, 5, 5, b); px(x, 14, 7 - hop, 1, 1, "#f2a0a6"); px(x, 12, 6 - hop, 1, 1, eye);
    px(x, 10, 0 - hop + 0, 2, 6, b); px(x, 13, 1 - hop, 2, 5, b); px(x, 11, 1 - hop, 1, 4, look.accent); px(x, 4, 14 - hop, 3, 1, dk); px(x, 9, 14 - hop, 3, 1, dk);
  } else if (k === "squirrel") {
    px(x, 0, 2, 5, 11, look.tailcol); px(x, 1, 1, 4, 3, shade(look.tailcol, 1.2)); px(x, 4, 7, 6, 7, b); px(x, 6, 9, 3, 4, bl); px(x, 8, 4, 5, 5, b); px(x, 12, 6, 2, 2, bl); px(x, 11, 5, 1, 1, eye); px(x, 8, 2, 2, 3, b); px(x, 11, 2, 2, 3, b); px(x, 5 + up, 13, 3, 2, dk); px(x, 9, 13, 3, 2, dk);
  } else if (k === "hedge") {
    disc(x, 8, 9, 5, look.spikes); for (let i = 0; i < 8; i++) px(x, 3 + i, 3 + (i % 2) + (i > 3 ? 3 - i + 3 : i), 1, 2, look.spikes); px(x, 9, 8, 6, 5, bl); px(x, 13, 10, 2, 2, "#2b2b30"); px(x, 11, 9, 1, 1, eye); px(x, 4 + up, 13, 3, 2, dk); px(x, 9, 13, 3, 2, dk);
    for (let i = 0; i < 7; i++) px(x, 2 + i, 5 + Math.abs(3 - i) , 1, 1, shade(look.spikes, 1.5));
  } else if (k === "bird" || k === "owl") {
    const s = look.s || 1, tall = look.tall, hov = look.hover ? (up ? -1 : 0) : 0;
    if (k === "owl") {
      px(x, 4, 4, 9, 10, b); px(x, 6, 8, 5, 5, bl); px(x, 4, 4, 9, 1, shade(b, 1.15)); px(x, 4, 1, 2, 3, b); px(x, 11, 1, 2, 3, b); px(x, 5, 4, 7, 4, look.face); px(x, 6, 5, 2, 2, look.eyes || "#ffb300"); px(x, 9, 5, 2, 2, look.eyes || "#ffb300"); px(x, 7, 5, 1, 1, eye); px(x, 10, 5, 1, 1, eye); px(x, 8, 7, 1, 2, "#e0a040"); px(x, 5, 9, 1, 4, dk); px(x, 12, 9, 1, 4, dk);
      if (look.spots) [[6, 10], [9, 11], [7, 12]].forEach(([a, c]) => px(x, a, c, 1, 1, look.spots)); px(x, 6, 14, 2, 1, "#c9923a"); px(x, 9, 14, 2, 1, "#c9923a");
    } else {
      const bw = Math.round(8 * Math.min(s, 1.2)), bh = Math.round(5 * Math.min(s, 1.2)), by = (tall ? 6 : 8) - (s > 1.1 ? 1 : 0) + hov, legc = look.legcol || "#e0a040";
      if (look.longtail) px(x, 0, by + 1, 5, 2, shade(b, 0.8)), px(x, 0, by + 2, 4, 1, look.belly);
      px(x, 5, by + bh, 1, 14 - by - bh, legc); px(x, 8, by + bh - (up ? 1 : 0), 1, 14 - by - bh + (up ? 1 : 0), legc);
      px(x, 3, by, bw, bh, b); px(x, 4, by + bh - 2, bw - 2, 2, bl); px(x, 3, by, bw, 1, shade(b, 1.15));
      if (look.wings) { px(x, 2, by - 2 + (up ? 1 : -1), 6, 3, shade(b, 0.85)); px(x, 1, by - 4 + (up ? 2 : -1), 3, 3, shade(b, 0.75)); } else px(x, 4, by + 1, 4, 2, shade(b, 0.82));
      if (look.neck) { px(x, 9, by - 6, 2, 7, b); px(x, 9, by - 7, 4, 3, b); px(x, 12, by - 6, 2, 1, look.beakcol); px(x, 11, by - 6, 1, 1, eye); }
      else if (tall) { px(x, 10, by - 5, 2, 6, b); px(x, 10, by - 7, 3, 3, look.head || b); px(x, 12, by - 6, look.beak === "long" ? 4 : 2, 1, look.beakcol || "#e7a63a"); px(x, 11, by - 7, 1, 1, eye); }
      else { px(x, 9, by - 2, 4, 4, look.head || b); px(x, 12, by - 1, look.beak === "long" ? 5 : look.beak === "hook" ? 3 : 2, look.beak === "hook" ? 2 : 1, look.beakcol || look.beak || "#f2b632"); px(x, 11, by - 1, 1, 1, eye); if (look.crown) px(x, 9, by - 3, 3, 1, look.crown); if (look.ring) px(x, 9, by + 2, 3, 1, "#fff"); }
      if (look.accent) px(x, 10, by + 1, 2, 1, look.accent); if (look.hover) px(x, 3, by - 2, 4, 1, "#dff3ff"), px(x, 2, by - 3, 3, 1, "#dff3ff");
    }
  } else if (k === "insect") {
    const flap = up ? 1 : 0, big = look.big, S = look.s || 1;
    if (look.long) { px(x, 2, 8, 12, 1, look.body); px(x, 12, 7, 3, 3, look.body); px(x, 5, 5 - flap, 6, 2, look.wing); px(x, 5, 10 + flap, 6, 2, look.wing); }
    else if (big) { px(x, 7, 5, 2, 7, look.body); px(x, 2, 3 - flap, 5, 5, look.wing); px(x, 9, 3 - flap, 5, 5, look.wing); px(x, 3, 8 + flap, 4, 4, look.wing2); px(x, 9, 8 + flap, 4, 4, look.wing2); px(x, 3, 4 - flap, 2, 2, "#fff"); px(x, 11, 4 - flap, 2, 2, "#fff"); }
    else { px(x, 5, 7, 6, 4, look.body); if (look.stripe) { px(x, 6, 7, 1, 4, look.stripe); px(x, 9, 7, 1, 4, look.stripe); } px(x, 10, 7, 2, 3, "#3d3d4a"); px(x, 11, 7, 1, 1, "#fff"); px(x, 5, 4 - flap, 4, 3, look.wing); px(x, 8, 4 - flap, 3, 3, look.wing); if (look.glow) { disc(x, 4, 9, 2, look.glow); px(x, 3, 8, 3, 3, look.glow); } }
    void S;
  } else if (k === "fish") {
    px(x, 3, 6, 9, 5, b); px(x, 4, 9, 7, 2, bl); px(x, 0, 5 + up, 4, 3, shade(b, 1.1)); px(x, 0, 9 - up, 4, 2, shade(b, 1.1)); px(x, 10, 7, 1, 1, eye); px(x, 5, 6, 2, 2, look.accent); px(x, 8, 8, 2, 2, "#2b2b30"); px(x, 12, 8, 1, 1, shade(b, 0.8));
  } else if (k === "round") {
    const s = look.s || 1; const r = look.shell ? 6 : 4;
    if (look.shell) { disc(x, 8, 9, r, shade(b, 0.8)); disc(x, 8, 8, r - 1, b); x.clearRect(0, 10, 16, 6); px(x, 3, 9, 10, 3, shade(b, 0.8)); px(x, 5, 6, 2, 2, "#7eb35e"); px(x, 9, 6, 2, 2, "#7eb35e"); px(x, 6, 9, 4, 1, shade(b, 0.65)); px(x, 12, 8, 3, 3, look.legs); px(x, 14, 8, 1, 1, eye); px(x, 3 + up, 12, 3, 2, look.legs); px(x, 10, 12, 3, 2, look.legs); }
    else { disc(x, 8, 9, 4, b); x.clearRect(0, 11, 16, 5); px(x, 4, 9, 9, 3, b); px(x, 7, 5, 2, 7, "#2b2b30"); px(x, 11, 8, 3, 3, "#2b2b30"); if (look.dots) [[5, 7], [10, 6], [5, 10]].forEach(([a, c]) => px(x, a, c, 1, 1, "#2b2b30")); px(x, 4, 12 + up, 1, 1, look.legs); px(x, 11, 12, 1, 1, look.legs); void s; }
  } else if (k === "lizard") {
    px(x, 0, 11 + up, 6, 1, b); px(x, 5, 9, 8, 3, b); px(x, 5, 11, 8, 1, bl); px(x, 12, 8, 3, 3, b); px(x, 14, 9, 1, 1, eye); px(x, 6 + up, 12, 2, 2, shade(b, 0.8)); px(x, 11, 12, 2, 2, shade(b, 0.8)); px(x, 7, 8, 1, 1, shade(b, 1.2)); px(x, 9, 8, 1, 1, shade(b, 1.2)); px(x, 14, 11, 2, 1, "#e84a5f");
  } else if (k === "frog") {
    const hop = up ? 2 : 0; px(x, 3, 8 - hop, 10, 5, b); px(x, 4, 11 - hop, 8, 2, bl); disc(x, 5, 7 - hop, 2, b); disc(x, 11, 7 - hop, 2, b); px(x, 4, 6 - hop, 2, 2, "#fff"); px(x, 10, 6 - hop, 2, 2, "#fff"); px(x, 5, 7 - hop, 1, 1, eye); px(x, 11, 7 - hop, 1, 1, eye); px(x, 2, 12 - hop, 3, 2, shade(b, 0.8)); px(x, 11, 12 - hop, 3, 2, shade(b, 0.8)); px(x, 6, 10 - hop, 4, 1, shade(b, 0.7));
  } else if (k === "bat") {
    const fl = up ? 2 : -1; px(x, 7, 6, 3, 5, b); px(x, 7, 4, 3, 3, b); px(x, 7, 3, 1, 2, b); px(x, 9, 3, 1, 2, b); px(x, 8, 5, 1, 1, "#ff6f6f"); px(x, 1, 5 - fl, 6, 2, look.wing); px(x, 0, 6 - fl, 3, 4, look.wing); px(x, 10, 5 - fl, 6, 2, look.wing); px(x, 13, 6 - fl, 3, 4, look.wing); px(x, 3, 7 - fl, 4, 2, shade(look.wing, 0.85)); px(x, 10, 7 - fl, 4, 2, shade(look.wing, 0.85));
  } else if (k === "crab") {
    px(x, 4, 8, 8, 4, b); px(x, 5, 7, 6, 1, b); px(x, 5, 6, 1, 2, "#fff"); px(x, 10, 6, 1, 2, "#fff"); px(x, 5, 5, 1, 1, eye); px(x, 10, 5, 1, 1, eye); px(x, 1, 5 - up, 3, 3, b); px(x, 12, 5 - up, 3, 3, b); px(x, 2, 8, 2, 1, b); px(x, 12, 8, 2, 1, b); for (let i = 0; i < 3; i++) { px(x, 3, 12 + (i % 2 ? up : 0), 1, 2, dk); px(x, 12, 12, 1, 2, dk); } px(x, 6, 10, 4, 1, look.belly);
  }
}

export function makeAnimal(key) {
  const look = ANIMAL_LOOK[key] || { kind: "quad", body: "#999", belly: "#ccc", ears: "round", tail: "short" };
  const out = [[], []];
  for (let f = 0; f < 2; f++) {
    const [c, x] = canvas(16, 16); drawAnimal(x, look, f, 1); out[1][f] = c;
    const [c2, x2] = canvas(16, 16); x2.translate(16, 0); x2.scale(-1, 1); x2.drawImage(c, 0, 0); out[0][f] = c2;
  }
  const sil = [];
  for (let f = 0; f < 2; f++) { const [c, x] = canvas(16, 16); x.drawImage(out[1][f], 0, 0); x.globalCompositeOperation = "source-in"; x.fillStyle = "#1c2433"; x.fillRect(0, 0, 16, 16); sil[f] = c; }
  return { frames: out, sil, look };
}

const urlCache = new Map();
export function animalDataUrl(key, locked = false, scale = 4) {
  const id = `${key}|${locked}|${scale}`; if (urlCache.has(id)) return urlCache.get(id);
  const a = makeAnimal(key), [c, x] = canvas(16 * scale, 16 * scale); x.imageSmoothingEnabled = false; x.drawImage(locked ? a.sil[0] : a.frames[1][0], 0, 0, 16 * scale, 16 * scale);
  const u = c.toDataURL(); urlCache.set(id, u); return u;
}

export const _util = { px, disc, shade, mix };
