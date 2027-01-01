// The studio's 점검 tab on a run made beforehand: its issues listed, one dismissed and shown again.
// usage: node tests/viewer_check_tab.js <viewer url>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const openTab = require('./open_tab');

(async () => {
  const [url] = process.argv.slice(2);
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  const errors = [];
  try {
    const page = await browser.newPage();
    page.on('pageerror', (e) => errors.push(e.message));
    const offered = [];  // what each box offers (보관: a name with the run's date and time)
    page.on('dialog', (d) => d.accept());
    const answer = async () => { await page.waitForSelector('#ask:not([hidden])'); offered.push(await page.$eval('#ask-input', (e) => e.value)); await page.$eval('#ask-input', (e) => { e.value = '테스트용'; }); await page.click('#ask-form [type=submit]'); };  // (in the page: the app's window has no prompt())
    await page.goto(url, { waitUntil: 'networkidle0' });
    await openTab(page, 'check');
    await page.waitForFunction(() => document.querySelectorAll('.check-issue').length > 0, { timeout: 30000 });
    const count = () => page.$$eval('.check-issue', (e) => e.length);
    const filter = (text) => page.evaluate((t) => [...document.querySelectorAll('#check-filter button')]
      .find((b) => b.textContent.startsWith(t)).click(), text);
    const listed = await count();
    const summary = await page.$eval('#check-sum', (e) => e.textContent);
    const fresh = await page.$$eval('.check-issue .new', (e) => e.length);
    const levels = await page.$$eval('#check-filter button', (bs) => bs.map((b) => b.textContent));
    // 기록: the older run picked (its one issue), kept under a name, then the latest again
    const runs = await page.$$eval('#check-run option', (e) => e.length);
    const latest = await page.$eval('#check-run', (e) => e.value);
    await page.select('#check-run', '20260101-000000');
    await page.waitForFunction(() => document.querySelectorAll('.check-issue').length === 1, { timeout: 30000 });
    const older = await count();
    await page.click('#btn-check-keep'); await answer();
    await page.waitForFunction(() => document.querySelector('#btn-check-keep').textContent === '보관 해제', { timeout: 30000 });
    const keptButton = await page.$eval('#btn-check-keep', (e) => e.textContent);
    const keptOption = await page.$eval('#check-run', (e) => e.selectedOptions[0].textContent);
    await page.click('#btn-check-unkeep-all');  // 전체삭제: every kept one removed, the run itself still listed
    await page.waitForFunction(() => document.querySelector('#btn-check-keep').textContent === '보관', { timeout: 30000 });
    const cleared = await page.$eval('#check-run', (e) => e.selectedOptions[0].textContent);
    const clearOff = await page.$eval('#btn-check-unkeep-all', (e) => e.disabled);
    await page.select('#check-run', latest);
    await page.waitForFunction(() => document.querySelectorAll('.check-issue').length === 2, { timeout: 30000 });
    await page.click('.check-issue .dismiss'); await answer();
    await new Promise((r) => setTimeout(r, 500));
    const afterDismiss = await count();
    await filter('숨긴 것');
    await new Promise((r) => setTimeout(r, 300));
    const hidden = await count();
    await page.click('.check-issue .dismiss');
    await new Promise((r) => setTimeout(r, 500));
    await filter('볼 것');
    await new Promise((r) => setTimeout(r, 300));
    const back = await count();
    // 부위 · 의상: chips counted, several picked at once
    const chipTexts = (id) => page.$$eval(`#${id} button`, (bs) => bs.map((b) => b.textContent.trim()));
    const pick = (id, text) => page.evaluate((id, t) => [...document.querySelectorAll(`#${id} button`)]
      .find((b) => b.textContent.trim().startsWith(t)).click(), id, text);
    const picks = { parts: await chipTexts('check-parts') };
    await pick('check-parts', '상의'); picks.top = await count();
    picks.outfits = await chipTexts('check-outfits');
    await pick('check-outfits', 'top003'); picks.one = await count();
    await pick('check-outfits', 'top004'); picks.two = await count();
    await pick('check-outfits', '전체'); await pick('check-parts', '전체'); picks.all = await count();
    // an outfit of more than 20: a line till opened, 20 cards at a time, the biggest first; a small one apart
    const folds = await page.evaluate(() => {
      const kept = checkRun, el = () => document.querySelector('.check-fold'), n = () => el().querySelectorAll('.check-issue').length, out = [];
      checkRun = { ...kept, id: 'many', issues: Array.from({ length: 25 }, (_, i) => ({ ...kept.issues[0], id: `x${i}`, size: i, level: i ? 'look' : 'small' })) };
      renderCheckIssues(); out.push(document.querySelectorAll('.check-fold').length, el().open, n());
      el().querySelector('summary').click(); out.push(el().open, n(), el().querySelector('.check-issue').dataset.id);
      el().querySelector('.more').click(); out.push(n(), !!el().querySelector('.more'));
      document.querySelector('#check-filter [data-show=small]').click(); out.push(n());
      document.querySelector('#check-filter [data-show=open]').click();
      checkRun = kept; renderCheckIssues();
      return out;
    });
    // 메모로 남기기: the outfit's pose opened large with the place circled, what the check said written; back to this tab
    await page.click('.check-issue .memo');
    const poses = await (await page.waitForSelector('#draft-frame:not([hidden])')).contentFrame();
    await poses.waitForFunction(() => document.getElementById('draftMemo')?.value, { timeout: 30000 });
    const memo = await poses.evaluate(() => [$('gridZoomName').textContent, $('draftMemo').value, $('gridZoomSvg').classList.contains('near'), $('gridZoomSvg').querySelectorAll('circle[stroke="#ff00c8"]').length, $('draftOk').hidden]);
    await page.click('#btn-draft-back');
    memo.push(await page.evaluate(() => mode));
    // and a motion's: stopped at the frame in the outfit it was found on
    await page.evaluate(() => openIssue({ group: 'move', mode: 'move', target: 'top/top004', motion: 'nod', frame: 7, kind: 'speed', message: '목이 돕니다' }, true));
    const motions = await (await page.waitForSelector('#motionv2-frame')).contentFrame();
    await motions.waitForFunction(() => document.getElementById('motionMemo')?.open, { timeout: 30000 });
    const moved = await motions.evaluate(() => [picked, frame, $('motionMemoText').value, memoAt.worn]);
    process.stdout.write(JSON.stringify({ listed, summary, fresh, levels, memo, moved, afterDismiss, hidden, back, picks, folds, runs, older, keptButton, keptOption,
                                          cleared, clearOff, offered, errors }));
  } finally {
    await browser.close();
  }
})();
