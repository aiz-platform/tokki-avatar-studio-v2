// Open the studio and each of its tabs in turn; prints, per tab, the panel shown, and the script errors met on the way
// (the page's scripts, catalog/studio/*.js, share one scope: a name one leaves out shows here).
// usage: node tests/viewer_tabs.js <viewer url>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const openTab = require('./open_tab');

(async () => {
  const [url] = process.argv.slice(2);
  const browser = await puppeteer.launch({
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(String(e.message || e)));
    // what the 모션 and 리깅 pages' preview shows from their start: 편집's avatar, the sample's head, or neither yet
    await page.evaluateOnNewDocument(() => {
      if (!location.pathname.includes('rig_test/')) return;
      window.shownFirst = [];
      new MutationObserver((ms) => {
        const rig = ms.find((m) => m.target.id === 'rig')?.target;
        const now = rig && (rig.querySelector('[data-ghost]') ? 'waiting' : rig.querySelector('[data-worn]') ? 'avatar' : 'sample');
        if (now && now !== window.shownFirst.at(-1)) window.shownFirst.push(now);
      }).observe(document, { childList: true, subtree: true });
    });
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate(() => window.studioSetsReady);
    const modes = await page.$$eval('#modes button', (bs) => bs.map((b) => b.dataset.mode));
    const tabs = {}, notes = {};
    for (const m of modes) {
      await openTab(page, m);
      await new Promise((r) => setTimeout(r, 400));
      tabs[m] = await page.evaluate(() => [...document.querySelectorAll('.panel')].filter((p) => !p.hidden).map((p) => p.id));
      notes[m] = await page.$eval('#tab-note', (e) => e.textContent);
    }
    // the menus: each opens its first tab; back in one, the tab used last there
    const menus = [];
    await page.reload({ waitUntil: 'networkidle0' });
    const pressedTab = () => page.$eval('#modes button[aria-pressed="true"]', (b) => b.dataset.mode);
    for (const b of await page.$$('#menus button')) { await b.click(); menus.push([await b.evaluate((e) => e.textContent), await pressedTab()]); }
    await openTab(page, 'saved');
    await openTab(page, 'rig');
    await page.click('#menus button[data-menu="items"]');
    const again = await pressedTab();
    const shown = () => page.evaluate(() => ({
      panels: [...document.querySelectorAll('.panel')].filter((p) => !p.hidden).map((p) => p.id),
      tab: document.querySelector('#modes button[aria-pressed="true"]').dataset.mode }));
    // 리깅: the 리깅 테스트 in a frame, its preview's 크게 보기 480px
    await openTab(page, 'rig');
    await new Promise((r) => setTimeout(r, 400));
    const tab = await shown();
    const frame = await page.$eval('#rigtest-frame', (f) => f.getAttribute('src'));
    await page.waitForFunction(() => document.querySelector('#rigtest-frame').contentDocument?.querySelector('#btnZoom'), { timeout: 30000 });
    const inFrame = (sel) => page.evaluate((sel) => {
      const f = document.querySelector('#rigtest-frame'), o = f.getBoundingClientRect();
      const r = f.contentDocument.querySelector(sel).getBoundingClientRect();
      return [Math.round(o.left + r.left), Math.round(r.width)];
    }, sel);
    await page.evaluate(() => document.querySelector('#rigtest-frame').contentDocument.querySelector('#btnZoom').click());
    const sizes = { zoom: await inFrame('.lab-frame') };
    await page.evaluate(() => document.querySelector('#rigtest-frame').contentDocument.querySelector('#btnZoom').click());
    // the studio told the page the outfit 편집 has on (rig-test:ready → rig-test:avatar)
    await page.waitForFunction(() => document.querySelector('#rigtest-frame').contentWindow.eval('editAvatar') !== null, { timeout: 30000 });
    await page.waitForFunction(() => document.querySelector('#rigtest-frame').contentWindow.shownFirst.includes('avatar'), { timeout: 30000 });
    sizes.first = await page.evaluate(() => document.querySelector('#rigtest-frame').contentWindow.shownFirst);
    sizes.told = await page.evaluate(() => Object.keys(document.querySelector('#rigtest-frame').contentWindow.eval('editAvatar')).sort());
    sizes.player = await page.evaluate(() => {
      const d = document.querySelector('#rigtest-frame').contentDocument;
      return { play: !!d.querySelector('#btnPlay'), scrub: !!d.querySelector('#scrub'), bar: !!d.querySelector('#btnRigPlay') };
    });
    await openTab(page, 'motion');
    // 모션: the motions' cards, the rest motion playing on 편집's avatar, another picked, its export at hand
    const mf = await (await page.$('#motionv2-frame')).contentFrame();
    await mf.waitForFunction(() => document.querySelector('#motionBtns img')?.src && eval('editSelection') && eval('avatarAsk').get('idle')?.got, { timeout: 30000 });
    const first = await mf.evaluate(() => eval('playing'));
    await mf.waitForFunction(() => window.shownFirst.includes('avatar'), { timeout: 30000 });
    const drawn = await mf.evaluate(() => window.shownFirst);
    await mf.$eval('#motionBtns button[data-m="st_wave"]', (b) => b.click());
    await new Promise((r) => setTimeout(r, 400));
    const motionV2 = { ...(await shown()), note: await page.$eval('#tab-note', (e) => e.textContent), first, drawn, ...(await mf.evaluate(() => ({
      cards: document.querySelectorAll('#motionBtns button').length, motions: eval('Object.entries(MOTIONS).filter(([k, m]) => !REST_GROUPS.includes(motionGroupOf(k, m)))').length,
      playing: eval('playing'), frame: eval('frame'), pressed: [...document.querySelectorAll('#motionBtns button[aria-pressed="true"]')].map((b) => b.dataset.m),
      sample: eval('sampleOn'), name: document.querySelector('#motionName').textContent, info: document.querySelector('#motionInfo').textContent, card: document.querySelector('#motionBtns button[data-m="st_wave"]').textContent, note2: document.querySelector('#avatarNote').textContent, worn: ['outfitV2', 'outfitV2Bottom', 'outfitShoes', 'outfitSocks'].map((id) => document.getElementById(id).value), canExport: !document.querySelector('#btnExport').disabled,
      hidden: ['.rig-target', '.lab-nav'].every((s) => getComputedStyle(document.querySelector(s)).display === 'none') }))) };
    // the page as tall as the window below its top, to the window's bottom edge (the studio's page not scrolled); again
    // when the window changes
    const fit = () => page.evaluate(() => { const r = document.querySelector('#motionv2-frame').getBoundingClientRect();
      return [Math.round(innerHeight - r.bottom), document.documentElement.scrollHeight - innerHeight]; });
    motionV2.fit = await fit();
    const viewport = page.viewport();
    await page.setViewport({ ...viewport, height: viewport.height + 120 });
    await new Promise((r) => setTimeout(r, 200));
    motionV2.fitTaller = await fit();
    await page.setViewport(viewport);
    // 헤어 · 악세사리 · 바디템: 「움직임」 opened
    const itemsV2 = {};
    await openTab(page, 'edit');
    for (const [slot, item, tab] of [['헤어', 'hair017', '헤어'], ['헤드웨어', 'headwear029', '악세사리'], ['백아이템', 'backitem004', '바디템']]) {
      for (const [nav, text] of [['tabs', tab], ['subtabs', slot]]) {
        await page.evaluate((nav, text) => [...document.querySelectorAll(`#${nav} button`)].find((b) => b.textContent === text)?.click(), nav, text);
      }
      await page.evaluate((item) => [...document.querySelectorAll('#grid .cell')].find((c) => c.querySelector('.name').textContent === item).click(), item);
      await page.click('#item-bar button');
      await page.waitForFunction(() => document.querySelector('#btn-itemedit-delete').checkVisibility(), { timeout: 15000 });
      itemsV2[slot] = await page.$eval('#btn-itemedit-delete', (b) => b.disabled);
      await page.click('#itemedit-back');
    }
    // 모션 again with another avatar on: every card the grey shape at once, none of the avatar before, then its own again
    await mf.waitForFunction(() => [...document.querySelectorAll('#motionBtns img')].every((i) => i.src !== eval('ghostUrl')), { timeout: 60000 });
    await mf.evaluate(() => {
      const src = () => [...document.querySelectorAll('#motionBtns img')].map((i) => i.src), was = new Set(src());
      window.addEventListener('message', (e) => { if (e.data?.type === 'rig-test:avatar') window.leftOver ??= src().filter((s) => was.has(s)).length; });
    });
    await openTab(page, 'motion');
    await mf.waitForFunction(() => window.leftOver !== undefined, { timeout: 15000 });
    motionV2.changed = [await mf.evaluate(() => window.leftOver), await mf.evaluate(async () => { const i = new Image(); i.src = eval('ghostUrl'); return i.decode().then(() => i.naturalWidth, () => 0); })];
    await mf.waitForFunction(() => document.querySelector('#motionBtns img').src !== eval('ghostUrl'), { timeout: 30000 });
    // 모아보기: the 리깅 테스트's grid, the outfits in its poses
    await openTab(page, 'lab');
    await page.waitForFunction(() => document.querySelector('#lab-frame').contentDocument?.querySelectorAll('#gridRows .row').length > 0,
                               { timeout: 30000 });
    const labV2 = await page.evaluate(() => {
      const d = document.querySelector('#lab-frame').contentDocument;
      return { src: document.querySelector('#lab-frame').getAttribute('src'),
               rows: [...d.querySelectorAll('#gridRows .row')].map((r) => [r.dataset.row, r.querySelectorAll('figure svg').length]),
               shown: [...d.querySelectorAll('#gridRows .row')].filter((r) => !r.hidden).map((r) => r.dataset.row), none: d.querySelector('#gridNone').checkVisibility(),
               poses: [...d.querySelectorAll('#gridPicks button[data-pose]')].map((b) => b.dataset.pose) };
    });
    // 크게 보기 → 세트에 추가: the avatar 편집 has on with top011 put on, kept under the name asked
    const lab = await (await page.$('#lab-frame')).contentFrame();
    await lab.click('#gridPicks button[data-pose]');
    await lab.click('#gridPicks button[data-outfit="top/top011"]');
    labV2.kept = await lab.evaluate(() => JSON.parse(localStorage.getItem('pose-rig-lab.gridOn')).outfit);
    await lab.click('#gridRows .row[data-row="top/top011"] figure');
    // (opened in the middle of what the studio's window shows of the frame, not by the cell: no scrolling to it)
    const zoomOnScreen = await page.evaluate(() => {
      const f = document.querySelector('#lab-frame'), card = f.contentDocument.querySelector('#gridZoom .zoom-card');
      const top = f.getBoundingClientRect().top + card.getBoundingClientRect().top, h = card.offsetHeight;
      return { top: Math.round(top), bottom: Math.round(top + h), height: innerHeight };
    });
    await lab.$eval('#gridZoomAdd', (b) => b.click());  // (puppeteer finds no point to click in the frame as tall as its rows)
    await page.waitForSelector('#ask:not([hidden])');
    await page.$eval('#ask-input', (i) => { i.value = '시험 조합'; });
    await page.click('#ask-ok');
    await lab.waitForFunction(() => /세트에 추가했습니다|저장 못 함/.test(document.getElementById('gridZoomSetNote').textContent), { timeout: 15000 });
    const addSet = { zoomOnScreen, note: await lab.$eval('#gridZoomSetNote', (e) => e.textContent),
                     set: await page.evaluate(() => { const s = sets.find((x) => x.name === '시험 조합');
                       return s && { top: s.selection.top, setup: s.selection.setup ?? null }; }) };
    process.stdout.write(JSON.stringify({ modes, tabs, notes, menus, again,
                                          rig: { tab, frame, sizes, motionV2, itemsV2, labV2, addSet }, errors }));
  } finally {
    await browser.close();
  }
})();
