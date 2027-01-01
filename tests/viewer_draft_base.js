// node viewer_draft_base.js <server> <an SVG for the hair's first layer>: a 시안 begun from an item of the list (catalog/studio/drafts.js
// newFrom), for test_outfit_drafts.py.
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const [server, again] = process.argv.slice(2);
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const page = await browser.newPage(), errors = [], out = { errors };
    await page.setViewport({ width: 1400, height: 1000 });
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(server, { waitUntil: 'networkidle2' });
    const tab = (row, text) => page.evaluate((row, text) => [...document.querySelectorAll(`#${row} button`)].find((b) => b.textContent === text).click(), row, text);
    const frameOf = async (view) => {
      await page.waitForFunction((view) => { const f = document.querySelector('#draft-frame'); return !f.hidden && f.src.includes(`view=${view}`) && f.contentDocument?.body?.classList.contains('draft-view'); }, { timeout: 30000 }, view);
      return (await page.$('#draft-frame')).contentFrame();
    };
    const begin = async (item) => {
      await page.evaluate((item) => [...document.querySelectorAll('#grid .cell')].find((c) => c.title === item).click(), item);
      await page.waitForFunction(() => !document.getElementById('item-bar').hidden);
      const bar = await page.$$eval('#item-bar span button', (bs) => bs.map((b) => b.textContent));
      await page.evaluate(() => [...document.querySelectorAll('#item-bar button')].find((b) => b.textContent === '이걸로 새로 만들기').click());
      await page.waitForFunction(() => !document.getElementById('ask').hidden);
      await page.click('#ask-ok');
      await page.waitForFunction(() => document.getElementById('draft-effect').checkVisibility(), { timeout: 240000 });
      return { bar, ...(await page.evaluate(() => ({ about: document.getElementById('draft-about').textContent,
        effect: [document.querySelector('#draft-effect b').textContent, document.querySelectorAll('#draft-effect li').length],
        layers: [...document.querySelectorAll('#draft-layers b')].map((b) => b.textContent), views: [...document.querySelectorAll('#draft-view button')].map((b) => b.textContent) }))) };
    };
    const pair = async () => {  // (the two stopped at one frame)
      await page.evaluate(() => document.querySelectorAll('#draft-view button')[2].click());
      const f = await frameOf('pair');
      await f.waitForFunction(() => document.querySelector('#pair1 path') && !document.getElementById('pairSays').textContent, { timeout: 30000 });
      return [f, await f.evaluate(async () => {
        const at = async (n) => { const r = document.getElementById('pairAt'); r.value = n; r.dispatchEvent(new Event('input')); await new Promise((t) => setTimeout(t, 300));
          return [0, 1].map((i) => document.getElementById('pair' + i).innerHTML.replace(/-[0-9a-z]{6,}(?=["')])/g, '').replaceAll(DRAFT.id, `${DRAFT.slot}/${DRAFT.base}`)); };
        const a = await at(4), b = await at(20);
        return { same: a[0] === a[1] && b[0] === b[1], moved: a[0] !== b[0], hair: b[1].includes('hair'), says: document.getElementById('pairSays').textContent };
      })];
    };
    await tab('tabs', '헤어').catch(() => {});
    if (!(await page.evaluate(() => [...document.querySelectorAll('#grid .cell')].some((c) => c.title === 'hair004')))) await page.evaluate(() => { for (const b of document.querySelectorAll('#subtabs button')) if (b.textContent === '헤어') b.click(); });
    out.hair = await begin('hair004');
    let frame = await frameOf('draft');
    await frame.waitForFunction(() => document.querySelectorAll('#draftView figure').length === 11, { timeout: 30000 });
    out.hair.poses = await frame.evaluate(() => ({ cells: document.querySelectorAll('#draftView figure').length,
      hair: [...document.querySelectorAll('#draftView figure svg')].filter((s) => /data-color="front_hair"/.test(s.innerHTML)).length, picker: document.querySelector('.draft-wear').checkVisibility() }));
    let got;
    [frame, got] = await pair(); out.hair.pair = got;
    // under a hat its other front layer shows
    const before = await frame.evaluate(() => document.getElementById('pair1').innerHTML);
    await page.evaluate(() => document.querySelectorAll('#draft-hat button')[1].click());
    await frame.waitForFunction((was) => !document.getElementById('pairSays').textContent && document.getElementById('pair1').innerHTML !== was && document.getElementById('pair1').innerHTML.includes('core_hair'), { timeout: 30000 }, before);
    out.hair.hat = true;
    await page.evaluate(() => document.querySelectorAll('#draft-hat button')[0].click());
    // its first layer uploaded again: the next version, the base as it was
    const [chooser] = await Promise.all([page.waitForFileChooser(), page.evaluate(() => document.querySelector('#draft-layers button').click())]);
    await chooser.accept([again]);
    await page.waitForFunction(() => document.getElementById('draft-about').textContent.includes('버전 2') && !document.getElementById('draft-effect').hidden, { timeout: 30000 });
    frame = await frameOf('pair');
    await frame.waitForFunction(() => document.querySelector('#pair1 path') && !document.getElementById('pairSays').textContent, { timeout: 30000 });
    out.again = { about: true, drawn: await frame.evaluate(() => [0, 1].map((i) => document.getElementById('pair' + i).innerHTML.includes('#112233'))),
      notes: await page.$eval('#draft-effect ul', (u) => u.textContent.includes('바깥 모양') && u.textContent.includes('core_hair')) };
    await page.click('#btn-draft-back');
    await tab('tabs', '의상'); await tab('subtabs', '상의');
    out.top = await begin('top001');
    [, got] = await pair(); out.top.pair = got;
    out.cells = await page.evaluate(() => fetch('api/outfit-drafts').then((r) => r.json()).then((d) => d.length));
    process.stdout.write(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
