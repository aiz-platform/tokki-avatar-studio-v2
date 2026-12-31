// 모션 점검 and 메모 pressed in the studio (test_motion_check.py): node motion_check_page.js <the studio's address>
//   -> {checked: the card's words, ok, stopped: the motion opened from a finding, memos: the list's rows, opened, errors}
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  const out = { errors: [] };
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(60000);
    page.on('pageerror', (e) => out.errors.push(e.message));
    await page.goto(process.argv[2], { waitUntil: 'load' });
    await page.evaluate(() => { setMode('motion'); });
    const frame = await (await page.waitForSelector('#motionv2-frame[src]')).contentFrame();
    await frame.waitForFunction(() => typeof motionCheck === 'function' && document.getElementById('btnMotionCheck').onclick);
    await frame.evaluate(() => document.getElementById('btnMotionCheck').click());
    await frame.waitForFunction(() => /초에 봤습니다|못했습니다/.test(document.getElementById('motionCheckState').textContent));
    out.checked = await frame.$eval('#motionCheckState', (e) => e.textContent);
    out.ok = await frame.$$eval('#motionCheckList details .mc-row', (r) => r.length);
    out.stopped = await frame.evaluate(() => { document.querySelector('#motionCheckList .mc-row[data-m="disco"]').click(); return [picked, playing, frame > 0]; });
    // a finding to a memo, then said fine as it is and back, and still fine at the next check
    const click = (cls) => frame.evaluate((c) => document.querySelector('#motionCheckList ' + c).click(), cls), look = () => frame.evaluate(() => [document.querySelectorAll('#motionCheckList > .mc-line').length, document.querySelectorAll('#motionCheckList [data-of="kept"] .mc-line').length]);
    out.finding = await frame.$eval('#motionCheckList > .mc-line .mc-row', (e) => e.textContent);
    await click('> .mc-line .mc-memo');
    await frame.waitForFunction(() => document.activeElement.id === 'motionMemoText');
    out.drafted = await frame.$eval('#motionMemoText', (e) => e.value);
    out.fine = [await look()];
    for (const cls of ['> .mc-line .mc-keep', '[data-of="kept"] .mc-keep', '> .mc-line .mc-keep']) {
      const [n] = await look();
      await click(cls);
      await frame.waitForFunction((k) => document.querySelectorAll('#motionCheckList > .mc-line').length !== k, {}, n);
      out.fine.push(await look());
    }
    await frame.evaluate(() => document.getElementById('btnMotionCheck').click());
    await frame.waitForFunction(() => document.querySelector('#motionCheckList .mc-line'));
    out.fine.push(await look());
    await frame.evaluate(() => { showMotionAt('disco', 20); document.getElementById('btnMotionMemo').click(); });
    await frame.waitForFunction(() => document.activeElement.id === 'motionMemoText');
    await frame.evaluate(() => { const t = document.getElementById('motionMemoText'); t.value = '팔이 너무 빨라요 <b>'; t.dispatchEvent(new Event('input')); });
    // (닫기 with words not kept asks first; 등록 closes the window and says so over the bar)
    out.closing = await frame.evaluate(() => { const w = document.getElementById('motionMemo'), asked = []; window.confirm = (q) => { asked.push(q); return false; };
      document.getElementById('motionMemoClose').click(); return [asked.length, w.open, document.getElementById('motionMemoShot').src.startsWith('blob:')]; });
    await frame.evaluate(() => document.getElementById('motionMemoSave').click());
    await frame.waitForFunction(() => !document.getElementById('motionMemo').open);
    out.saved = await frame.$eval('#barToast', (e) => e.textContent);
    await frame.evaluate(() => play('st_idle'));
    await page.evaluate(() => document.getElementById('btn-memos').click());
    await page.waitForFunction(() => !document.getElementById('memos').hidden);
    out.solid = await page.$eval('#memos > div', (e) => getComputedStyle(e).backgroundColor);
    out.memos = await page.$$eval('.memo-row', (r) => r.map((e) => [e.querySelector('b').textContent, e.querySelector('p').textContent, e.querySelector('.note').textContent.split(' · ')[0], [...e.querySelectorAll('button, input')].map((b) => b.textContent)]));
    out.count = await page.$eval('#btn-memo-menu', (e) => e.textContent);
    await page.evaluate(() => { window.copied = []; navigator.clipboard.writeText = async (t) => { window.copied.push(t); }; });
    await page.evaluate(() => { document.querySelector('.memo-copy').click(); document.getElementById('memos-copy').click(); });
    out.copied = await page.evaluate(() => window.copied);
    // opened: the motion at its frame in what was worn then, with the page not loaded yet and with it loaded, whatever is on now (none kept: what is on stays)
    const wearing = () => ['outfitV2', 'outfitV2Bottom'].map((id) => document.getElementById(id).value);
    out.worn = await frame.evaluate(wearing);
    await page.evaluate(() => { setMode('edit'); document.querySelector('.memo-open').click(); });
    await frame.waitForFunction(() => picked === 'disco');
    out.opened = await frame.evaluate(() => [picked, frame, document.getElementById('motionMemoText').value]);
    out.wornOpened = await frame.evaluate(wearing);
    await page.evaluate(async () => { await fetch('api/memos', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ motion: 'disco', label: '디스코 포인트', frame: 20, worn: ['top/top002', 'bottom/bottom002'], memo: '소매' }) }); });
    await page.reload({ waitUntil: 'load' });
    await page.evaluate(() => document.getElementById('btn-memos').click());
    await page.waitForFunction(() => !document.getElementById('memos').hidden);
    await page.evaluate(() => document.querySelector('.memo-open').click());
    const fresh = await (await page.waitForSelector('#motionv2-frame[src]')).contentFrame();
    await fresh.waitForFunction(() => typeof picked !== 'undefined' && picked === 'disco');
    await new Promise((r) => setTimeout(r, 500));
    out.wornFresh = await fresh.evaluate(wearing);
    await fresh.evaluate(() => { wear({ top: 'top/top001', bottom: 'bottom/bottom001', shoes: '', socks: '' }); play('st_idle'); });
    await page.evaluate(() => { setMode('edit'); document.querySelector('.memo-open').click(); });
    await fresh.waitForFunction(() => picked === 'disco');
    await new Promise((r) => setTimeout(r, 500));
    out.wornAgain = await fresh.evaluate(wearing);
  } finally { await browser.close(); }
  process.stdout.write(JSON.stringify(out), () => process.exit(0));
})().catch((e) => { console.error(e); process.exit(1); });
