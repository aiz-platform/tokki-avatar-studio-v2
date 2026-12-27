// 모션 점검 and 메모 pressed in the studio (test_motion_check.py): node motion_check_page.js <the studio's address>
//   -> {checked: the card's words, ok, stopped: the motion opened from a finding, memos: the list's rows, opened, errors}
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  const out = { errors: [] };
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(60000);
    page.on('pageerror', (e) => out.errors.push(e.message));
    await page.goto(process.argv[2], { waitUntil: 'load' });
    await page.evaluate(() => { if (partsSystem !== 'v2') setParts('v2'); setMode('motion'); });
    const frame = await (await page.waitForSelector('#motionv2-frame[src]')).contentFrame();
    await frame.waitForFunction(() => typeof motionCheck === 'function' && document.getElementById('btnMotionCheck').onclick);
    await frame.evaluate(() => document.getElementById('btnMotionCheck').click());
    await frame.waitForFunction(() => /초에 봤습니다|못했습니다/.test(document.getElementById('motionCheckState').textContent));
    out.checked = await frame.$eval('#motionCheckState', (e) => e.textContent);
    out.ok = await frame.$$eval('#motionCheckList details .mc-row', (r) => r.length);
    out.stopped = await frame.evaluate(() => { document.querySelector('#motionCheckList .mc-row[data-m="disco"]').click(); return [picked, playing, frame > 0]; });
    await frame.evaluate(() => { showMotionAt('disco', 20); document.getElementById('btnMotionMemo').click(); });
    await frame.waitForFunction(() => document.activeElement.id === 'motionMemoText');
    await frame.evaluate(() => { document.getElementById('motionMemoText').value = '팔이 너무 빨라요 <b>'; document.getElementById('motionMemoSave').click(); });
    await frame.waitForFunction(() => /저장/.test(document.getElementById('motionMemoSays').textContent));
    out.saved = await frame.$eval('#motionMemoSays', (e) => e.textContent);
    await frame.evaluate(() => play('st_idle'));
    await page.evaluate(() => document.getElementById('btn-memos').click());
    await page.waitForFunction(() => !document.getElementById('memos').hidden);
    out.memos = await page.$$eval('.memo-row', (r) => r.map((e) => [e.querySelector('b').textContent, e.querySelector('p').textContent]));
    await page.evaluate(() => document.querySelector('.memo-row button').click());
    await frame.waitForFunction(() => picked === 'disco');
    out.opened = await frame.evaluate(() => [picked, frame, document.getElementById('motionMemoText').value]);
    await page.evaluate(() => document.getElementById('btn-memos').click());
    await page.waitForFunction(() => !document.getElementById('memos').hidden);
    await page.evaluate(() => document.querySelectorAll('.memo-row button')[1].click());
    await page.waitForFunction(() => document.querySelector('.memo-row.done'));
    out.done = await page.$eval('#memos-meta', (e) => e.textContent);
  } finally { await browser.close(); }
  process.stdout.write(JSON.stringify(out), () => process.exit(0));
})().catch((e) => { console.error(e); process.exit(1); });
