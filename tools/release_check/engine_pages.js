// Every outfit x the release's motions as the page draws them, a frame each, for the engine's the_engine_draws_what_the_page_draws (release_check.py).
// usage: node engine_pages.js <out.jsonl> <names.json> <k> <of> (the k-th share) <seed>
const fs = require('fs'), http = require('http'), R = require('path').resolve(__dirname, '../..');
const puppeteer = require(R + '/tools/node_modules/puppeteer-core');
(async () => {
  const [out, names, k, of, seed = 0] = process.argv.slice(2), html = fs.readFileSync(R + '/catalog/rig_test/index.html');
  const server = http.createServer((q, r) => { if (q.url === '/') r.setHeader('Content-Type', 'text/html; charset=utf-8').end(html); else r.writeHead(404).end('{}'); });
  await new Promise((d) => server.listen(0, '127.0.0.1', d));
  const browser = await puppeteer.launch(require('../chrome_path'));
  try {
    const page = await browser.newPage(); await page.goto(`http://127.0.0.1:${server.address().port}/`);
    const count = await page.evaluate((names, k, of, seed) => {
      sampleOn = true; editSelection = null; bodyOnly = true;
      const pick = (o, p) => o.filter((id) => id.startsWith(p) && !id.includes('#')), ids = PARTS_V2.map((it) => it.id);
      const T = pick(ids, 'top/top'), B = pick(ids, 'bottom/bottom'), S = pick(Object.keys(SHOES_V2), 'shoes/shoes'), K = pick(Object.keys(SOCKS_V2), 'socks/socks'), put = (...ms) => ms.reduce(mul), X = STUDIO_FACE.xform;
      const drawn = (items, w, motion, frame) => {
        if (typeof w === 'string') { wear({ top: '', bottom: '', shoes: '', socks: '' }); $('outfitSetup').value = w; } else { $('outfitSetup').value = ''; wear(w); }
        const st = motionAt(MOTIONS[motion], frame), W = worlds(ruled(st), true), fc = st.face;
        if (special()?.loop) {  // (the head in a bowl that stays where it is goes 6 px up and 9 down at most: draw.rs)
          const at = (m) => apply(m, [100, RIG.pivots.head[1]])[1], dy = at(W.head) - at(worlds(down, true).head), most = dy < 0 ? 6 : 9;
          W.head = mul(tr(0, most * Math.tanh(dy / most) - dy), W.head);
        }
        return { items, motion, frame, svg: rigSvg(st), at: [put(W.head, tr((fc?.turn || 0) * FACE_K.headPx, (fc?.pitch || 0) * FACE_K.headPx), X), put(W.head, studioTurn(fc), X), put(W.torso, X)] };
      };
      window.pages = []; let n = 0;
      const add = (items, w, m, i) => { if (n++ % of === k) pages.push(() => drawn(items, w, names[m], Math.round(motionEnd(MOTIONS[names[m]]) * (0.06 + 0.88 * ((i * 7 + m * 3 + seed) % 13) / 12)))); };
      names.forEach((_, m) => {
        pick(ids, 'top/setup').forEach((id, i) => add([id.slice(4)], setupWorn(id.slice(4)), m, i));
        Object.keys(SPITEMS_V2).forEach((id, i) => add([id], id, m, i));
        for (let i = 0; i < Math.max(T.length, B.length) * 2; i++) {  // (another partner in every motion)
          const w = { top: T[i % T.length], bottom: B[(i * 3 + m * 7 + 1 + seed) % B.length], shoes: i % 2 ? S[(i + m + seed) % S.length] : 'none', socks: i % 2 === 0 || i % 3 === 0 ? K[(i + m * 5 + seed) % K.length] : '' };
          add(Object.values(w).filter((v) => v && v !== 'none'), w, m, i);
        }
      });
      return pages.length;
    }, JSON.parse(fs.readFileSync(names)), +k, +of, +seed);
    const fd = fs.openSync(out, 'w');
    for (let i = 0; i < count; i += 20) fs.writeSync(fd, await page.evaluate((i) => pages.slice(i, i + 20).map((p) => JSON.stringify(p()) + '\n').join(''), i));
    fs.closeSync(fd); console.log(count);
  } finally { await browser.close(); server.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
