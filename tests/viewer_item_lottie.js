// The 출시 tab's 아이템별 Lottie: a motion picked and saved. {groups, before, after, note, errors}
// usage: node tests/viewer_item_lottie.js <viewer url> <motion>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const openTab = require('./open_tab');

(async () => {
  const [url, motion] = process.argv.slice(2);
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('dialog', (d) => d.accept());
    await page.goto(url);
    await page.waitForSelector('#modes button[data-mode="package"]');
    await openTab(page, 'package');
    const said = () => page.$eval('#btn-item-lottie', (b) => ({ text: b.textContent, disabled: b.disabled }));
    await page.waitForSelector(`#item-lottie-motions button[data-motion="${motion}"]`, { timeout: 60000 });
    const groups = await page.$$eval('#item-lottie-motions .check-label', (all) => all.map((e) => e.textContent)), before = await said();
    await page.click(`#item-lottie-motions button[data-motion="${motion}"]`);
    await page.click('#btn-item-lottie');
    await page.waitForFunction(() => document.querySelector('.note-bar') || !document.querySelector('#item-lottie-note').hidden, { timeout: 240000 });
    const note = await page.evaluate(() => document.querySelector('.note-bar b')?.textContent || document.querySelector('#item-lottie-note').textContent);
    await page.waitForFunction(() => document.querySelector('#btn-item-lottie').textContent === '내보내기');
    console.log(JSON.stringify({ groups, before, after: await said(), note, errors }));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
