// Parts v2 as the engine bends them itself (engine/core/src/v2, docs/parts-v2.md 「엔진이 직접 그리기」): <out>/kit.json (the
// skeleton, its motions, the body's own skin) and <out>/items/<id>.json, an item each: a top, a bottom, shoes, socks, a
// one-piece outfit (all of its own) or an item over the whole body. Read off the built page (catalog/rig_test/index.html).
// usage: node tools/pose_rig_lab/v2_kit.js <out folder> [<a JSON file: the designer's motions put in too, records of pipeline/motion_v2.py>] [<the motions' names, a JSON list: these alone>]
// (the 출시 tab's 엔진 데이터 too, in the Mac app as well: app/page_script.js. AVATAR_RIG_PAGE: another page)
const puppeteer = require('puppeteer-core'), fs = require('fs'), path = require('path');

// (in the page)
function told(made = []) {
  for (const r of made) MOTIONS[r.name] = { ...madeMotion(r), group: 'released' };
  const { some, found, top, legs, bottom, kit: kitOf } = engineFiles();
  const items = {}, setup = (id) => id.split('/')[1].startsWith('setup');
  const put = (id, parts) => { items[id] = { format: 'avatar-v2-item', version: 1, id, parts }; };
  for (const { id } of PARTS_V2) {
    if (id.includes('#') || id.startsWith('base/') || setup(id)) continue;
    put(id, id.startsWith('top/') ? { top: top(id) } : { bottom: bottom(id) });
  }
  for (const [id, it] of Object.entries(SHOES_V2)) if (!setup(id)) put(id, { shoes: { ...it, ...some({ side: FEET_SIDE[id] }, ['side']) } });
  for (const [id, it] of Object.entries(SOCKS_V2)) if (!setup(id)) put(id, { socks: { ...it, ...some({ side: FEET_SIDE[id] }, ['side']) } });
  for (const id of PARTS_V2.map((it) => it.id).filter((id) => id.startsWith('top/setup')).map((id) => id.slice(4))) {
    const w = setupWorn(id);
    put(id, { top: top(w.top), ...(found(w.bottom) && { bottom: bottom(w.bottom) }), ...(SHOES_V2[w.shoes] && { shoes: { ...SHOES_V2[w.shoes], ...some({ side: FEET_SIDE[w.shoes] }, ['side']) } }), ...(w.socks && { socks: SOCKS_V2[w.socks] }) });
  }
  for (const [id, it] of Object.entries(SPITEMS_V2)) put(id, { special: it });

  // (a hundred-thousandth of a degree or a lab unit: the digits after it were a sixth of the file)
  const motions = {}, short = (v) => typeof v === 'number' ? +v.toFixed(5) : Array.isArray(v) ? v.map(short) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, short(x)])) : v;
  // (two values that would be cut to the same one stay whole: the curve would stop between them, 어지러움's head 0.06 px off)
  const curved = (keys) => keys.map(([f, v], i) => [short(f), [i - 1, i + 1].some((j) => keys[j] && keys[j][1] !== v && short(keys[j][1]) === short(v)) ? v : short(v)]);
  for (const [name, m] of Object.entries(MOTIONS)) {
    if (!m.tracks || m.group === 'made') continue;
    const sf = m.studioFace && STUDIO_FACE.motions[m.studioFace];
    const one = (m) => ({ frames: m.frames, face: sf ? [m.studioFace, m.group === 'studio' ? 1 : sf.frames / m.frames] : null, tracks: Object.fromEntries(Object.entries(m.tracks).map(([ch, keys]) => [ch, curved(keys)])), ...some(m, ['orders', 'front', 'raised', 'round', 'still']), ...(m.ownFace && { look: short(m.faceTracks) }), ...(m.effects && !fxAhead(m) && { effects: short(m.effects) }) });
    motions[name] = { ...one(m), ...(fxAhead(m) && { fx: fxLayers(m) }), ...(m.fits && { fits: Object.fromEntries(Object.entries(m.fits).map(([kind, own]) => [kind, one(own)])) }) };
  }
  return { kit: kitOf(motions), items };
}

module.exports = { told };
if (process.argv[1] === __filename) (async () => {
  const [out, made, only] = process.argv.slice(2);
  if (!out) throw new Error('usage: node tools/pose_rig_lab/v2_kit.js <out folder>');
  const b = await puppeteer.launch(require('../chrome_path'));
  try {
    const p = await b.newPage();
    await p.goto('file://' + (process.env.AVATAR_RIG_PAGE || path.resolve(__dirname, '../../catalog/rig_test/index.html')));
    const { kit, items } = await p.evaluate(told, made ? JSON.parse(fs.readFileSync(made)) : []);
    if (only) kit.motions = Object.fromEntries(JSON.parse(only).map((name) => { if (!kit.motions[name]) throw new Error(`없는 모션입니다: ${name}`); return [name, kit.motions[name]]; }));
    const write = (file, v) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, JSON.stringify(v)); };
    write(path.join(out, 'kit.json'), kit);
    for (const [id, it] of Object.entries(items)) write(path.join(out, 'items', `${id}.json`), it);
    write(path.join(out, 'index.json'), Object.keys(items));
    console.log(`kit.json, ${Object.keys(items).length} items, ${Object.keys(kit.motions).length} motions`);
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
