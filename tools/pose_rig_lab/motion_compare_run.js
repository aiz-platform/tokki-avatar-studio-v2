// Two pages of the 리깅 테스트 (before and after a change) in Chrome, every motion in each outfit, for motion_compare.py.
//
// usage: node motion_compare_run.js <before .html> <after .html> <outfits, JSON> <step> <Chromes> [<motions, JSON>]  (without: all)
//   the poses of all the frames are compared, the drawings of every step-th one and of those whose pose changed
//   -> a line an outfit: {item, same: true} (its page's code and data are the same: not drawn) | {item, frames, changed:
//      [{motion, label, kind: "move" | "draw" | "new" | "gone", frames: how many differ, frame, area: lab² seen changed at the
//      worst frame looked at, looked}], written: motions whose SVG differs but no picture (step 1 only)} | {item, error}; at the end {shots: {motion: {item, frame, png}}}, the worst of each motion
const puppeteer = require('puppeteer-core'), fs = require('fs');

const OWN = /^const (PARTS_V2|SHOES_V2|SOCKS_V2|SPITEMS_V2|NECKS_V2|BELLIES_V2|PART_OVERRIDES|HIP_WIDTHS|TOP_FITS|ITEM_RULES) = (.*)$/gm;  // (motion_check_run.js)
const LOOK = 8;  // frames of a motion drawn as pictures, at the most (step 1: all of them, until one is seen to differ)
const nameOf = (id) => id.split('#')[0].split('/').pop();

// the names of the outfits whose own data differ, or null: something all of them are drawn by does
function differing(before, after) {
  const read = (text) => {
    const data = new Map();
    for (const [, name, value] of text.matchAll(OWN)) {
      let got;
      try { got = JSON.parse(value.trim().replace(/;$/, '')); } catch { data.set(`${name} *`, value); continue; }  // (written over many lines: the rest is with the code)
      for (const [id, v] of Array.isArray(got) ? got.map((v) => [v.id, v]) : Object.entries(got || {})) data.set(`${name} ${id}`, JSON.stringify(v));
    }
    return data;
  };
  if (before.replace(OWN, '') !== after.replace(OWN, '')) return null;
  const [a, b] = [read(before), read(after)];
  const ids = [...new Set([...a.keys(), ...b.keys()])].filter((k) => a.get(k) !== b.get(k)).map((k) => k.slice(k.indexOf(' ') + 1));
  return ids.some((id) => !/^([a-z]+\/)?[a-z]+\d+(#|$)/i.test(id) || id.startsWith('base/')) ? null : new Set(ids.map(nameOf));
}

// in the page: the outfit put on -> the names of what is worn; null: this page has none such
function putOn(item) {
  const [slot, id] = item.replace('spitem/', 'setup/').split('/'), at = { setup: 'outfitSetup', top: 'outfitV2', bottom: 'outfitV2Bottom', shoes: 'outfitShoes', socks: 'outfitSocks' };
  if (![...document.getElementById(at[slot]).options].some((o) => o.value === (slot === 'setup' ? id : item))) return null;
  const put = (sel, v) => { const s = document.getElementById(sel); s.value = v; s.dispatchEvent(new Event('input')); };  // (not by wearOnly: a page of before 2026-12-30 has none)
  for (const [of, sel] of Object.entries(at)) if (of !== slot) put(sel, '');
  put(at[slot], slot === 'setup' ? id : item);  // (the last: a one-piece outfit is taken off by any of the others)
  return Object.values(at).map((s) => document.getElementById(s).value);
}
// in the page: {motion: {label, poses: [a hash a frame], drawn: {frame: hash}}}
function readAll(step, only) {
  const hash = (s) => { let a = 0xdeadbeef, b = 0x41c6ce57; for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); a = Math.imul(a ^ c, 2654435761); b = Math.imul(b ^ c, 1597334677); } return (a >>> 0).toString(36) + (b >>> 0).toString(36); };
  const out = {};
  for (const k of mcKeys().filter((k) => !only.length || only.includes(k))) {
    const m = MOTIONS[k], end = Math.floor(motionEnd(m)), poses = [], drawn = {};
    for (let f = 0; f <= end; f++) {
      const st = motionAt(m, f);
      const is = ruled(st);  // (where the parts are, not all a page keeps by them: a field more is no motion changed)
      poses.push(hash(JSON.stringify([worlds(is, document.getElementById('useOffsets').checked), is.order, is.gaps, is.front, is.raised, is.face])));
      if (f % step === 0 || f === end) drawn[f] = hash(rigSvg(st));
    }
    out[k] = { label: m.label, poses, drawn };
  }
  return out;
}
const draw = (page, motion, frame) => page.evaluate((k, f) => rigSvg(motionAt(MOTIONS[k], f)), motion, frame);
// in the page: how much two drawings differ to the eye (lab²), and with `shot` the two side by side (PNG, base64)
async function lookAt(two, shot) {
  const k = shot ? 3 : 2, c = document.createElement('canvas'), x = c.getContext('2d', { willReadFrequently: true }), w = 200 * k, h = 280 * k;
  c.width = shot ? 2 * w : w; c.height = h;
  const px = [];
  for (const [i, svg] of two.entries()) {
    const im = new Image(), at = shot ? i * w : 0;  // (to compare: both at one place, an edge is not drawn quite the same at another)
    im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 200 280">${svg}</svg>`);
    await im.decode(); x.fillStyle = '#fff'; x.fillRect(at, 0, w, h); x.drawImage(im, at, 0);
    if (!shot) px.push(x.getImageData(0, 0, w, h).data);
  }
  if (shot) return c.toDataURL('image/png').split(',')[1];
  const [a, b] = px;
  let n = 0;
  for (let i = 0; i < a.length; i += 4) if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 40) n++;
  return n / k ** 2;
}

