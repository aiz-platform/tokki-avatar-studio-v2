// The studio of one parts system alone (AVATAR_PARTS, ./studio.sh --parts=): what its page shows, for test_app_mode.py.
// usage: node tests/viewer_parts.js <viewer url> <the parts system picked in this browser before: the other one>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const openTab = require('./open_tab');

(async () => {
  const [url, before] = process.argv.slice(2);
  const browser = await puppeteer.launch({
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(String(e.message || e)));
    // (the other one picked in this browser before, by a studio of both: it does not count here)
    await page.evaluateOnNewDocument((v) => localStorage.setItem('avatar-studio.parts', v), before);
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => window.studioSetsReady);
    const seen = (sel) => page.$eval(sel, (e) => e.checkVisibility());
    const out = { title: await page.title(), head: await page.$eval('header h1', (h) => h.textContent), pick: await seen('#parts-pick'),
                  memos: await seen('#memo-menu'), menus: await page.$$eval('#menus button', (bs) => bs.map((b) => b.textContent)) };
    // 상의: top001 picked, its button and the 「SVG 올리기」 cell (파츠 v2's)
    await page.waitForFunction(() => v2Items.size);
    await page.evaluate(() => [...document.querySelectorAll('#tabs button')].find((b) => b.textContent === '의상').click());
    await page.evaluate(() => [...document.querySelectorAll('#subtabs button')].find((b) => b.textContent === '상의')?.click());
    await page.waitForFunction(() => [...document.querySelectorAll('#grid .name')].some((n) => n.textContent === 'top001'));
    await page.evaluate(() => [...document.querySelectorAll('#grid .cell')].find((c) => c.querySelector('.name').textContent === 'top001').click());
    out.top = await page.evaluate(() => [document.querySelector('#grid .cell.selected .cell-open')?.textContent ?? null, !!document.querySelector('#grid .cell.upload')]);
    out.tabs = {};
    for (const m of await page.$$eval('#modes button[data-mode]', (bs) => bs.map((b) => b.dataset.mode))) {
      await openTab(page, m);
      await new Promise((r) => setTimeout(r, 300));
      out.tabs[m] = await page.evaluate(() => mode);
    }
    out.v1 = await page.evaluate(() => ['composeMotion', 'openCreate', 'makeActing', 'renderRig', 'renderChat'].map((n) => typeof window[n]));
    // the 움직임 of an item, its card and its preview
    await page.evaluate(() => { setMode('edit'); return openItemEditor('headitem003'); });
    await page.waitForFunction(() => itemsAnim, { timeout: 60000 });
    out.item = await page.evaluate(() => [mode, !!document.querySelector('#items-card input')]);
    await page.evaluate(() => setMode('edit'));
    // sent to the other one, or to a tab it leaves out: it stays its own
    out.sent = await page.evaluate(() => { setParts('v1'); setParts('v2'); setMode('acting'); return [partsSystem, mode]; });
    out.errors = errors;
    console.log(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
