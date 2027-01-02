// What the engine's checks of the clothes look through (engine/core/src/v2/check.rs), read off the built page: the kit with the
// page's own motions, and each outfit as the page wears it (the sample's clothes with a top or a bottom alone) with the poses of
// the 리깅 테스트 page. Run by engine_check.py.
// usage: node tools/pose_rig_lab/engine_check.js <out .json> [<outfit id> ...]   (none: every top, bottom and one-piece outfit)
//        node tools/pose_rig_lab/engine_check.js --shots <places .json> <out>   ([{id, pose | motion, frame}] -> the figure's markup at each, a line)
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
  // the outfit alone in its own paint as its asset is drawn (outline_poses.js restOwn: 무늬 빠짐 is read off it)
  const own = () => {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.innerHTML = rigSvg(clone(down));
    for (const el of svg.querySelectorAll('path,circle,ellipse,rect,polygon,polyline,line,use,text,image')) {
      if (el.closest('clipPath,mask,defs') || el.closest('[data-v2],[clip-path^="url(#v2-tuck-"]')) continue;  // (v2-tuck: a skirt drawn over its top)
      el.setAttribute('fill', 'none'); el.setAttribute('stroke', 'none'); el.removeAttribute('style');
    }
    return svg.innerHTML;
  };
  const outfits = [];
  for (const [select, kind] of [['outfitV2', 'top'], ['outfitV2Bottom', 'bottom'], ['outfitSetup', 'setup']]) {
    const e = document.getElementById(select), was = e.value, id = (v) => (v.includes('/') ? v : `${kind}/${v}`);
    const put = (v) => { e.value = v; e.dispatchEvent(new Event('input')); };
    for (const v of [...e.options].map((o) => o.value).filter((v) => new RegExp(`^${kind}/${kind}\\d+$`).test(id(v)) && (!ids.length || ids.includes(id(v))))) {
      put(v);
      byEngine.worn = '';
      const poses = Object.fromEntries(POSE_NAMES.map((n) => [n, pose(n)]));
      outfits.push({ id: id(v), items: files.map((f) => JSON.parse(f)), poses, own: own() });
    }
    put(was);
  }
  const lost = ids.filter((i) => !outfits.some((o) => o.id === i));
  if (lost.length) throw new Error(`없는 옷입니다: ${lost.join(', ')}`);
  // (the shoes, for who checks them: their data alone)
  const shoes = Object.fromEntries(Object.entries(SHOES_V2).map(([id, v]) => [id, v]));
  return { shoes, head: state.order.filter((id) => BONE_OF[id] === 'head').map((id) => MARKUP[id]).join(''), rules: rules || {}, outfits,
    names: Object.fromEntries(Object.entries(MOTIONS).map(([k, m]) => [k, m.label || k])) };
}

// (in the page)
function shots(places) {
  stopMotion();
  let on = null;
  return places.map(({ id, pose, motion, frame }) => {
    if (id !== on) {
      const [kind, name] = id.split('/'), select = { top: 'outfitV2', bottom: 'outfitV2Bottom', setup: 'outfitSetup' }[kind];
      // (what it is worn on last: a top or a bottom put on takes a one-piece outfit off)
      for (const [s, v] of [['outfitSetup', ''], ['outfitV2', ''], ['outfitV2Bottom', ''], [select, kind === 'setup' ? name : id]]) {
        const e = document.getElementById(s);
        e.value = v; e.dispatchEvent(new Event('input'));
      }
      on = id;
    }
    return rigSvg(pose ? clone(POSES[pose]) : motionAt(MOTIONS[motion], frame));
  });
}

(async () => {
  const shot = process.argv[2] === '--shots', [out, ...ids] = process.argv.slice(shot ? 4 : 2);
  if (!out) throw new Error('usage: node tools/pose_rig_lab/engine_check.js <out .json> [<outfit id> ...]');
  const open = async (work) => {
    const b = await puppeteer.launch(require('../chrome_path'));
    try {
      const p = await b.newPage();
      await p.goto('file://' + (process.env.AVATAR_RIG_PAGE || path.resolve(__dirname, '../../catalog/rig_test/index.html')));
      return await work(p);
    } finally { await b.close(); }
  };
  if (shot) {  // (an outfit at a time, a line each: all of them are longer than one string may be)
    const places = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')), each = [...new Set(places.map((o) => o.id))], got = {};
    await Promise.all(Array.from({ length: Math.min(4, each.length) }, () => open(async (p) => {
      for (let id; (id = each.shift());) got[id] = await p.evaluate(shots, places.filter((o) => o.id === id));
    })));
    const file = fs.openSync(out, 'w');
    for (const o of places) fs.writeSync(file, JSON.stringify(got[o.id].shift()) + '\n');
    fs.closeSync(file);
    return;
  }
  await open(async (p) => {
    const { kit } = await p.evaluate(told);
    fs.writeFileSync(out, JSON.stringify({ kit, ...await p.evaluate(worn, ids) }));
  });
})().catch((e) => { console.error(e); process.exit(1); });
