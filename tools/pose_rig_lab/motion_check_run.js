// 모션 점검 (motion_check.js, in the page) in Chrome, for motion_check.py.
//
// usage: node motion_check_run.js <page .html> <outfits, JSON> [shapes]: also 모양이 튐 (mcShapes)
//   outfits: ("top/top001", "bottom/…", "setup/…", "shoes/…", "socks/…";
//   "shoes/…+bottom/…": worn with that)
//   -> a line an outfit: {item, found: [{motion, label, kind, level, frame, value, message, at?, png?}]}
const puppeteer = require('puppeteer-core');

async function main() {
  const [file, items, shapes] = process.argv.slice(2);
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 0 });  // (모양이 튐 can take over puppeteer's 3 minutes)
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(0);
    await page.goto('file://' + file, { waitUntil: 'load' });
    for (const item of JSON.parse(items)) {
      const found = await page.evaluate(async (item, shapes) => {
        const worn = item.split('+'), [slot, id] = worn[0].split('/'), on = { outfitSetup: '' };
        if (slot === 'setup') on.outfitSetup = id;
        else Object.assign(on, { outfitV2: '', outfitV2Bottom: '', outfitShoes: slot === 'socks' && worn[1] ? 'none' : '', outfitSocks: '' },
          Object.fromEntries(worn.map((w) => [{ top: 'outfitV2', bottom: 'outfitV2Bottom', shoes: 'outfitShoes', socks: 'outfitSocks' }[w.split('/')[0]], w])));
        for (const [sel, v] of Object.entries(on)) {
          const s = document.getElementById(sel);
          if (v && ![...s.options].some((o) => o.value === v)) throw new Error('no such outfit: ' + v);
          s.value = v; s.dispatchEvent(new Event('input'));
        }
        const out = (await motionCheck(undefined, undefined, true, slot !== 'top', shapes))  /* (a top has no ankle) */.filter((f) => f.level !== 'ok');
        for (const f of out) f.png = await motionShot(f.motion, f.frame);
        return out;
      }, item, !!shapes);
      process.stdout.write(JSON.stringify({ item, found }) + '\n');
    }
  } finally {
    await browser.close();
  }
}
// (out once what was written is: node stayed up now and then after its browser had closed)
main().then(() => process.stdout.write('', () => process.exit(0)), (e) => { console.error(e); process.exit(1); });
