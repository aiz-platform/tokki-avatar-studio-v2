// The page's part of worn_reference.py: told.json's cases worn on the 리깅 테스트 page, each motion's body (motionData) and
// the picked frames of the whole avatar, on the studio's canvas. usage: node engine/fixtures/worn_reference.js <folder> [whole: no pages.jsonl]
const fs = require('fs'), http = require('http'), path = require('path');
const puppeteer = require('../../tools/node_modules/puppeteer-core');
(async () => {
  const folder = process.argv[2], told = JSON.parse(fs.readFileSync(path.join(folder, 'told.json'), 'utf8'));
  const html = fs.readFileSync(path.join(__dirname, '../../catalog/rig_test/index.html'));
  // (a page opened as a file draws no avatar of 편집's)
  const server = http.createServer((q, r) => { if (q.url === '/') r.setHeader('Content-Type', 'text/html; charset=utf-8').end(html); else r.writeHead(404).end('{}'); });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  const browser = await puppeteer.launch(require('../../tools/chrome_path'));
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 545, height: 763 });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.evaluate((made) => { for (const r of made) MOTIONS[r.name] = { ...madeMotion(r), group: 'made' }; }, JSON.parse(fs.readFileSync(path.join(folder, 'made.json'), 'utf8')));
    for (const [name, c] of Object.entries(told)) {
      const made = await page.evaluate((c) => {
        wear(typeof c.outfit === 'string' ? setupWorn(c.outfit) : c.outfit);
        sampleOn = false; editSelection = c.selection;
        avatarAsk = new Map(Object.entries(c.avatars).map(([m, got]) => [m === 'idle' ? m : faceOf(MOTIONS[m]), Object.assign(Promise.resolve(), { got })]));
        const body = { motions: {} }, shots = {}, back = inv(STUDIO_FACE.xform).join(' ');
        for (const m of c.motions) {
          if (c.baked) { const d = motionData(m); body.xform = d.xform; Object.assign(body.motions, d.motions); }
          motionFrames(MOTIONS[m]).forEach((s, f) => { if (c.frames[m].includes(f)) shots[`${m}__${f}`] = `<svg xmlns="http://www.w3.org/2000/svg" width="545" height="763"><g transform="matrix(${back})">${s.replace(MARKUP['-'], '')}</g></svg>`; });
        }
        return { body, shots };
      }, c);
      if (c.baked) fs.writeFileSync(path.join(folder, `${name}.told.json`), JSON.stringify(made.body));
      const one = await browser.newPage();
      await one.setViewport({ width: 545, height: 763 });
      for (const [shot, svg] of Object.entries(made.shots)) {
        await one.setContent(`<body style="margin:0;background:transparent">${svg}`);
        await one.screenshot({ path: path.join(folder, `${name}__${shot}.png`), omitBackground: true });
      }
      await one.close();
    }
    if (process.argv[3] === 'whole') return;
    // pages.jsonl: every item, among others, in a motion or two: {items, motion, frame, svg, at}
    const count = await page.evaluate((made) => {
      sampleOn = true; editSelection = null; bodyOnly = true;
      const of = (o, k) => o.filter((id) => id.startsWith(k) && !id.includes('#')), ids = PARTS_V2.map((it) => it.id);
      const T = of(ids, 'top/top'), B = of(ids, 'bottom/bottom'), S = of(Object.keys(SHOES_V2), 'shoes/shoes'), K = of(Object.keys(SOCKS_V2), 'socks/socks');
      const n = Math.max(T.length, B.length, S.length, K.length);
      const list = [...of(ids, 'top/setup').map((id) => [[id.slice(4)], setupWorn(id.slice(4))]), ...Object.keys(SPITEMS_V2).map((id) => [[id], id]),
        ...Array.from({ length: 2 * n }, (_, i) => {  // (once with shoes, once with socks, now and then with both)
          const w = { top: T[i % T.length], bottom: B[(i * 3 + 1) % B.length], shoes: i < n || i % 3 === 0 ? S[i % S.length] : 'none', socks: i >= n ? K[i % K.length] : '' };
          return [Object.values(w).filter((v) => v && v !== 'none'), w]; })];
      const names = Object.keys(MOTIONS).filter((k) => MOTIONS[k].tracks && MOTIONS[k].group !== 'made'), put = (...ms) => ms.reduce(mul), X = STUDIO_FACE.xform;
      const drawn = (items, w, motion, frame) => {
        if (typeof w === 'string') { wear({ top: '', bottom: '', shoes: '', socks: '' }); $('outfitSetup').value = w; } else { $('outfitSetup').value = ''; wear(w); }
        const st = motionAt(MOTIONS[motion], frame), W = worlds(ruled(st), true), fc = st.face;
        if (special()?.loop) {  // (the head in a bowl that stays where it is goes 6 px up and 9 down at most: draw.rs)
          const at = (m) => apply(m, [100, RIG.pivots.head[1]])[1], dy = at(W.head) - at(worlds(down, true).head), most = dy < 0 ? 6 : 9;
          W.head = mul(tr(0, most * Math.tanh(dy / most) - dy), W.head);
        }
        return { items, motion, frame, svg: rigSvg(st), at: [put(W.head, tr((fc?.turn || 0) * FACE_K.headPx, (fc?.pitch || 0) * FACE_K.headPx), X), put(W.head, studioTurn(fc), X), put(W.torso, X)] };
      };
      window.pages = list.flatMap(([items, w], i) => [0, 1].map((k) => () => {
        const motion = names[(i * 2 + k) % names.length];
        return drawn(items, w, motion, Math.round(motionEnd(MOTIONS[motion]) * (0.15 + 0.7 * ((i * 7 + k * 3) % 11) / 11)));
      }));
      // (and every bottom over the sample's shoes, a knee up and the legs drawn in another order: the shoe stays over the leg)
      for (const bottom of B) for (const [motion, frame] of [['march', 6], ['march', 30], ['surprise', 26], ['dance_combo', 27], ['dance_combo', 70]]) pages.push(() => drawn([bottom], { top: '', bottom, shoes: '', socks: '' }, motion, frame));
      // (and a long one-piece with its body down past KNEE_LIFT: no lifted leg under it)
      for (const id of ['setup016', 'setup033', 'setup062']) for (const [motion, frame] of [['squat', 22], ['lunge', 20], ['dance_combo', 27]]) pages.push(() => drawn([id], setupWorn(id), motion, frame));
      // (a stripe's end, a buckle and a bone by the hem, a short top's hem, a wide sleeve a little bent, a long one's march)
      for (const [w, motion, frame] of [['setup045', 'wave', 2], ['setup002', 'hop', 30], ['setup054', 'hop', 8], ['setup002', 'surprise', 26], ['setup018', 'disco', 16], ['setup060', 'dance_combo', 2], ['setup033', 'hi_step', 76], ['setup043', 'stomp', 36], ['setup060', 'clap', 3], ['setup033', 'march', 4], ['setup062', 'march', 9]]) pages.push(() => drawn([w], setupWorn(w), motion, frame));
      for (const n of ['019', '033']) pages.push(() => drawn(['top/top' + n, 'bottom/bottom' + n], { top: 'top/top' + n, bottom: 'bottom/bottom' + n, shoes: '', socks: '' }, 'hop', 13));
      // (a side line of the drawing's own, the upper arm's edge drawn on from where the arm covers it)
      for (const [n, motion, frame] of [['034', 'idle', 36], ['034', 'think', 50], ['034', 'sulk', 50], ['016', 'hop', 30], ['016', 'auto_celebrate', 6]]) pages.push(() => drawn(['top/top' + n], { top: 'top/top' + n, bottom: '', shoes: '', socks: '' }, motion, frame));
      // (a head going up and down in a bowl that stays, which goes round by itself: past its end too)
      for (const [motion, frame] of [['jump_squat', 27], ['jump_squat', 40], ['lunge', 20], ['auto_celebrate', 30]]) pages.push(() => drawn(['spitem004'], 'spitem004', motion, frame));
      // (a long one's forearms folded over the body, one line by each armpit)
      for (const id of ['setup017', 'setup034', 'setup059']) for (const [motion, frame] of [['auto_sulky', 20], ['auto_ponder', 13]]) pages.push(() => drawn([id], setupWorn(id), motion, frame));
      // (a designer's motion with a movement of its own for a skirt and for a robe: each in what is worn, trousers too)
      for (const r of made) MOTIONS[r.name] = { ...madeMotion(r), group: 'released' };
      for (const [items, w] of [[['bottom/bottom001'], { top: '', bottom: 'bottom/bottom001', shoes: '', socks: '' }], [['bottom/bottom014'], { top: '', bottom: 'bottom/bottom014', shoes: '', socks: '' }], [['setup016'], setupWorn('setup016')], [['spitem001'], 'spitem001']])
        for (const frame of [12, 24]) pages.push(() => drawn(items, w, made[0].name, frame));
      // (feet turned to the side: every shoe and sock, a sock in every other shoe, under every bottom; the sample's shoe; every one-piece outfit in its own)
      const feet = [...S.map((s, i) => [s, i % 2 ? '' : K[i % K.length]]), ...K.map((k) => ['none', k]), ['', '']];
      for (let i = 0; i < Math.max(feet.length, B.length) * 2; i++) {
        const [shoes, socks] = feet[i % feet.length], w = { top: 'top/top001', bottom: B[(i * 5) % B.length], shoes, socks };
        for (const frame of [6, 10, 16, 44]) pages.push(() => drawn(Object.values(w).filter((v) => v && v !== 'none'), w, made[1].name, frame));
      }
      for (const id of Object.keys(FEET_SIDE).filter((id) => id.startsWith('shoes/setup')).map((id) => id.slice(6))) for (const frame of [6, 16]) pages.push(() => drawn([id], setupWorn(id), made[1].name, frame));
      return pages.length;
    }, JSON.parse(fs.readFileSync(path.join(folder, 'made.json'), 'utf8')));
    const out = fs.openSync(path.join(folder, 'pages.jsonl'), 'w');
    for (let i = 0; i < count; i += 20) fs.writeSync(out, await page.evaluate((i) => pages.slice(i, i + 20).map((p) => JSON.stringify(p()) + '\n').join(''), i));
    fs.closeSync(out);
  } finally { await browser.close(); server.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
