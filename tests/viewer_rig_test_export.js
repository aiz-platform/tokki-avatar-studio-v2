// The 리깅 테스트's Lottie 내보내기, pressed: off till a motion is picked; the note says where the file is; the bones shown
// on the page (보기 옵션) are not in it. usage: node tests/viewer_rig_test_export.js <page url>
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const b = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const p = await b.newPage(); const errors = [];
    p.on('pageerror', (e) => errors.push(e.message));
    await p.goto(process.argv[2]);
    const st = () => p.evaluate(() => ({ off: btnExport.disabled, note: exportNote.textContent }));
    const out = { start: await st() };
    await p.evaluate(() => { showBones.checked = true; document.querySelector('#motionBtns button[data-m="st_wave"]').click(); });
    out.picked = await st();
    await p.evaluate(() => btnExport.click());
    await p.waitForFunction(() => /^(저장함|내보내지)/.test(exportNote.textContent), { timeout: 60000 });
    out.done = await st();
    // the file's name pressed: shown in the Finder; refused, the reason beside it
    out.link = await p.evaluate(async () => { const a = exportNote.querySelector('.filelink'), c = getComputedStyle(a), was = window.fetch, asked = [];
      const wait = () => new Promise((r) => setTimeout(r, 50));
      let ok = true; window.fetch = async (path, q) => { asked.push([path, JSON.parse(q.body).path]); return { ok, json: async () => (ok ? {} : { error: '없습니다' }) }; };
      a.click(); await wait(); const good = exportNote.textContent; ok = false; a.click(); await wait(); window.fetch = was;
      return { name: a.textContent, look: [c.color, c.textDecorationLine, c.cursor], asked, good, bad: exportNote.textContent }; });
    await p.evaluate(() => btnExportGif.click());
    await p.waitForFunction(() => /\.gif|^내보내지/.test(exportNote.textContent), { timeout: 60000 });
    out.gif = await st();
    await p.evaluate(() => btnExportData.click());
    await p.waitForFunction(() => /_data\.json|^내보내지/.test(exportNote.textContent), { timeout: 60000 });
    out.data = await st();
    out.bones = await p.evaluate(() => showBones.checked);
    // the colours an app changes, named where the pieces' data does not (colour_names.json): {name: its fills} as drawn
    out.names = await p.evaluate(() => [['top/top014', 'bottom/bottom018', 'shoes/shoes003', ''], ['top/top005', 'bottom/bottom014', 'shoes/shoes006', 'socks/socks016'], ['top/top019', 'bottom/bottom020', 'none', 'socks/socks005'], ...['setup027', 'setup050', 'setup021'].map((n) => { const w = setupWorn(n); return [w.top, w.bottom, w.shoes, w.socks]; })].map(([top, bottom, shoes, socks]) => {
      wear({ top, bottom, shoes, socks }); const got = {};
      for (const [, fill, name] of rigSvg(state).matchAll(/ fill="(#\w+)"[^>]*? data-color="(top|bottom|shoes|socks)"/g)) (got[name] ||= new Set()).add(fill.toUpperCase());
      return Object.fromEntries(Object.entries(got).map(([k, v]) => [k, [...v]])); }));
    process.stdout.write(JSON.stringify({ out, errors }));
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
