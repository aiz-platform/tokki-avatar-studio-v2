// 점검하기 in the maker: asked for, by itself only after a mend; what it found put on and looked at; the ways to mend it picked, left out, said of, made in
// one ask; checked again with no ask of the AI; saved unasked; 전체 점검 over 저장. usage: node tests/viewer_motion_outfits.js <url of rig_test/index.html?view=motions>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const up = (...v) => v.map((x, i) => [i * 15, x]);
const WALK = { label: '걷기', about: '', cannot: '', frames: 60, face: '', over: '', tracks: { legL: up(0, 30, 0, 30, 0), kneeL: up(0, -30, 0, -30, 0), legR: up(0, 30, 0, 30, 0), kneeR: up(0, 0, 0, 0, 0) } };
(async () => {
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const page = await browser.newPage(), errors = [], out = { errors };
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('dialog', (d) => d.accept());
    await page.goto(process.argv[2]);
    await page.waitForFunction(() => /휴지통 0/.test($('btnTrash').textContent), { timeout: 30000 });
    const ready = (sel) => page.waitForFunction((s) => document.querySelector(`.fits ${s}`) && !checking, { timeout: 60000 }, sel);
    const versions = (n) => page.waitForFunction((k) => made.versions.length === k && !going, { timeout: 15000 }, n);
    out.first = await page.evaluate(async (m) => {
      window.asked = []; const was = window.fetch; window.fetch = (u, o) => { if (o?.body && /motion-v2\/(?!works)/.test(u)) asked.push([String(u).split('/').pop(), JSON.parse(o.body)]); return was(u, o); };
      window.rowOf = (kind) => document.querySelector(`.fit-row[data-fit="${kind}"]`);
      window.press = (what, kind) => (kind == null ? document.querySelector('.fits') : rowOf(kind)).querySelector(`[data-do="${what}"]`).click();
      window.wearing = () => [$('outfitSetup').value, $('outfitV2').value, $('outfitV2Bottom').value];
      $('outfitV2').value = 'top/top003'; $('outfitV2').dispatchEvent(new Event('input'));
      openMaker(newWork()); const none = !document.querySelector('.fits');
      addVersion(made, { motion: m, fixes: [], n: 1, from: null, request: '걷기', refs: [] }); showMade();
      await new Promise((r) => setTimeout(r, 900));
      return { none, button: document.querySelector('.fits [data-do="check"]').textContent, asked: asked.length, basis: $('makeBasis').textContent }; }, WALK);
    // stopped: asked for again
    out.stopped = await page.evaluate(async () => { press('check'); await new Promise((r) => setTimeout(r, 500)); press('stopcheck'); if (settling) await settling;
      return [!!document.querySelector('.fits [data-do="check"]'), checking, asked.map((a) => a[0])]; });
    await page.evaluate(() => press('check'));
    await ready('[data-do="mend"]');
    out.found = await page.evaluate(() => ({ sum: document.querySelector('.fits .sum').textContent, skirt: rowOf('skirt').querySelector('ul').textContent, own: rowOf('all').innerText, others: rowOf('').innerText,
      items: document.querySelector('.item-notes')?.innerText || '', tips: rowOf('skirt').querySelectorAll('.tip').length, again: !!document.querySelector('.fits [data-do="check"]'),
      told: asked.at(-1), marks: [...$('scrubMarks').children].map((o) => +o.value), jobs: outfitChecks.size }));
    // a frame of it: the outfit put on, held there; its picture; back in what was worn
    out.look = await page.evaluate(async () => { rowOf('skirt').querySelector('li [data-look]').click(); const at = [wearing(), playing, frame, !!document.querySelector('[data-do="unlook"]')];
      press('looks', 'skirt'); await new Promise((r) => setTimeout(r, 600));
      const pic = rowOf('skirt').querySelector('.looks img'); await pic.decode(); const n = [document.querySelectorAll('.looks img').length, pic.naturalWidth, wearing()];
      press('unlook'); return { at, n, back: wearing(), playing }; });
    // 전체 점검: stopped, what was known is there again; let go on, seen whole, the AI not asked again of the same findings
    out.whole = await page.evaluate(async () => { const b = $('btnCheckAll'), says = () => [b.textContent, b.disabled, $('checkAllSays').textContent], n = asked.length, r = { before: says() };
      r.over = !!(b.compareDocumentPosition($('btnMadeSave')) & Node.DOCUMENT_POSITION_FOLLOWING);
      b.click(); r.on = b.textContent; b.click(); if (settling) await settling; r.stopped = [says(), !!document.querySelector('.fits [data-do="mend"]')];
      const was = window.fetch; window.fetch = async (u, o) => (/outfits$/.test(u) ? new Response('{"error":"<b>안 됨</b>"}', { status: 500 }) : was(u, o));
      await checkOutfits(shownMotion(), true); r.failed = [says(), !!document.querySelector('.fits [data-do="mend"]')]; window.fetch = was;
      await checkOutfits(shownMotion(), true); r.done = says(); r.tips = rowOf('skirt').querySelectorAll('.tip').length;
      r.asked = asked.slice(n).map(([k, body]) => [k, body.whole, body.worn]); return r; });
    // the second way picked, said of; the long ones left as they are: one ask, one version, seen again when asked for
    await page.evaluate(() => { const type = (sel, text) => { const t = document.querySelector(sel); t.value = text; t.dispatchEvent(new Event('input')); };
      rowOf('skirt').querySelectorAll('.tip input')[1].click(); type('[data-says="skirt"]', '<b>더 작게</b>'); type('[data-says="note"]', '천천히'); if (rowOf('long')?.querySelector('[data-do="leave"]')) press('leave', 'long');
      window.kept = [document.querySelector('[data-says="skirt"]').value, rowOf('skirt').querySelectorAll('.tip input')[1].checked]; press('mend'); window.busy = document.querySelector('.fits [data-do="mend"]').disabled; });
    await versions(2);
    out.mended = await page.evaluate(() => { const v = made.versions[1]; return { kept, busy, sent: asked.findLast((a) => a[0] === 'fix'), request: v.request, bold: document.querySelectorAll('.ask b').length, fits: Object.keys(v.motion.fits), same: JSON.stringify(v.motion.tracks) === JSON.stringify(made.versions[0].motion.tracks),
      left: v.left, own: rowOf('skirt').querySelector('.note').textContent }; });
    await ready('.sum');
    await page.waitForFunction(() => /다시 점검했습니다/.test($('makeState').textContent), { timeout: 15000 });
    out.again = await page.evaluate(() => ({ says: $('makeState').textContent, after: asked.slice(asked.findLastIndex((a) => a[0] === 'fix') + 1).map((a) => a[0]), sum: document.querySelector('.fits .sum').textContent, asks: asked.filter((a) => a[0] === 'tips').length }));
    // the one before picked again: what was found is there
    out.back = await page.evaluate(() => { document.querySelectorAll('#makeHistory .ver')[0].click(); const r = !!document.querySelector('.fits [data-do="mend"]'); document.querySelectorAll('#makeHistory .ver')[1].click(); return r; });
    // the motion changed under the skirt's (in trousers): said to be the one before
    await page.evaluate(() => { $('makeRequest').value = '덜'; $('btnMake').click(); });
    await versions(3);
    await page.evaluate(() => press('check'));
    await ready('.sum');
    out.old = await page.evaluate(() => [rowOf('skirt').querySelector('.plan-badge.warn')?.textContent, rowOf('skirt').querySelector('ul').textContent]);
    // the maker left while it looks: let go
    out.left = await page.evaluate(async () => { const m = structuredClone(madeNow()); m.tracks.head = [[0, 0], [20, 3], [m.frames, 0]]; checkOutfits(m); await new Promise((r) => setTimeout(r, 400)); const id = (await checking.run.asked).id;
      $('btnMakeBack').click(); for (let i = 0; i < 40; i++) { const j = await api(`/api/jobs/${id}`); if (j.state !== 'running' && j.state !== 'queued') return [j.state, checking]; await new Promise((r) => setTimeout(r, 200)); } });
    // gone wrong: the check, then the ways to mend; each said, and asked for again
    out.failed = await page.evaluate(async () => { const was = window.fetch, bad = (re) => { window.fetch = async (u, o) => (re.test(u) ? new Response('{"error":"<b>안 됨</b>"}', { status: 500 }) : was(u, o)); };
      $('btnWorks').click(); document.querySelector('#worksList .work').click(); outfitChecks.clear(); bad(/outfits$/); await checkOutfits(shownMotion());
      const says = (what) => { const b = document.querySelector(`.fits [data-do="${what}"]`), el = b.parentNode.querySelector('[role="status"]'); return [el.textContent, el.querySelectorAll('b').length]; };
      const first = says('check'); outfitChecks.clear(); bad(/tips$/); await checkOutfits(shownMotion()); const second = says('tips'); window.fetch = was; press('tips'); return [first, second]; });
    await ready('.tip');
    await page.evaluate(() => $('btnMadeSave').click());
    await page.waitForFunction(() => /저장했습니다/.test($('listSays').textContent), { timeout: 15000 });
    process.stdout.write(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
