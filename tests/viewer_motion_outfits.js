// 의상 대응 in the maker: a version seen in the outfits by itself, what it found put on and looked at, told to the AI, asked about before it is
// saved, let go with the maker. usage: node tests/viewer_motion_outfits.js <url of rig_test/index.html?view=motions>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const up = (...v) => v.map((x, i) => [i * 15, x]);
const WALK = { label: '걷기', about: '', cannot: '', frames: 60, face: '', over: '', tracks: { legL: up(0, 30, 0, 30, 0), kneeL: up(0, -30, 0, -30, 0), legR: up(0, 30, 0, 30, 0), kneeR: up(0, 0, 0, 0, 0) } };
(async () => {
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const page = await browser.newPage(), errors = [], out = { errors };
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('dialog', (d) => d.accept());
    await page.goto(process.argv[2]);
    await page.waitForFunction(() => /휴지통 0/.test($('btnTrash').textContent), { timeout: 30000 });
    const checked = () => page.waitForFunction(() => document.querySelector('.fits .sum'), { timeout: 60000 });
    out.first = await page.evaluate((m) => {
      $('outfitV2').value = 'top/top003'; $('outfitV2').dispatchEvent(new Event('input'));
      window.rowOf = (kind) => document.querySelector(`.fit-row[data-fit="${kind}"]`);
      window.wearing = () => [$('outfitSetup').value, $('outfitV2').value, $('outfitV2Bottom').value];
      openMaker(newWork()); addVersion(made, { motion: m, fixes: [], n: 1, from: null, request: '걷기', refs: [] }); showMade();
      $('btnMadeSave').click(); const asks = [$('saveAsk').open, $('saveAskSays').textContent]; $('btnSaveBack').click();
      return [...asks, $('saveAsk').open, works.length]; }, WALK);
    await checked();
    out.found = await page.evaluate(() => ({ sum: document.querySelector('.fits .sum').textContent, skirt: rowOf('skirt').querySelector('li').textContent, others: rowOf('').innerText,
      marks: [...$('scrubMarks').children].map((o) => +o.value), jobs: outfitChecks.size }));
    // a frame of it: the outfit put on, held there; its picture; back in what was worn
    out.look = await page.evaluate(async () => { rowOf('skirt').querySelector('li [data-look]').click(); const at = [wearing(), playing, frame, !!document.querySelector('[data-do="unlook"]')];
      rowOf('skirt').querySelector('[data-do="looks"]').click(); await new Promise((r) => setTimeout(r, 600));
      const pic = rowOf('skirt').querySelector('.looks img'); await pic.decode(); const n = [document.querySelectorAll('.looks img').length, pic.naturalWidth, wearing()];
      document.querySelector('[data-do="unlook"]').click(); return { at, n, back: wearing(), playing }; });
    // the AI told of what was found; made for it: a new version, seen again
    await page.evaluate(() => rowOf('skirt').querySelector('[data-do="fit"]').click());
    await page.waitForFunction(() => $('planCard'), { timeout: 15000 });
    out.told = await page.evaluate(() => made.card.request);
    await page.evaluate(() => document.querySelector('#planCard [data-do="make"]').click());
    await page.waitForFunction(() => made.versions.length === 2, { timeout: 15000 });
    await checked();
    out.fitted = await page.evaluate(() => ({ own: rowOf('skirt').querySelector('.note').textContent, old: !!rowOf('skirt').querySelector('.plan-badge') }));
    // the motion changed under it: said to be the one before
    await page.evaluate(() => { $('makeRequest').value = '덜'; $('btnMake').click(); });
    await page.waitForFunction(() => made.versions.length === 3, { timeout: 15000 });
    await checked();
    out.old = await page.evaluate(() => { const badge = rowOf('skirt').querySelector('.plan-badge')?.textContent; $('btnMadeSave').click(); const says = $('saveAskSays').textContent; $('btnSaveBack').click(); return [badge, says]; });
    // the maker left while it looks: let go
    out.left = await page.evaluate(async () => { const m = structuredClone(madeNow()); m.tracks.head = [[0, 0], [20, 3], [m.frames, 0]]; checkOutfits(m); await new Promise((r) => setTimeout(r, 300)); const id = checking.c.job;
      $('btnMakeBack').click(); for (let i = 0; i < 40; i++) { const j = await api(`/api/jobs/${id}`); if (j.state !== 'running' && j.state !== 'queued') return [j.state, checking]; await new Promise((r) => setTimeout(r, 200)); } });
    // one gone wrong: said, and asked again
    out.failed = await page.evaluate(async () => { const was = window.fetch; window.fetch = async (u, o) => (/outfits$/.test(u) ? new Response('{"error":"<b>안 됨</b>"}', { status: 500 }) : was(u, o));
      $('btnWorks').click(); document.querySelector('#worksList .work').click(); outfitChecks.clear(); await checkOutfits(madeNow());
      const el = document.querySelector('.fits [role="status"]'), r = [el.textContent, el.querySelectorAll('b').length, !!el.querySelector('[data-do="check"]')]; window.fetch = was; return r; });
    await page.evaluate(() => { $('btnMadeSave').click(); $('btnSaveAnyway').click(); });
    await page.waitForFunction(() => /저장했습니다/.test($('listSays').textContent), { timeout: 15000 });
    process.stdout.write(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
