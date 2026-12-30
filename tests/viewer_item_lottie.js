// The 출시 tab: a motion picked and saved of every item, as Lotties or as the engine's data. {groups, picture, before, after, note, errors}
// usage: node tests/viewer_item_lottie.js <viewer url> <motion> <lottie or data>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const openTab = require('./open_tab');

(async () => {
  const [url, motion, kind] = process.argv.slice(2);
  let out;
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('dialog', (d) => d.accept());
    await page.goto(url);
    await page.waitForSelector('#modes button[data-mode="package"]');
    await openTab(page, 'package');
    const said = () => page.$eval('#btn-release-pick', (b) => ({ text: b.textContent, disabled: b.disabled }));
    await page.waitForSelector(`#item-lottie-motions button[data-motion="${motion}"]`, { timeout: 60000 });
    const groups = await page.$$eval('#item-lottie-motions .motion-group', (all) => all.map((e) => e.textContent)), before = await said();
    await page.click(`#item-lottie-motions button[data-motion="${motion}"]`);
    const picture = await page.waitForFunction((m) => document.querySelector(`#item-lottie-motions button[data-motion="${m}"] img`)?.naturalWidth > 0, { timeout: 60000 }, motion).then(() => true);
    await page.click('#btn-release-pick');
    await page.click(`#btn-item-${kind}`);
    await page.waitForFunction(() => document.querySelector('.note-bar') || !document.querySelector('#item-lottie-note').hidden, { timeout: 240000 });
    const note = await page.evaluate(() => document.querySelector('.note-bar b')?.textContent || document.querySelector('#item-lottie-note').textContent);
    await page.waitForFunction(() => document.querySelector('#btn-release-pick').textContent === '내보내기 ▾');
    out = { groups, picture, before, after: await said(), note, errors };
  } finally { await browser.close(); }
  process.stdout.write(JSON.stringify(out), () => process.exit(0));  // (node stayed on for minutes now and then, its browser closed)
})().catch((e) => { console.error(e); process.exit(1); });
