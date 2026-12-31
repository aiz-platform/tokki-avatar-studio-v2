// Random outfits of an item Lottie release, each put together as one Lottie the way an app does (item_lottie_merge.js), for the players to draw.
// usage: node outfits.js <release> <out> <outfits a motion> <seed> -> <out>/<motion>_<i>.json, some .lottie files as they are, frames.json, worn.json
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const { merge } = require('../pose_rig_lab/item_lottie_merge.js');
const [rel, out, n, seed] = process.argv.slice(2), R = JSON.parse(fs.readFileSync(path.join(rel, 'release.json')));
let a = +seed + 1; const r = () => (a = (a * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff, one = (l) => l[Math.floor(r() * l.length)];
const cache = {}, read = (f) => cache[f] ||= (() => { const p = path.join(rel, f), z = execFileSync('unzip', ['-Z1', p]).toString().split('\n').find((x) => /^(a|animations)\/.*\.json$/.test(x)); return JSON.parse(execFileSync('unzip', ['-p', p, z], { maxBuffer: 1 << 28 })); })();
const files = new Proxy({}, { get: (_, f) => read(f) }), pool = {}, frames = {}, worn = {};
for (const { slot, item } of R.items) if (!['sample', 'none', 'marks'].includes(item) && item !== 'spitem004') (pool[slot] ||= []).push(item);  // (spitem004 goes round by itself: never one Lottie)
fs.mkdirSync(out, { recursive: true });
for (const m of R.motions) for (let i = 0; i < +n; i++) {
  const w = {}, k = r(), wear = (slot, chance = 1) => { if (pool[slot] && r() < chance) w[slot] = one(pool[slot]); };
  for (const [slot, chance] of [['base'], ['faceexpression'], ['hair'], ['headwear', 0.4], ['faceitem', 0.3], ['beard', 0.1], ['facedeco', 0.3], ['headitem', 0.2], ['bditem', 0.3], ['bddeco', 0.3]]) wear(slot, chance);
  if (k < 0.15 && pool.setup) wear('setup'); else if (k < 0.2 && pool.spitem) wear('spitem'); else { wear('top'); wear('bottom'); wear('shoes', 0.8); wear('socks', 0.5); }
  const name = `${m.name}_${i}.json`;
  fs.writeFileSync(path.join(out, name), JSON.stringify(merge(R, m.name, w, files).lottie));
  frames[name] = [0, 0.12, 0.25, 0.37, 0.5, 0.62, 0.75, 0.88].map((k) => Math.round(k * (m.frames - 1))); worn[name] = w;
}
const own = fs.readdirSync(path.join(rel, 'lottie'), { recursive: true }).filter((f) => f.endsWith('.lottie'));
for (let i = 0; i < 12; i++) { const f = one(own), name = f.replace(/[/\\]/g, '~'); fs.copyFileSync(path.join(rel, 'lottie', f), path.join(out, name)); frames[name] = [0, 12, 24, 36, 48]; }
fs.writeFileSync(path.join(out, 'frames.json'), JSON.stringify(frames)); fs.writeFileSync(path.join(out, 'worn.json'), JSON.stringify(worn, null, 1));
