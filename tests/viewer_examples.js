// 「요청 예시」 pressed in the motion maker: its window, and a sentence of it put in the request (what was typed stays, an example
// put before is replaced, another studio page is left alone). usage: node tests/viewer_examples.js <rig_test page url ?view=motions> [folder for pictures]
const puppeteer = require('../tools/node_modules/puppeteer-core');

(async () => {
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const page = await browser.newPage(), other = await browser.newPage(), errors = [];
    for (const p of [page, other]) {
      p.on('pageerror', (e) => errors.push(String(e.message || e)));
      await p.goto(process.argv[2], { waitUntil: 'networkidle0' });
      await p.evaluate(() => document.getElementById('btnNewMotion').click());
    }
    await page.bringToFront();
    const opened = new Promise((r) => browser.once('targetcreated', r));
    await page.click('#btnExamples');
    const ex = await (await opened).page();
    ex.on('pageerror', (e) => errors.push(String(e.message || e)));
    await ex.waitForSelector('[data-request]');
    const typed = (p) => p.$eval('#makeRequest', (t) => t.value), out = { errors, filled: [] };
    const press = async (i) => {
      await ex.evaluate((i) => { document.getElementById('said').textContent = ''; document.querySelectorAll('[data-request]')[i].click(); }, i);
      await ex.waitForFunction(() => document.getElementById('said').textContent);
      return ex.$eval('#said', (s) => s.textContent);
    };
    out.asks = await ex.$$eval('[data-request]', (bs) => bs.map((b) => b.dataset.request));
    out.said = await press(0); out.filled.push(await typed(page));
    await press(1); out.filled.push(await typed(page));
    await page.evaluate(() => { const t = document.getElementById('makeRequest'); t.value = '내가 쓴 말'; t.dispatchEvent(new Event('input')); });
    await press(0); out.filled.push(await typed(page));
    out.other = await typed(other);
    out.pictures = await ex.evaluate(async () => { const all = [...document.images]; await Promise.all(all.map((i) => { i.loading = 'eager'; return i.decode(); })); return all.map((i) => i.naturalWidth); });
    await ex.setViewport({ width: 940, height: 860 });
    out.tabs = [];
    for (const a of await ex.$$('.tabs a')) {  // (each opens its own part alone, no wider than the window)
      await a.click(); await new Promise((r) => setTimeout(r, 100));
      out.tabs.push(await ex.evaluate(() => [location.hash.slice(1), [...document.querySelectorAll('section')].filter((s) => s.offsetHeight).map((s) => s.id).join(), document.documentElement.scrollWidth > innerWidth, document.documentElement.scrollHeight]));
      if (process.argv[3]) await ex.screenshot({ path: `${process.argv[3]}/examples-${out.tabs.length}.png`, fullPage: true });
    }
    if (process.argv[3]) {
      await page.setViewport({ width: 1200, height: 800 }); await page.screenshot({ path: `${process.argv[3]}/maker.png` });
    }
    await page.evaluate(() => document.getElementById('btnMakeBack').click());
    out.closed = await press(0);
    if (process.argv[3]) console.error(out.tabs);
    process.stdout.write(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