async function main() {
  const [before, after, list, step, chromes, motions] = process.argv.slice(2), files = [before, after], items = JSON.parse(list);
  const own = differing(...files.map((f) => fs.readFileSync(f, 'utf8'))), shots = {}, say = (r) => process.stdout.write(JSON.stringify(r) + '\n');
  const compare = async (pages, item) => {
    const worn = await Promise.all(pages.map((p) => p.evaluate(putOn, item)));
    const gone = worn.findIndex((w) => !w);
    if (gone >= 0) return { item, error: `${gone ? '고친 뒤' : '고치기 전'} 페이지에 없는 옷` };
    if (own && !worn.flat().some((v) => own.has(nameOf(v)))) return { item, same: true };
    const [a, b] = await Promise.all(pages.map((p) => p.evaluate(readAll, +step, JSON.parse(motions || '[]')))), changed = [];
    let frames = 0, written = 0;
    for (const motion of new Set([...Object.keys(a), ...Object.keys(b)])) {
      const [was, is] = [a[motion], b[motion]], label = (is || was).label;
      if (!was || !is) { changed.push({ motion, label, kind: was ? 'gone' : 'new' }); continue; }
      frames += is.poses.length;
      if (was.poses.length !== is.poses.length) { changed.push({ motion, label, kind: 'move', length: [was.poses.length - 1, is.poses.length - 1] }); }
      const moved = [], differ = [];
      for (let f = 0; f < Math.min(was.poses.length, is.poses.length); f++) {
        if (was.poses[f] !== is.poses[f]) moved.push(f);
        else if (was.drawn[f] !== is.drawn[f] && f in was.drawn && f in is.drawn) differ.push(f);
      }
      // (a pose told otherwise may be drawn the same)
      for (const f of moved) if (f in was.drawn && f in is.drawn ? was.drawn[f] !== is.drawn[f] : (([x, y]) => x !== y)(await Promise.all(pages.map((p) => draw(p, motion, f))))) differ.push(f);
      if (!differ.length) continue;
      differ.sort((x, y) => x - y);
      const some = [...new Set(Array.from({ length: LOOK }, (_, i) => differ[Math.round(i * (differ.length - 1) / (LOOK - 1))]))];
      let worst = { area: -1 }, looked = 0;
      for (const f of +step === 1 ? new Set([...some, ...differ]) : some) {
        if (looked >= some.length && worst.area > 0) break;
        looked++;
        const area = await pages[1].evaluate(lookAt, await Promise.all(pages.map((p) => draw(p, motion, f))));
        if (area > worst.area) worst = { area: +area.toFixed(2), frame: f };
      }
      const r = { motion, label, kind: moved.some((f) => differ.includes(f)) ? 'move' : 'draw', frames: differ.length, looked, ...worst }, had = changed.find((c) => c.motion === motion);
      if (+step === 1 && !had && !worst.area) { written++; continue; }  // (written otherwise, every frame the same picture)
      if (had) Object.assign(had, r); else changed.push(r);
      if (!(shots[motion]?.area >= worst.area)) {
        shots[motion] = { area: worst.area };  // (before the picture is: another Chrome may have one)
        const png = await pages[1].evaluate(lookAt, await Promise.all(pages.map((p) => draw(p, motion, worst.frame))), true);
        if (shots[motion].area === worst.area) shots[motion] = { ...worst, item, png };
      }
    }
    if (!frames && !changed.length) return { item, error: '비교할 모션이 없음 (이름을 확인하세요)' };
    return { item, frames, written, changed };
  };
  await Promise.all(Array.from({ length: Math.min(+chromes, items.length) }, async () => {
    const browser = await puppeteer.launch({ ...require('../chrome_path'), protocolTimeout: 0 });
    try {
      const pages = [];
      for (const f of files) { const p = await browser.newPage(); p.setDefaultTimeout(0); await p.goto('file://' + f, { waitUntil: 'load' }); pages.push(p); }
      for (let item; (item = items.shift());) say(await compare(pages, item).catch((e) => ({ item, error: String(e.message).slice(0, 300) })));
    } finally { await browser.close(); }
  }));
  say({ shots });
}
main().then(() => process.stdout.write('', () => process.exit(0)), (e) => { console.error(e); process.exit(1); });
