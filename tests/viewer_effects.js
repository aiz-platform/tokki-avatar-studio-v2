// The effects of a motion made by words (motion_effects.py) on the page: still at both ends, the same each time, moved with the
// bone they are on, a line drawn by its share, in the 연출안 as pictures. usage: node tests/viewer_effects.js <page url ?view=motions>
const puppeteer = require('../tools/node_modules/puppeteer-core');

(async () => {
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const page = await browser.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(String(e.message || e)));
    await page.goto(process.argv[2], { waitUntil: 'networkidle0' });
    const out = await page.evaluate(async () => {
      const shapes = (width) => [{ d: 'M150 60L50 60', color: '#DCEBF7', width }];
      const scatter = { count: 40, x: 100, y: 60, left: -5, right: 205, top: -20, bottom: 150, start: 8, over: 8, gone: 58, rise: 14, fall: 2, drift: 0, flutter: 5, spin: 9, small: 0.8, large: 1.2, front: 0.4 };
      const effects = [
        { name: 'wind', kind: 'draw', layer: 'front', on: 'stage', shapes: shapes(4), pivot: [100, 60], tracks: { to: [[0, 0], [10, 0], [30, 1], [60, 1]] } },
        { name: 'cloud', kind: 'draw', layer: 'back', on: 'head', shapes: [{ d: 'M60 10L140 10L140 30Z', color: '#8E99A8', width: 0 }], pivot: [100, 20], tracks: {} },
        { name: 'bits', kind: 'scatter', layer: 'back', on: 'stage', shapes: [{ d: 'M-3 -2L3 -2L3 2L-3 2Z', color: '#FF4D6D', width: 0 }], scatter }];
      const made = { label: '', frames: 60, face: '', over: '', tracks: { head: [[0, 0], [30, 8], [60, 0]] } }, bare = madeMotion(made), m = madeMotion({ ...made, effects });
      const box = document.body.appendChild(document.createElement('div'));
      const seen = (f) => { box.innerHTML = `<svg>${rigSvg(motionAt(m, f))}</svg>`; return [...box.querySelectorAll('[data-v2^="effect-"]')].filter((g) => Number(g.getAttribute('opacity')) > 0.002); };
      const line = (f) => (seen(f).find((g) => g.dataset.v2 === 'effect-wind')?.firstChild.getAttribute('d').match(/-?[\d.]+/g) || []).map(Number);
      const bits = bitsAt(effects[2], 30), res = {};
      res.ends = [0, 60].map((f) => seen(f).length); res.mid = seen(30).length;
      res.same = rigSvg(motionAt(m, 33)) === rigSvg(motionAt(m, 33));
      res.line = [line(20), line(40)].map((v) => [v[0], Math.round(Math.min(...v.filter((_, i) => i % 2 === 0)))]);
      res.wide = [Math.min(...bits.map((b) => b.x)) < 25, Math.max(...bits.map((b) => b.x)) > 175, new Set(bits.map((b) => Math.floor(b.y / 30))).size >= 5];
      res.beside = bits.filter((b) => b.front && b.x > 60 && b.x < 140).length;
      res.cloud = seen(30).find((g) => g.dataset.v2 === 'effect-cloud').parentNode.getAttribute('transform') !== seen(10).find((g) => g.dataset.v2 === 'effect-cloud').parentNode.getAttribute('transform');
      res.bodyOnly = !rigSvg(motionAt(bare, 30)).includes('effect-');
      res.told = channelsOf(m).effects.length; res.parts = partsOf({ tracks: { wind: [] }, effects });
      box.remove(); res.frames = Array.from({ length: 61 }, (_, f) => rigSvg(motionAt(m, f)));
      return res;
    });
    // the 연출안: its 효과 asked, shown as pictures and picked (the fake connection's)
    await page.evaluate(() => { $('btnNewMotion').click(); $('makeRequest').value = '색종이 뿌려 줘'; $('btnPlan').click(); });
    await page.waitForFunction(() => [...document.querySelectorAll('#planCard img[data-effects]')].filter((i) => i.naturalWidth).length === 2, { timeout: 20000 });
    await page.evaluate(() => document.querySelectorAll('#planCard .effect-pic')[1].click());
    await page.waitForFunction(() => [...document.querySelectorAll('#planCard img[data-effects]')].filter((i) => i.naturalWidth).length === 2, { timeout: 20000 });
    out.picked = await page.evaluate(() => document.querySelectorAll('#planCard .effect-pic')[1].getAttribute('aria-pressed'));
    await page.evaluate(() => document.querySelector('#planCard [data-do="make"]').click());
    await page.waitForFunction(() => made?.versions.length === 1, { timeout: 20000 });
    out.made = await page.evaluate(() => MOTIONS.draft.effects.map((e) => [e.name, e.shapes[0].color]));
    // saved, and there after the page is opened again
    await page.evaluate(() => { $('madeName').value = '색종이'; $('btnMadeSaveNew').click(); });
    await page.waitForFunction(() => picked?.startsWith('m2_'), { timeout: 20000 });
    await page.reload({ waitUntil: 'networkidle0' });
    await page.waitForFunction(() => Object.keys(MOTIONS).some((k) => k.startsWith('m2_')), { timeout: 20000 });
    out.saved = await page.evaluate(() => { const m = MOTIONS[Object.keys(MOTIONS).find((k) => k.startsWith('m2_'))]; return [m.effects.map((e) => [e.name, e.shapes[0].color]), rigSvg(motionAt(m, 30)).includes('effect-bits')]; });
    process.stdout.write(JSON.stringify({ errors, ...out }));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
