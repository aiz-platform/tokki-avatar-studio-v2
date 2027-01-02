// 점검하고 고치기 on a 시안 of the head: the button, going, and what came of it. usage: node tests/viewer_draft_mend.js <studio url>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const openTab = require('./open_tab');
(async () => {
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const page = await browser.newPage(), errors = [], out = { errors };
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(process.argv[2]);
    await openTab(page, 'edit');
    await page.evaluate(() => openDraft('headwear905'));
    await page.waitForFunction(() => !$('btn-draft-mend').hidden && !$('btn-draft-mend').disabled, { timeout: 30000 });
    out.button = await page.$eval('#btn-draft-mend', (b) => b.textContent);
    await page.click('#btn-draft-mend');
    await page.waitForFunction(() => $('hair-status').textContent, { timeout: 10000 });
    out.busy = await page.$eval('#btn-draft-mend', (b) => b.disabled);
    await page.waitForFunction(() => /고쳐 봤지만|볼 곳 \d+개 →/.test($('hair-status').textContent), { timeout: 90000 });
    Object.assign(out, await page.evaluate(() => ({ says: $('hair-status').textContent, left: $('btn-draft-mend').textContent })));
    process.stdout.write(JSON.stringify(out));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
