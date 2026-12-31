// What the engine's checks of the clothes look through (engine/core/src/v2/check.rs), read off the built page: the kit with the
// page's own motions, and each outfit as the page wears it (the sample's clothes with a top or a bottom alone) with the poses of
// the 리깅 테스트 page. Run by engine_check.py.
// usage: node tools/pose_rig_lab/engine_check.js <out .json> [<outfit id> ...]   (none: every top, bottom and one-piece outfit)
const puppeteer = require('puppeteer-core'), fs = require('fs'), path = require('path');
const { told } = require('./v2_kit.js');

// (in the page)
function worn(ids) {
  stopMotion();
  let files, asked;
  const pose = (name) => { rigSvg(clone(POSES[name])); return JSON.parse(asked); };
  rigSvg(clone(POSES[POSE_NAMES[0]]));  // (makes the page's EngineClothes)
  const it = byEngine.of, [wear, svg] = [it.wear.bind(it), it.svg.bind(it)];
  it.wear = (all, own) => { files = [...all]; return wear(all, own); };
  it.svg = (state) => { asked = state; return svg(state); };
  const outfits = [];
  for (const [select, kind] of [['outfitV2', 'top'], ['outfitV2Bottom', 'bottom'], ['outfitSetup', 'setup']]) {
    const e = document.getElementById(select), was = e.value, id = (v) => (v.includes('/') ? v : `${kind}/${v}`);
    const put = (v) => { e.value = v; e.dispatchEvent(new Event('input')); };
    for (const v of [...e.options].map((o) => o.value).filter((v) => new RegExp(`^${kind}/${kind}\\d+$`).test(id(v)) && (!ids.length || ids.includes(id(v))))) {
      put(v);
      byEngine.worn = '';
      const poses = Object.fromEntries(POSE_NAMES.map((n) => [n, pose(n)]));
      outfits.push({ id: id(v), items: files.map((f) => JSON.parse(f)), poses });
    }
    put(was);
  }
  const lost = ids.filter((i) => !outfits.some((o) => o.id === i));
  if (lost.length) throw new Error(`없는 옷입니다: ${lost.join(', ')}`);
  return { head: state.order.filter((id) => BONE_OF[id] === 'head').map((id) => MARKUP[id]).join(''), rules: rules || {}, outfits,
    names: Object.fromEntries(Object.entries(MOTIONS).map(([k, m]) => [k, m.label || k])) };
}

(async () => {
  const [out, ...ids] = process.argv.slice(2);
  if (!out) throw new Error('usage: node tools/pose_rig_lab/engine_check.js <out .json> [<outfit id> ...]');
  const b = await puppeteer.launch(require('../chrome_path'));
  try {
    const p = await b.newPage();
    await p.goto('file://' + (process.env.AVATAR_RIG_PAGE || path.resolve(__dirname, '../../catalog/rig_test/index.html')));
    const { kit } = await p.evaluate(told);
    fs.writeFileSync(out, JSON.stringify({ kit, ...await p.evaluate(worn, ids) }));
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
