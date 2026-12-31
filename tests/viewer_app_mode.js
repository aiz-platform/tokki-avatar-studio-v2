// The studio page in the Mac app (the server run with AVATAR_APP=1, which says so in /app-mode.js): no request of the page
// is answered 404, every tab opens without a script error, and an outfit's changes are saved in the app's folder.
// usage: node tests/viewer_app_mode.js <viewer url>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const openTab = require('./open_tab');

(async () => {
  const [url] = process.argv.slice(2);
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const page = await browser.newPage();
    const errors = [], notFound = [];
    page.on('pageerror', (e) => errors.push(String(e.message || e)));
    // (an API, the 모아보기 page or a 점검 picture asked of the server and answered 404: favicon.ico and the like are not that)
    page.on('response', (r) => {
      const path = new URL(r.url()).pathname;
      if (r.status() === 404 && /^\/(api|lab|check-runs)\//.test(path)) notFound.push(`${r.request().method()} ${path}`);
    });
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => window.studioSetsReady);
    const app = await page.evaluate(() => window.AVATAR_APP);
    const commit = await page.$eval('#commit', (s) => s.textContent);
    const modes = await page.$$eval('#modes button[data-mode]', (bs) => bs.map((b) => b.dataset.mode));
    const groups = await page.$$eval('#menus button', (ls) => ls.map((l) => l.textContent));
    // 「도움말」: the user guide in a window of its own, the same one when pressed again
    const guides = async () => (await browser.pages()).filter((p) => p.url().endsWith('/guide.html'));
    await page.click('#btn-help');
    for (let i = 0; i < 50 && !(await guides()).length; i++) await new Promise((r) => setTimeout(r, 100));
    await page.bringToFront();
    await page.click('#btn-help');
    await new Promise((r) => setTimeout(r, 300));
    const help = await Promise.all((await guides()).map((p) => p.waitForSelector('h1').then(() => p.$eval('h1', (h) => h.textContent))));
    for (const p of await guides()) await p.close();
    await page.bringToFront();
    const tabs = {};
    for (const m of modes) {
      await openTab(page, m);
      await new Promise((r) => setTimeout(r, 400));
      tabs[m] = await page.evaluate(() => [...document.querySelectorAll('.panel')].filter((p) => !p.hidden).map((p) => p.id));
    }
    const lab = await page.evaluate(() => document.getElementById('lab-frame').getAttribute('src'));
    const checks = await page.$$eval('.check-group', (bs) => bs.map((b) => b.value));
    // an outfit of the catalog in every pose with its memos, its 의상 조정 and 조각 수정 to look at; 「+ SVG 올리기」
    await openTab(page, 'edit');
    await page.evaluate(() => [...document.querySelectorAll('#tabs button')].find((b) => b.textContent === '의상').click());
    const top = () => [...document.querySelectorAll('#grid .cell')].find((c) => c.querySelector('.name')?.textContent === 'top001');
    await page.waitForFunction(`(${top})()`);
    await page.evaluate(`(${top})().click()`);
    await page.waitForFunction("document.querySelector('#item-bar:not([hidden]) button')");
    const poses = { upload: !!(await page.$('#grid .cell.upload')) };
    await page.evaluate("document.querySelector('#item-bar button').click()");
    const inFrame = async (ready) => {
      await page.waitForFunction((ready) => { try { return document.querySelector('#draft-frame').contentWindow.eval(ready); } catch { return false; } }, { timeout: 30000 }, ready);
      return (await page.$('#draft-frame')).contentFrame();
    };
    let frame = await inFrame("document.querySelectorAll('#draftView figure').length === 11");
    await frame.click('[data-cell="0"]');
    await frame.type('#draftMemo', '앱에서 쓴 메모');
    await frame.click('#draftMemoSave');
    await page.waitForFunction(() => !document.getElementById('btn-draft-memos').hidden);
    poses.memos = await page.$eval('#btn-draft-memos', (b) => b.textContent);
    await page.evaluate(() => document.querySelectorAll('#draft-view button')[1].click());
    frame = await inFrame(`document.body.classList.contains('draft-moves') && !!document.querySelector('#peList button')`);
    poses.own = await frame.$$eval('#labNav button.own', (bs) => bs.map((b) => b.checkVisibility()));
    // 의상 조정 and 조각 수정 saved: in the app's data folder
    await frame.waitForFunction(() => document.querySelector('#pePast'));  // (the saved ones read: it can save)
    await frame.evaluate(() => { const s = document.getElementById('topLength'); s.value = 'tuck'; s.dispatchEvent(new Event('input')); });
    await frame.waitForFunction(() => document.getElementById('fitSaved').textContent === '이 상의에 저장됨');
    await frame.evaluate(() => { document.querySelector('#peList button').click(); const c = document.getElementById('peFill'); c.value = '#123456'; c.dispatchEvent(new Event('input')); c.dispatchEvent(new Event('change')); });
    await frame.evaluate(() => document.getElementById('peSave').click());
    await frame.waitForFunction(() => document.getElementById('peFlow').textContent);
    poses.flow = await frame.$eval('#peFlow', (b) => b.textContent);
    poses.saved = await frame.evaluate(() => ['fitSaved', 'peSaved'].map((i) => document.getElementById(i).textContent));
    // 「로그아웃」: only with the shell that asked for the sign-in (app/preload.js), and only after a yes
    const logout = { without: await page.$eval('#btn-logout', (b) => b.checkVisibility()) };
    const signedIn = await browser.newPage();
    await signedIn.evaluateOnNewDocument(() => { window.logouts = 0; window.avatarShell = { logout: () => { window.logouts += 1; } }; });
    await signedIn.goto(url, { waitUntil: 'networkidle0' });
    logout.beside = await signedIn.$eval('#btn-help', (b) => b.nextElementSibling.id);
    await signedIn.click('#btn-logout');
    await signedIn.click('#ask-yes-cancel');
    logout.cancelled = await signedIn.evaluate(() => window.logouts);
    await signedIn.click('#btn-logout');
    await signedIn.click('#ask-yes-ok');
    logout.yes = await signedIn.evaluate(() => window.logouts);
    process.stdout.write(JSON.stringify({ help, logout, poses, app, commit, modes, groups, tabs, lab, checks, notFound, errors }));
  } finally {
    await browser.close();
  }
})();
