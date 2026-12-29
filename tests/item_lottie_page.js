// The page of an item Lottie folder, opened from the disk: {parts: how many are stacked with each bottom, errors, bare: a foot with nothing on is among them}
const puppeteer = require('../tools/node_modules/puppeteer-core');

(async () => {
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  const page = await browser.newPage(), errors = [], parts = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('file://' + process.argv[2]);
  for (const bottom of await page.$$eval('#pick select', (all) => [...all[2].options].map((o) => o.value))) {
    await page.evaluate((v) => { picks.bottom.value = v; return show(); }, bottom);
    parts.push(await page.$$eval('#stage svg', (all) => all.filter((s) => s.querySelector('path')).length));
  }
  const bare = await page.evaluate(async () => { picks.shoes.value = 'none'; picks.socks.value = ''; await show(); return $('files').textContent.includes('/none.'); });
  console.log(JSON.stringify({ parts, errors, bare }));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
