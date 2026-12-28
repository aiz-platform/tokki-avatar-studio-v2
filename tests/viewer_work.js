// The header's 작업 ▾ (catalog/studio/work.js): the menu opens with 작업 내보내기, 작업 불러오기 and the newest exports;
// 작업 내보내기 writes a zip of all of it, that the list then shows; a work zip picked opens 작업 불러오기 with what it would
// bring in (a group a box, the counts, the catalog's warning), and 불러오기 takes all of it, then the sets are read again.
// usage: node tests/viewer_work.js <viewer url> <a work zip to pick> <a memo zip to pick>
const puppeteer = require('../tools/node_modules/puppeteer-core');

(async () => {
  const [url, zip] = process.argv.slice(2);
  const browser = await puppeteer.launch({
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const page = await browser.newPage();
    const errors = [], toasts = [];
    page.on('pageerror', (e) => errors.push(String(e.message || e)));
    await page.exposeFunction('sawToast', (t) => toasts.push(t));
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => window.studioSetsReady);
    await page.evaluate(() => new MutationObserver(() => {
      const t = document.getElementById('toast').textContent;
      if (t) window.sawToast(t);
    }).observe(document.getElementById('toast'), { childList: true, characterData: true, subtree: true }));
    const list = () => page.evaluate(() => ({
      open: !document.getElementById('work-list').hidden,
      items: [...document.querySelectorAll('#work-list > button')].map((b) => b.firstChild.textContent),
      says: [...document.querySelectorAll('#work-list > button > .catalog-when')].filter((e) => e.offsetHeight && e.textContent).length,
      recent: [...document.querySelectorAll('#work-recent > *')].map((e) => e.textContent) }));
    await page.click('#btn-work-menu');
    await page.waitForFunction(() => !document.querySelector('#work-recent').textContent.includes('읽는 중'));
    const first = await list();
    await page.click('#btn-export-work');
    await page.waitForFunction(() => document.getElementById('toast').textContent.startsWith('작업을 내보냈습니다'));
    const afterExport = await list();  // (shut by the export)
    await page.click('#btn-work-menu');
    await page.waitForFunction(() => document.querySelector('#work-recent .work-recent-item'));
    const second = await list();
    await page.mouse.click(5, 300);  // (a click elsewhere shuts it)
    const shut = await list();

    // (the 파츠 v2 motions' page open: what comes in shows in it with no reload)
    await page.evaluate(() => { document.getElementById('motionv2-frame').src = 'rig_test/index.html?view=motions'; });
    const v2Page = await (await page.$('#motionv2-frame')).contentFrame();
    await v2Page.waitForFunction(() => document.getElementById('btnTrash')?.textContent === '휴지통 0', { timeout: 30000 });
    const made = () => v2Page.evaluate(() => [...document.querySelectorAll('[data-m^="m2_"] b')].map((b) => b.textContent));
    const v2 = [await made()];
    const input = await page.$('#work-import-file');
    await input.uploadFile(zip);
    await page.waitForFunction(() => !document.getElementById('work-import').hidden, { timeout: 20000 });
    const dialog = await page.evaluate(() => ({
      meta: document.getElementById('work-import-meta').textContent,
      warn: document.querySelector('#work-import-body .work-import-warn')?.textContent || '',
      groups: [...document.querySelectorAll('#work-import-body fieldset')].map((f) => ({
        group: f.dataset.group, title: f.querySelector('legend').textContent, counts: f.querySelector('.note').textContent })),
      ok: [document.getElementById('work-import-ok').textContent, document.getElementById('work-import-ok').disabled] }));
    await page.click('#work-import-ok');
    await page.waitForFunction(() => document.getElementById('work-import').hidden, { timeout: 20000 });
    await page.waitForFunction(() => document.getElementById('toast').textContent.startsWith('불러왔습니다'));
    await v2Page.waitForFunction(() => document.querySelector('[data-m^="m2_"]'), { timeout: 20000 });
    v2.push(await made());
    const sets = await page.evaluate(async () => (await (await fetch('api/sets')).json()).sets.map((s) => [s.id, s.name]));
    const types = await page.evaluate(async () => (await (await fetch('api/motion-types')).json()).assigned);
    await page.click('#btn-memo-menu');
    const memoItems = await page.evaluate(() => [...document.querySelectorAll('#memo-list > button')].map((b) => b.textContent));
    await (await page.$('#memo-import-file')).uploadFile(process.argv[4]);
    await page.waitForFunction(() => !document.getElementById('memos').hidden, { timeout: 20000 });
    const memo = await page.evaluate(() => ({ rows: [...document.querySelectorAll('.memo-row')].map((r) => [r.querySelector('b').textContent, !!r.closest('details')]),
      count: document.getElementById('btn-memo-menu').textContent, meta: document.getElementById('memos-meta').textContent, done: document.querySelector('.memo-done > summary').textContent }));
    process.stdout.write(JSON.stringify({ memoItems, memo, first, afterExport, second, shut, dialog,
                                          toasts, v2, sets, types, errors }));
  } finally {
    await browser.close();
  }
})();
