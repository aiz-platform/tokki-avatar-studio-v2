// Open the studio's 리깅 tab and put a pose together by hand: drag the gaze joystick, pick shapes, turn on a mark
// and a posture, then play it. Each step waits for the pose it asked for and times it.
// usage: node tests/viewer_rig.js <viewer url> <selection json> [screenshot dir]
const puppeteer = require('../tools/node_modules/puppeteer-core');
const openTab = require('./open_tab');

(async () => {
  const [url, selection, shots] = process.argv.slice(2);
  const hash = Buffer.from(selection).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const browser = await puppeteer.launch({
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  const steps = [];
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1280, height: 900 });
    await page.goto(`${url}#s=${hash}`, { waitUntil: 'networkidle0' });
    const ready = () => page.evaluate(() => window.studioRigReady || 0);
    // the selections the rig's engine was prepared with (api/rig/package), the newest last
    const packages = [];
    page.on('request', (r) => { if (r.url().includes('api/rig/package')) packages.push(JSON.parse(r.postData()).selection); });
    // a step: do it, then wait until a pose newer than the one before is shown
    const step = async (name, act, { play = false } = {}) => {
      const before = await ready(), t0 = Date.now();
      await act();
      await page.waitForFunction((n) => (window.studioRigReady || 0) > n, { timeout: 600000 }, before);
      if (play) await new Promise((r) => setTimeout(r, 900));  // into the pose
      const status = await page.$eval('#rig-status', (e) => e.textContent);
      const summary = await page.$$eval('#rig-summary span', (s) => s.map((x) => x.textContent.replace('×', '').trim()));
      steps.push({ name, ms: Date.now() - t0, status, summary });
      if (shots) await page.screenshot({ path: `${shots}/rig_${steps.length}_${name}.png` });
    };
    await step('open', () => openTab(page, 'rig'));
    // the menu in groups: 팔·손 first, the face's tabs folded under 얼굴 till it is opened
    const menu = await page.evaluate(() => ({
      groups: [...document.querySelectorAll('#rig-nav .rig-nav-group')].map((g) => g.textContent),
      pressed: document.querySelector('#rig-nav button[aria-pressed="true"]').dataset.tab,
      faceHidden: [...document.querySelectorAll('#rig-nav .rig-nav-sub')].every((b) => b.hidden),
      // the top line: 아바타 [..] 포즈 재생 · 초기화, one height
      labels: [...document.querySelectorAll('.rig-target .rig-target-label')].map((l) => l.textContent),
      heights: ['#rig-target', '#btn-rig-play', '#btn-rig-reset'].map((s) => Math.round(document.querySelector(s).getBoundingClientRect().height)) }));
    await page.click('#rig-nav .rig-nav-fold');
    await page.click('#rig-nav button[data-tab="look"]');
    // the gaze joystick dragged up and to the right, in small moves as a hand would
    await step('gaze', async () => {
      const pad = await page.$('#joy-look');
      const b = await pad.boundingBox();
      const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
      await page.mouse.move(cx, cy);
      await page.mouse.down();
      for (let i = 1; i <= 10; i++) await page.mouse.move(cx + 6 * i, cy - 5 * i);
      await page.mouse.up();
    });
    // live: a slow drag (20 moves, 60 ms apart, as a hand moves) shows the pose changing while it moves, not only
    // once it is let go
    const live = await (async () => {
      const pad = await page.$('#joy-head');
      const b = await pad.boundingBox();
      const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
      const before = await ready();
      await page.mouse.move(cx, cy);
      await page.mouse.down();
      for (let i = 1; i <= 20; i++) {
        await page.mouse.move(cx - 3 * i, cy + 2 * i);
        await new Promise((r) => setTimeout(r, 60));
      }
      const during = (await ready()) - before;
      await page.mouse.up();
      await new Promise((r) => setTimeout(r, 400));
      return { during, after: (await ready()) - before };
    })();
    const tabs = await page.$$eval('#rig-nav button', (bs) => bs.map((b) => b.dataset.tab));
    const limits = await page.$$eval('#rig-limits li', (ls) => ls.map((l) => l.textContent));
    await step('eyes', async () => {
      await page.click('#rig-nav button[data-tab="eyes"]');
      await page.click('#rig-pane [data-tile="eyes:5"]');  // 일자
    });
    // 하트 눈 on: 나선 눈 (the pupils' place too) cannot be turned on with it; off again, it can
    await step('heart_eyes', () => page.click('#rig-pane [data-tile="heart_eyes"]'));
    const spiral = () => page.$eval('#rig-pane [data-tile="spiral_eyes"]', (b) => ({ disabled: b.disabled, title: b.title }));
    const exclusive = { on: await spiral() };
    await step('heart_eyes_off', () => page.click('#rig-pane [data-tile="heart_eyes"]'));
    exclusive.off = await spiral();
    await step('mouth', async () => {
      await page.click('#rig-nav button[data-tab="mouth"]');
      await page.click('#rig-pane [data-tile="mouth:5"]');  // 일자
    });
    await step('bulb', async () => {
      await page.click('#rig-nav button[data-tab="fx"]');
      await page.click('#rig-pane [data-tile="bulb"]');
    }, { play: true });
    // 볼 올림 moves only a 볼 꾸미기 (facedeco): without one its slider is off, and says why
    const cheeks = await page.$eval('#rig-pane [data-slider="cheek_raise"]',
      (el) => ({ disabled: el.querySelector('input').disabled, title: el.title }));
    const slide = (name, v) => page.$eval(`#rig-pane [data-slider="${name}"] input[type=range]`, (i, v) => {
      i.value = String(v); i.dispatchEvent(new Event('input')); i.dispatchEvent(new Event('change'));
    }, v);
    await step('arms', async () => {
      await page.click('#rig-nav button[data-tab="arms"]');
      await slide('arm_R_fore', 140);  // (no posture tiles: the elbow by its angle)
      await page.click('#rig-pane [data-tile="heart"]');
    });
    // 각도 룰 (a preview): the right elbow folding 100° at most, the arm set at 140° comes to 100°; back to the rules now
    await page.click('#rig-nav button[data-tab="rules"]');
    await step('rules', () => slide('rule:foldR', 100));
    const ruled = await page.evaluate(() => ({ warn: document.querySelector('#rig-pane .warn').textContent,
      reset: !document.querySelector('#btn-rig-rules-reset').disabled,
      save: !!document.querySelector('#btn-rig-rules-save') && !document.querySelector('#btn-rig-rules-save').disabled }));
    await page.click('#rig-nav button[data-tab="arms"]');
    ruled.armMax = await page.$eval('#rig-pane [data-slider="arm_R_fore"] input[type=range]', (i) => i.max);
    await page.click('#rig-nav button[data-tab="rules"]');
    await page.click('#btn-rig-rules-reset');
    await page.click('#rig-nav button[data-tab="arms"]');
    ruled.armMaxBack = await page.$eval('#rig-pane [data-slider="arm_R_fore"] input[type=range]', (i) => i.max);
    // an angle typed: kept within the slider's ends; a blank puts back what it was
    ruled.typed = [];
    for (const v of ['999', '', '140']) {
      await page.$eval('#rig-pane [data-slider="arm_R_fore"] input[type=number]', (i, v) => { i.value = v; i.dispatchEvent(new Event('change')); }, v);
      await new Promise((ok) => setTimeout(ok, 50));  // (the pane is drawn again just after)
      ruled.typed.push(await page.$$eval('#rig-pane [data-slider="arm_R_fore"] input', (is) => is.map((i) => i.value).join()));
    }
    await page.click('#rig-nav button[data-tab="outfit"]');
    menu.outfit = await page.$eval('#rig-pane', (e) => e.textContent);
    menu.worn = await page.evaluate(() => (window.studioRigEngine.pkg.worn || []).map((w) => `${w.slot}/${w.item}`));
    menu.rows = await page.$$eval('#rig-pane [data-worn]', (rs) => rs.map((r) => r.dataset.worn));
    // 반영하기: nothing to do, no strip. It counts the pieces made and out of date only (one made with an older motion: its
    // hash put back here; a motion never made is the motion tab's), and the 리깅 테스트's page. One press makes all of it: a
    // job for each list of motions (the jobs, the check and the build stood in for here), then the page; what is left is said
    menu.reflect = await page.evaluate(async () => {
      const at = () => ({ shown: !document.getElementById('rig-reflect').hidden, text: document.getElementById('rig-reflect-text').textContent,
        about: document.getElementById('rig-reflect').title, button: !document.getElementById('btn-rig-reflect').hidden && !document.getElementById('btn-rig-reflect').disabled });
      const until = async (done) => { for (let k = 0; k < 100 && !done(); k++) await new Promise((r) => setTimeout(r, 50)); };
      const press = async () => { document.getElementById('btn-rig-reflect').click(); await until(() => !rigReflectRun); await until(() => !at().text.includes('중…')); return at(); };
      await renderRigReflect();
      const out = { fresh: at() }, realJob = window.startJob, realFetch = window.fetchJson;
      const made = Object.entries(manifest.items).filter(([k, x]) => !k.startsWith('base/') && (x.ready || []).length >= 2).slice(0, 2);
      const old = made.map(([key, e], i) => { const name = e.ready[i], ready = e.ready; e.ready = ready.filter((n) => n !== name); return { key, name, back: () => { e.ready = ready; } }; });
      out.old = old.map(({ key, name }) => [[key], [name]]);
      let stale = ['hips.json'], fails = true, fixes = false;
      const jobs = [];
      window.startJob = async (job) => {
        jobs.push([job.items.map((i) => i.join('/')), job.motions, rigReflectRun, at().button]);
        if (fixes) old.forEach((o) => o.back());
      };
      window.fetchJson = async (url, opts) => {
        if (url === 'api/rig/reflect') return { engine: { checked: true, changed: ['x.py'] }, rigTest: { stale } };
        if (url !== 'api/rig-test/build') return realFetch(url, opts);
        out.pageStep = rigReflectRun;
        if (fails) throw new Error('고장');
        return { stale: (stale = []) };
      };
      await renderRigReflect(); out.stale = at();
      window.AVATAR_APP = true; document.getElementById('rig-reflect').hidden = true;  // (the app: never shown)
      await renderRigReflect(); out.app = at().shown; window.AVATAR_APP = false;
      out.failed = await press(); out.jobs = jobs.splice(0);
      fixes = true; fails = false;
      await press(); out.done = at().shown;
      window.startJob = async () => '서버가 거절함'; made[0][1].ready = made[0][1].ready.slice(1);
      await renderRigReflect(); out.refused = (await press()).text;
      old[0].back(); window.startJob = realJob; window.fetchJson = realFetch;
      rigReflectFailed = ''; await renderRigReflect(); out.after = at().shown;
      return out;
    });
    // 아바타 기본 의상: the engine prepared again with 편집's clothes off; off again, as 편집 has them
    const outfit = (sel) => ({ top: sel.top, bottom: sel.bottom, setup: sel.setup, shoes: sel.shoes, socks: sel.socks, hair: sel.hair });
    const bare = { before: outfit(packages[packages.length - 1]) };
    await step('bare', () => page.click('#rig-target button[data-target="bare"]'));
    bare.on = outfit(packages[packages.length - 1]);
    await step('dressed', () => page.click('#rig-target button[data-target="edit"]'));
    bare.off = outfit(packages[packages.length - 1]);
    await step('play', () => page.click('#btn-rig-play'), { play: true });
    await step('reset', () => page.click('#btn-rig-reset'));
    // the preview's ▶ with the engine's held pose (nothing to play): the pose in and out, as 재생
    await step('previewPlay', () => page.click('#btn-play'), { play: true });
    // 모션: the motion tab's motions in its kinds, one played whole and again at another size; picked again, none
    await page.click('#rig-nav button[data-tab="body"]');
    menu.motions = await page.evaluate(() => ({
      groups: [...document.querySelectorAll('#rig-pane .rig-motion-group')].map((g) => g.textContent),
      tiles: [...document.querySelectorAll('#rig-pane [data-tile^="motion:"]')].map((b) => b.dataset.tile.slice(7)),
      sizeOff: document.querySelector('#rig-pane [data-slider="motion_size"] input').disabled,
      label: document.querySelector('#rig-nav button[data-tab="body"]').textContent }));
    let sent = null;
    page.on('request', (r) => { if (r.url().endsWith('/api/rig') && r.method() === 'POST') sent = JSON.parse(r.postData()); });
    await step('motion', () => page.click('#rig-pane [data-tile="motion:nod"]'), { play: true });
    menu.motionSent = sent;
    menu.sizeOn = !(await page.$eval('#rig-pane [data-slider="motion_size"] input', (i) => i.disabled));
    await step('motionSized', () => page.$eval('#rig-pane [data-slider="motion_size"] input', (i) => {
      i.value = '1.5'; i.dispatchEvent(new Event('input')); i.dispatchEvent(new Event('change')); }), { play: true });
    menu.sizedSent = sent;
    await page.click('#rig-pane [data-tile="motion:nod"]');
    menu.after = await page.evaluate(() => document.querySelectorAll('#rig-pane [data-tile^="motion:"][aria-pressed="true"]').length);
    await page.click('#btn-player-more');  // the player's settings opened under it
    if (shots) await page.screenshot({ path: `${shots}/rig_settings.png` });
    await page.click('#btn-player-more');
    const engine = await page.evaluate(() => {
      const e = window.studioRigEngine;
      return e ? { frames: e.frames || 0, drawMs: e.drawMs || 0 } : null;
    });
    process.stdout.write(JSON.stringify({ steps, live, tabs, menu, bare, engine, exclusive, cheeks, limits, ruled }));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
