// 다리가 제한된 옷 in the maker (motion_v2.FITS): a movement of its own for such an outfit, told as a 연출안, made, played only in
// one, kept with the motion, saved. usage: node tests/viewer_motion_fits.js <url of rig_test/index.html?view=motions>
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const page = await browser.newPage(), errors = [], out = { errors };
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('dialog', (d) => d.accept());
    const said = async (re) => { await page.waitForFunction((s) => new RegExp(s).test(document.getElementById('makeState').textContent), { timeout: 12000 }, re).catch(async (e) => { throw new Error(re + ' / ' + await page.evaluate(() => $('makeState').textContent + ' / ' + $('listSays').textContent) + ' / ' + errors); }); await page.evaluate(() => { $('makeState').textContent = ''; }); };
    await page.goto(process.argv[2]);
    await page.waitForFunction(() => /휴지통 0/.test($('btnTrash').textContent), { timeout: 30000 });
    await page.evaluate(() => {
      window.rowOf = (kind) => document.querySelector(`#makeThread .fit-row[data-fit="${kind}"]`);
      window.press = (kind, act) => rowOf(kind).querySelector(`[data-do="${act}"]`).click();
      window.wearing = () => [$('outfitSetup').value, $('outfitV2').value, $('outfitV2Bottom').value];
      window.elbow = (m, f) => Math.round(Math.abs(fromRest('foreR', motionAt(m, f).angles.foreR)));  // (the fake AI turns it 100 or more at frame 24)
      $('outfitV2').value = 'top/top003'; $('outfitV2').dispatchEvent(new Event('input'));
    });
    out.ranges = await page.evaluate(() => ({ skirt: SKIRT_RULES, long: { ...LONG_RULES, ...LONG_LEAN }, names: FIT_NAMES }));
    // one of the page's own: how much of its legs is left, and a movement for a skirt over it
    await page.evaluate(() => { play('squat'); $('btnMadeEdit').click(); document.querySelector('.fits [data-do="check"]').click(); });
    await page.waitForFunction(() => document.querySelector('.fits .tip') && !checking, { timeout: 60000 });
    out.before = await page.evaluate(() => { return { says: ['skirt', 'long'].map((k) => rowOf(k).querySelector('ul').textContent), hand: [24, 48].map((f) => elbow(MOTIONS.squat, f)) }; });
    await page.evaluate(() => { document.querySelectorAll('.fit-row:not([data-fit="skirt"]) [data-do="leave"]').forEach((b) => press(b.closest('.fit-row').dataset.fit, 'leave')); document.querySelector('.fits [data-do="mend"]').click(); });
    await said('시안을 재생');
    out.mended = await page.evaluate(() => ({ n: made.versions[made.at].n, kinds: Object.keys(madeNow().fits), wearing: wearing() }));
    await page.evaluate(() => { press('skirt', 'look'); $('makeRequest').value = '팔을 더'; $('btnPlan').click(); });
    await said('연출안을 확인');
    out.card = await page.evaluate(() => ({ title: document.querySelector('#planCard .plan-head b').textContent, fit: made.card.fit, basis: /치마 · 코트용 움직임을 고칩니다/.test($('makeBasis').textContent) }));
    await page.evaluate(() => document.querySelector('#planCard [data-do="make"]').click());
    await said('시안을 재생');
    const state = () => page.evaluate(() => { const m = madeNow(); return { n: made.versions[made.at].n, kinds: Object.keys(m.fits || {}), own: Object.keys(m.tracks), over: Object.keys(m.fits?.skirt?.tracks || {}), wearing: wearing(), fit: fitWorn(), row: rowOf('skirt').querySelector('.note').textContent.slice(0, 12), badge: document.querySelector('#makeThread .ver-card.on .plan-badge')?.textContent }; });
    out.made = await state();
    out.skirtHand = await page.evaluate(() => elbow(MOTIONS.draft, 24));
    await page.evaluate(() => document.querySelector('[data-do="unlook"]').click());
    out.back = await page.evaluate(() => ({ wearing: wearing(), hand: elbow(MOTIONS.draft, 24), same: rigSvg(motionAt(MOTIONS.draft, 24)).length > 0 }));
    // a long one: the skirt's until it has its own
    await page.evaluate(() => { fitBack ||= wornNow(); lookIn('long'); });
    out.long = await page.evaluate(() => ({ wearing: wearing(), fit: fitWorn(), hand: elbow(MOTIONS.draft, 24) }));
    // the motion changed later: the skirt's stays, said so; then taken out
    await page.evaluate(() => { lookIn(''); $('makeRequest').value = '덜'; $('btnMake').click(); });
    await said('시안을 재생');
    out.later = { ...(await state()), fixes: await page.evaluate(() => made.versions[made.at].fixes.at(-1)) };
    await page.evaluate(() => { $('btnMadeSave').click(); });
    await said('저장했습니다');
    await page.reload();
    await page.waitForFunction(() => document.querySelector('[data-m^="m2_"]'), { timeout: 30000 });
    out.saved = await page.evaluate(() => { const [name] = Object.keys(kept2); return { fits: Object.keys(kept2[name].fits), plays: Object.keys(MOTIONS[name].fits), setup: $('outfitSetup').value }; });
    out.unfit = await page.evaluate(() => { document.querySelector('[data-m^="m2_"]').click(); $('btnMadeEdit').click(); const rowOf = (kind) => document.querySelector(`#makeThread .fit-row[data-fit="${kind}"]`); rowOf('skirt').querySelector('[data-do="unfit"]').click();
      return [made.versions.length, !madeNow().fits, !rowOf('skirt'), !!kept2[made.name].fits]; });
    process.stdout.write(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
