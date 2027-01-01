// The effects of a motion made by words (motion_effects.py) on the page: still at both ends, the same each time, moved with the
// bone they are on, a line drawn by its share, in the 연출안 as pictures. A drawing alive and a stream (불길 · 불티):
// the root held, the tips moving, the bits coming and going; their dials, mended by the look, not to be sent out yet. usage: node tests/viewer_effects.js <page url ?view=motions>
const puppeteer = require('../tools/node_modules/puppeteer-core');

(async () => {
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const page = await browser.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(String(e.message || e)));
    await page.goto(process.argv[2], { waitUntil: 'networkidle0' });
    const out = await page.evaluate(async () => {
      const shapes = (width) => [{ d: 'M150 60L50 60', color: '#DCEBF7', width }];
      const scatter = { count: 40, x: 100, y: 60, left: -5, right: 205, top: -20, bottom: 150, start: 8, over: 8, gone: 58, rise: 14, fall: 2, drift: 0, flutter: 5, spin: 9, small: 0.8, large: 1.2, front: 0.4 };
      const effects = [
        { name: 'wind', kind: 'draw', layer: 'front', on: 'stage', shapes: shapes(4), pivot: [100, 60], tracks: { to: [[0, 0], [10, 0], [30, 1], [60, 1]] } },
        { name: 'cloud', kind: 'draw', layer: 'back', on: 'head', shapes: [{ d: 'M60 10L140 10L140 30Z', color: '#8E99A8', width: 0 }], pivot: [100, 20], tracks: {} },
        { name: 'bits', kind: 'scatter', layer: 'back', on: 'stage', shapes: [{ d: 'M-3 -2L3 -2L3 2L-3 2Z', color: '#FF4D6D', width: 0 }], scatter }];
      const made = { label: '', frames: 60, face: '', over: '', tracks: { head: [[0, 0], [30, 8], [60, 0]] } }, bare = madeMotion(made), m = madeMotion({ ...made, effects });
      const box = document.body.appendChild(document.createElement('div'));
      const seen = (f) => { box.innerHTML = `<svg>${rigSvg(motionAt(m, f))}</svg>`; return [...box.querySelectorAll('[data-v2^="effect-"]')].filter((g) => Number(g.getAttribute('opacity')) > 0.002); };
      const line = (f) => (seen(f).find((g) => g.dataset.v2 === 'effect-wind')?.firstChild.getAttribute('d').match(/-?[\d.]+/g) || []).map(Number);
      const bitsOn = (layer) => { box.innerHTML = `<svg>${effectsSvg({ effects: { list: [effects[2]], f: 30, n: 60 } }, worlds(down), layer)}</svg>`; return [...box.querySelectorAll('g')].map((g) => { const [x, y] = g.getAttribute('transform').match(/-?[\d.]+/g).map(Number); return { x, y, front: layer === 'front' }; }); };
      const bits = [...bitsOn('back'), ...bitsOn('front')], res = {};
      res.ends = [0, 60].map((f) => seen(f).length); res.mid = seen(30).length;
      res.same = rigSvg(motionAt(m, 33)) === rigSvg(motionAt(m, 33));
      res.line = [line(20), line(40)].map((v) => [v[0], Math.round(Math.min(...v.filter((_, i) => i % 2 === 0)))]);
      res.wide = [Math.min(...bits.map((b) => b.x)) < 25, Math.max(...bits.map((b) => b.x)) > 175, new Set(bits.map((b) => Math.floor(b.y / 30))).size >= 5];
      res.beside = bits.filter((b) => b.front && b.x > 60 && b.x < 140).length;
      res.cloud = seen(30).find((g) => g.dataset.v2 === 'effect-cloud').parentNode.getAttribute('transform') !== seen(10).find((g) => g.dataset.v2 === 'effect-cloud').parentNode.getAttribute('transform');
      res.bodyOnly = !rigSvg(motionAt(bare, 30)).includes('effect-');
      res.told = channelsOf(m).effects.length; res.parts = partsOf({ tracks: { wind: [] }, effects });
      const flame = { name: 'flame', label: '불길', kind: 'draw', layer: 'back', on: 'stage', shapes: [{ d: 'M80 60L100 0L120 60Z', color: '#F4511E', width: 0 }], pivot: [100, 60], tracks: { scaleY: [[0, 0], [10, 1], [60, 1]] }, bend: { dir: 0, sway: 10, length: 60, speed: 1.5, lick: 0.5 } };
      const embers = { name: 'embers', kind: 'stream', layer: 'front', on: 'stage', shapes: [{ d: 'M-2 -2L2 -2L2 2Z', color: '#FFB300', width: 0 }], stream: { x: 100, y: 40, width: 20, dir: 0, spread: 20, fast: 3, pull: 0, drag: 0, rate: 30, puffs: 0, life: 20, born: 1, grown: 0.5, wobble: 0, aim: 1, start: 6, stop: 30 } };
      const alive = madeMotion({ ...made, effects: [flame, embers] }), at = (f, name) => { box.innerHTML = `<svg>${rigSvg(motionAt(alive, f))}</svg>`; return [...box.querySelectorAll(`[data-v2^="effect-${name}"]`)]; };
      const pts = (f) => at(f, 'flame')[0].firstChild.getAttribute('d').slice(1, -1).split('L').map((p) => p.split(' ').map(Number)), [p1, p2] = [pts(20), pts(30)], tip = (p) => p.reduce((a, b) => (b[1] < a[1] ? b : a));
      res.root = JSON.stringify(p1[0]) === JSON.stringify([80, 60]) && JSON.stringify(p2[0]) === JSON.stringify([80, 60]); res.tip = Math.hypot(tip(p1)[0] - tip(p2)[0], tip(p1)[1] - tip(p2)[1]) > 2;
      res.stream = [5, 20, 58].map((f) => at(f, 'embers').length);
      res.ahead = [m, alive, madeMotion({ ...made, fits: { skirt: { tracks: {}, over: '', behind: '', about: '', cannot: '' } }, effects: [flame] })].map(fxAhead); res.marked = rigSvg(motionAt(alive, 20)).includes('data-ahead') && !rigSvg(motionAt(m, 20)).includes('data-ahead');
      // for the engine: too many pieces are said; a bit whose way turns past the bottom goes on turning, not all the way back
      try { fxLayers({ frames: 60, effects: Array.from({ length: 5 }, (_, i) => ({ ...embers, name: 'e_' + i, stream: { ...embers.stream, life: 30, rate: 60 }, shapes: Array(6).fill(embers.shapes[0]) })) }); } catch (e) { res.fxMany = e.message; }
      res.fxTurn = Math.max(...fxLayers({ frames: 60, effects: [{ ...embers, stream: { ...embers.stream, dir: 180, spread: 60, wobble: 0 } }] })[0].layer.shapes.flatMap((s) => { let on = false; return s.k.map((k) => { const d = k && on ? Math.abs(k[4]) / 10 : 0; on = !!k; return d; }); }));
      // where they lie: 추천 as told, all of a scatter where it is put, more places than two said
      const four = ['back', 'body', 'face', 'front'].map((layer, i) => ({ ...flame, name: 'p' + 'abcd'[i], layer })), svg = rigSvg(motionAt(madeMotion({ ...made, effects: four }), 30));
      res.order = ['pa', 'pb', 'pc', 'pd'].map((n) => svg.split(`"effect-${n}"`).length - 1).concat(['pa', 'pb', 'pc', 'pd'].map((n) => svg.indexOf(`"effect-${n}"`)).every((x, i, l) => !i || x > l[i - 1]));
      const set = (place) => tuned([effects[2]], { '효과 1': { place } });
      res.places = [placesOf([effects[2]]), ...['back', 'face', 'front'].map((p) => placesOf(set(p)))];
      try { fxLayers({ frames: 60, effects: four }); } catch (e) { res.spread = e.message; }
      const t = tuned([flame, embers, effects[1]], { 불길: { size: 150, force: 200, fast: 50 }, '효과 2': { off: true }, '효과 3': { size: 120 } });
      res.tuned = [t.map((e) => e.name), t[0].tracks.scaleX, t[0].tracks.scaleY[1], t[0].bend.sway, t[0].bend.lick, t[0].bend.speed, t[1].tracks.scale];
      box.remove(); res.frames = Array.from({ length: 61 }, (_, f) => rigSvg(motionAt(m, f)));
      return res;
    });
    // what a shaking head leaves behind is where the head was, with a face of the studio's own too; a ring drawn on ends as round as it is, in the app too
    out.left = await page.evaluate(() => { const ring = 'M30 236C30 227 61 221 100 221C139 221 170 227 170 236C170 245 139 251 100 251C61 251 30 245 30 236Z';
      const m = madeMotion({ name: 'x', label: 'x', frames: 96, face: 'angry', over: '', tracks: { head: [[0, 0], [20, 12], [40, -12], [60, 0]] }, effects: [{ name: 'ring', kind: 'draw', layer: 'back', on: 'stage', lit: true, shapes: [{ d: ring, color: '#3366FF', width: 3 }], pivot: [100, 236], tracks: { to: [[0, 0], [30, 1], [60, 1]] } }] });
      const at = (s) => apply(goesWith('head', s, worlds(s, true)), [46, 60]), a = at(motionAt(m, 20)), b = at(motionAt(m, 44).effects.ago(24));
      const s = fxLayers(m)[0].layer.shapes[0], sum = []; s.k.slice(0, 39).forEach((k) => k && k.forEach((v, i) => { sum[i] = (sum[i] || 0) + v; }));  // (frame 38: all of it)
      const pts = []; for (let i = 6; i < sum.length; i += 6) pts.push([sum[i] / 10 + 100, sum[i + 1] / 10 + 236]);
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path'); path.setAttribute('d', ring);
      const off = Array.from({ length: 101 }, (_, i) => path.getPointAtLength(path.getTotalLength() * i / 100)).map(({ x, y }) => Math.min(...pts.slice(1).map((q, i) => { const p = pts[i], dx = q[0] - p[0], dy = q[1] - p[1], u = clampV(((x - p[0]) * dx + (y - p[1]) * dy) / ((dx * dx + dy * dy) || 1), 0, 1); return Math.hypot(x - p[0] - u * dx, y - p[1] - u * dy); })));
      return [Math.hypot(a[0] - b[0], a[1] - b[1]) < 0.01, Math.max(...off) < 0.3]; });
    // the 연출안: its 효과 asked, shown moving close up, the same place in all and picked (the fake connection's)
    await page.evaluate(() => { $('btnNewMotion').click(); $('makeRequest').value = '색종이 뿌려 줘'; $('btnPlan').click(); });
    const looks = () => page.waitForFunction(() => document.querySelectorAll('#planCard [data-effects] svg').length === 2 && [...document.querySelectorAll('#planCard [data-effects]')].every((e) => e.querySelector('g path')), { timeout: 20000 });
    await looks();
    out.looks = await page.evaluate(async () => { const all = [...document.querySelectorAll('#planCard [data-effects] svg')], one = all[0].innerHTML; for (let i = 0; i < 50 && all[0].innerHTML === one; i++) await new Promise((ok) => setTimeout(ok, 100)); return [new Set(all.map((s) => s.getAttribute('viewBox'))).size, all[0].innerHTML !== one]; });
    await page.evaluate(() => document.querySelectorAll('#planCard .effect-pic')[1].click());
    await looks();
    out.tried = await page.evaluate(() => [picked, MOTIONS.draft.effects[0].shapes[0].color, !!MOTIONS.draft.effectsOver]);
    out.picked = await page.evaluate(() => document.querySelectorAll('#planCard .effect-pic')[1].getAttribute('aria-pressed'));
    await page.evaluate(() => document.querySelector('#planCard [data-do="make"]').click());
    await page.waitForFunction(() => made?.versions.length === 1, { timeout: 20000 });
    out.made = await page.evaluate(() => MOTIONS.draft.effects.map((e) => [e.name, e.shapes[0].color]));
    // saved, and there after the page is opened again
    await page.evaluate(() => { $('madeName').value = '색종이'; $('btnMadeSaveNew').click(); });
    await page.waitForFunction(() => picked?.startsWith('m2_'), { timeout: 20000 });
    await page.reload({ waitUntil: 'networkidle0' });
    await page.waitForFunction(() => Object.keys(MOTIONS).some((k) => k.startsWith('m2_')), { timeout: 20000 });
    out.saved = await page.evaluate(() => { const m = MOTIONS[Object.keys(MOTIONS).find((k) => k.startsWith('m2_'))]; return [m.effects.map((e) => [e.name, e.shapes[0].color]), rigSvg(motionAt(m, 30)).includes('effect-bits')]; });
    // a fire: made as picked, its dials (kept, played and saved as they stand), mended by its look into the next 시안
    await page.evaluate(() => { $('btnNewMotion').click(); $('makeRequest').value = '불길'; $('btnPlan').click(); });
    await looks();
    await page.evaluate(() => document.querySelector('#planCard [data-do="make"]').click());
    await page.waitForFunction(() => made?.versions.length === 1 && !going, { timeout: 20000 });
    out.dials = await page.evaluate(() => { const rows = () => [...document.querySelectorAll('[data-fx]')], turn = (i, k, v) => { const r = rows()[i].querySelector(`[data-dial="${k}"]`); r.value = v; r.dispatchEvent(new Event('input')); r.dispatchEvent(new Event('change')); };
      const res = { names: rows().map((r) => [r.dataset.fx, r.querySelectorAll('[data-dial]').length]) }; turn(0, 'size', 150); rows()[1].querySelector('[data-fx-off]').click();
      const at = rows()[0].querySelector('[data-place]'); res.place = [at.options[0].text, at.value]; at.value = 'body'; at.dispatchEvent(new Event('change')); res.place.push(MOTIONS.draft.effects[0].layer);
      const pick = (q, v) => { const s = rows()[0].querySelector(`[data-${q}]`); s.value = v; s.dispatchEvent(new Event('change')); }, first = () => MOTIONS.draft.effects[0], drawn = () => rigSvg(motionAt(MOTIONS.draft, 30)).includes('mix-blend-mode:plus-lighter');
      res.fixed = [rows()[0].querySelector('[data-on]').options[0].text]; pick('on', 'handR'); pick('lit', '1'); res.fixed.push([first().on, first().pivot, first().lit, drawn()]); pick('on', ''); pick('lit', ''); res.fixed.push([first().on, !first().lit && !drawn()]);
      return { ...res, playing: MOTIONS.draft.effects.map((e) => [e.name, e.tracks.scaleY[1][1]]), whole: made.versions[0].motion.effects.length, off: rows()[1].classList.contains('off'), kept: JSON.parse(workTexts.get(made.id)).versions[0].fx, blocked: $('btnExport').disabled }; });
    out.seenBefore = await page.evaluate(() => document.querySelectorAll('.polish.seen').length);
    await page.evaluate(() => { const was = window.fetch; window.fetch = (u, o) => { if (String(u).endsWith('/create')) window.sent = JSON.parse(o.body); return was(u, o); }; $('makeRequest').value = '쓰던 글'; document.querySelector('[data-do="polish"]').click(); });
    await page.waitForFunction(() => made?.versions.length === 2 && !going, { timeout: 20000 });
    out.polished = await page.evaluate(async () => { const i = new Image(); i.src = `data:${sent.drawn.mediaType};base64,${sent.drawn.data}`; await i.decode();
      return { asked: sent.request, size: [i.width, i.height], sent: sent.previous.effects.map((e) => e.name), from: made.versions[1].from, request: made.versions[1].request, seen: document.querySelectorAll('.polish.seen li').length, box: $('makeRequest').value, live: liveOf(made).length }; });
    out.work = await page.evaluate(() => JSON.parse(workTexts.get(made.id)));
    await page.evaluate(() => { document.querySelector('#makeHistory .ver').click(); $('madeName').value = '불길'; $('btnMadeSave').click(); });
    await page.waitForFunction(() => picked?.startsWith('m2_') && kept2[picked].label === '불길', { timeout: 20000 });
    out.fireSaved = await page.evaluate(() => [picked, kept2[picked].effects.map((e) => [e.name, e.tracks.scaleY[1][1]]), $('btnMadeRelease').disabled, $('btnExport').disabled, $('btnExportPick').disabled]);
    // what the Lottie cannot hold goes in a GIF
    await page.evaluate(() => $('btnExportGif').click());
    await page.waitForFunction(() => /\.gif|^내보내지/.test($('exportNote').textContent), { timeout: 60000 });
    out.gif = await page.evaluate(() => $('exportNote').querySelector('.filelink')?.textContent || $('exportNote').textContent);
    process.stdout.write(JSON.stringify({ errors, ...out }));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
