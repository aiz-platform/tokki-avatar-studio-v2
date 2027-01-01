// 모션 점검 (motion_check.js, in the page) in Chrome, for motion_check.py.
//
// usage: node motion_check_run.js <page .html> <outfits, JSON> <shapes: "shapes" (모양이 튐 too, mcShapes) or ""> [{outfit: key}, JSON] [<a motion .json>] [<motions, JSON>]
//   an outfit whose key is the one given is as it was when that was made: {item, key}, not checked again. A key is all that is
//   read here: the browser, this file, the page but for the outfits' own data, and that data of what is worn
//   outfits: ("top/top001", "bottom/…", "setup/…", "shoes/…", "socks/…";
//   "shoes/…+bottom/…": worn with that; "shoes/none")
//   a motion (motion_v2's record): that one alone, one being made (pipeline/motion_outfits.py) -> {item, fit: fitWorn's, found: no png}
//   motions: these alone (no key is told of then)
//   -> a line an outfit: {item, key, found: [{motion, label, kind, level, frame, value, message, at?, png?}]}
const puppeteer = require('puppeteer-core'), fs = require('fs'), crypto = require('crypto');

const OWN = /^const (PARTS_V2|SHOES_V2|SOCKS_V2|SPITEMS_V2|NECKS_V2|BELLIES_V2|PART_OVERRIDES|HIP_WIDTHS|TOP_FITS|ITEM_RULES) = .*$/gm;

async function main() {
  const [file, items, shapes, known, one, some] = process.argv.slice(2);
  const browser = await puppeteer.launch({ ...require('../chrome_path'), protocolTimeout: 0 });  // (모양이 튐 can take over puppeteer's 3 minutes)
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(0);
    await page.goto('file://' + file, { waitUntil: 'load' });
    const code = [await browser.version(), fs.readFileSync(__filename), fs.readFileSync(file, 'utf8').replace(OWN, ''), shapes], had = JSON.parse(known || '{}');
    if (one) await page.evaluate((m) => { MOTIONS.draft = madeMotion(m); }, JSON.parse(fs.readFileSync(one, 'utf8')));
    for (const item of JSON.parse(items)) {
      const own = await page.evaluate((item) => {
        const worn = item.split('+'), [slot, id] = worn[0].split('/'), on = { outfitSetup: '' };
        if (slot === 'setup') on.outfitSetup = id;
        else Object.assign(on, { outfitV2: '', outfitV2Bottom: '', outfitShoes: slot === 'socks' && worn[1] ? 'none' : '', outfitSocks: '' },
          Object.fromEntries(worn.map((w) => [{ top: 'outfitV2', bottom: 'outfitV2Bottom', shoes: 'outfitShoes', socks: 'outfitSocks' }[w.split('/')[0]], w === 'shoes/none' ? 'none' : w])));
        for (const [sel, v] of Object.entries(on)) {
          const s = document.getElementById(sel);
          if (v && ![...s.options].some((o) => o.value === v)) throw new Error('no such outfit: ' + v);
          s.value = v; s.dispatchEvent(new Event('input'));
        }
        const name = (id) => id.split('#')[0].split('/').pop(), wearing = new Set(['outfitSetup', 'outfitV2', 'outfitV2Bottom', 'outfitShoes', 'outfitSocks'].map((id) => name(document.getElementById(id).value)));
        const mine = (id) => id.startsWith('base/') || wearing.has(name(id)), of = (o) => Object.entries(o || {}).filter(([id]) => mine(id));
        return JSON.stringify([PARTS_V2.filter((it) => mine(it.id)), ...[SHOES_V2, SOCKS_V2, SPITEMS_V2, NECKS_V2, BELLIES_V2, partOverrides, hipModes, topFits, itemRules].map(of)]);
      }, item);
      if (one) {
        const r = await page.evaluate(async (feet, shapes) => ({ fit: fitWorn(), found: (await motionCheck(['draft'], undefined, true, feet, shapes)).filter((f) => f.level !== 'ok')
          .map(({ kind, level, frame, value, message }) => ({ kind, level, frame, value, message })) }), !/^top\/[^+]*$/.test(item), !!shapes);  // (a top has no ankle)
        process.stdout.write(JSON.stringify({ item, ...r }) + '\n');
        continue;
      }
      const key = code.concat(own).reduce((h, x) => h.update(x), crypto.createHash('sha1')).digest('hex');
      if (had[item] === key) { process.stdout.write(JSON.stringify({ item, key }) + '\n'); continue; }
      const found = await page.evaluate(async (item, shapes, some) => {
        const slot = item.split('/')[0];
        const out = (await motionCheck(some || undefined, undefined, true, slot !== 'top', shapes))  /* (a top has no ankle) */.filter((f) => f.level !== 'ok');
        for (const f of out) f.png = await motionShot(f.motion, f.frame);
        return out;
      }, item, !!shapes, some ? JSON.parse(some) : null);
      process.stdout.write(JSON.stringify({ item, ...(some ? {} : { key }), found }) + '\n');
    }
  } finally {
    await browser.close();
  }
}
// (out once what was written is: node stayed up now and then after its browser had closed)
main().then(() => process.stdout.write('', () => process.exit(0)), (e) => { console.error(e); process.exit(1); });
