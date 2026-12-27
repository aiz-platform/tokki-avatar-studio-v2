// 모션 점검 (motion_check.js, in the page) in Chrome, for motion_check.py.
//
// usage: node motion_check_run.js <page .html> <outfits, JSON>  ("top/top001", "bottom/…", "setup/…", "shoes/…", "socks/…")
//   -> a line an outfit: {item, found: [{motion, label, kind, level, frame, value, message, at?, png?}]}
const puppeteer = require('puppeteer-core');

async function main() {
  const [file, items] = process.argv.slice(2);
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(0);
    await page.goto('file://' + file, { waitUntil: 'load' });
    for (const item of JSON.parse(items)) {
      const found = await page.evaluate(async (item) => {
        const [slot, id] = item.split('/'), whole = slot === 'setup';
        for (const [sel, v] of Object.entries({ outfitSetup: whole ? id : '', ...(whole ? {} : { outfitV2: slot === 'top' ? item : '', outfitV2Bottom: slot === 'bottom' ? item : '',
          outfitShoes: slot === 'shoes' ? item : '', outfitSocks: slot === 'socks' ? item : '' }) })) {
          const s = document.getElementById(sel);
          if (v && ![...s.options].some((o) => o.value === v)) throw new Error('no such outfit: ' + v);
          s.value = v; s.dispatchEvent(new Event('input'));
        }
        const out = (await motionCheck(undefined, undefined, true, slot !== 'top'))  /* (a top has no ankle) */.filter((f) => f.level !== 'ok');
        for (const f of out) f.png = await motionShot(f.motion, f.frame);
        return out;
      }, item);
      process.stdout.write(JSON.stringify({ item, found }) + '\n');
    }
  } finally {
    await browser.close();
  }
}
// (out once what was written is: node stayed up now and then after its browser had closed)
main().then(() => process.stdout.write('', () => process.exit(0)), (e) => { console.error(e); process.exit(1); });
