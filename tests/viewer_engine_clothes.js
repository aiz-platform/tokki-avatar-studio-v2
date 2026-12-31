// The clothes drawn by the page's own JS and by the engine's Rust (?draw=engine), the same states of the body: what is off by
// pixels, whose each painted piece is, or its colour's name. For test_engine_clothes.py.
// usage: node viewer_engine_clothes.js <page .html, engine_clothes.js beside it> -> {drawn, off: [...]}
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const page = await browser.newPage();
    await page.goto('file://' + process.argv[2] + '?draw=engine');
    console.log(JSON.stringify(await page.evaluate(async () => {
      if (!byEngine) throw new Error('the page has no engine');
      stopMotion();
      const K = 2.7, W = 540, H = 756, ctx = () => new OffscreenCanvas(W, H).getContext('2d', { willReadFrequently: true }), two = [ctx(), ctx()];
      const paint = async (x, svg) => { const im = new Image(); im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 200 280">${svg}</svg>`);
        await im.decode(); x.fillStyle = '#7ab'; x.fillRect(0, 0, W, H); x.drawImage(im, 0, 0); return x.getImageData(0, 0, W, H).data; };
      // (what the checks and Lottie 내보내기 read: ids, marks and names over each painted shape)
      const signs = (svg) => { const box = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), out = new Set(); box.innerHTML = svg;
        for (const el of box.querySelectorAll('path,rect,circle,ellipse,polygon,line')) {
          if (el.closest('defs,clipPath,mask,[opacity="0"],[data-v2="crease"]')) continue;  // (what is not seen, or a crease all but gone, the engine leaves out)
          const over = [];
          for (let g = el; g !== box; g = g.parentElement) { if (/^own-|^loop-/.test(g.id)) over.push(g.id); for (const a of ['data-v2', 'data-shoe', 'data-sock', 'data-skin', 'data-worn']) if (g.hasAttribute(a)) over.push(a + g.getAttribute(a)); }
          const id = el.closest('[id]:not([id^="own-"])')?.id;
          out.add([...over.sort(), id in BONE_OF ? id : '', (el.getAttribute('fill') || '').toLowerCase(), el.getAttribute('data-color'), el.getAttribute('data-outline')].join('|'));
        } return out; };
      const apart = async (st) => { const svg = [true, false].map((off) => { byEngine.off = off; return rigSvg(st()); }), [a, b] = [await paint(two[0], svg[0]), await paint(two[1], svg[1])], hit = new Uint8Array(W * H);
        for (let i = 0; i < a.length; i += 4) if (Math.max(...[0, 1, 2].map((c) => Math.abs(a[i + c] - b[i + c]))) > 24) hit[i / 4] = 1;
        let n = 0;  // (three pixels across: not an edge's shade)
        for (let i = W + 1; i < hit.length - W - 1; i++) if (hit[i] && [-W - 1, -W, -W + 1, -1, 1, W - 1, W, W + 1].reduce((k, d) => k + hit[i + d], 0) >= 7) n++;
        const [js, rust] = svg.map(signs);
        return { n, js: [...js].filter((s) => !rust.has(s)).slice(0, 3), rust: [...rust].filter((s) => !js.has(s)).slice(0, 3) }; };
      const off = [], motions = Object.keys(MOTIONS).filter((m) => MOTIONS[m].tracks), poses = Object.keys(POSES), had = avatarAt;
      let drawn = 0;
      const look = async (how, worn) => {
        $('outfitSetup').value = worn.setup || ''; wear({ top: '', bottom: '', shoes: '', socks: '', ...(worn.setup ? setupWorn(worn.setup) : worn) }); v2Cache = null;
        const m = motions[(drawn * 5) % motions.length], f = Math.round(motionEnd(MOTIONS[m]) * 0.45);
        for (const [name, st] of [[poses[drawn % poses.length], () => clone(POSES[poses[drawn % poses.length]])], [`${m} ${f}`, () => motionAt(MOTIONS[m], f)]]) {
          const r = await apart(st);
          if (r.n || r.js.length || r.rust.length) off.push({ how, ...worn, name, ...r });
        }
        drawn += 2;
      };
      const looks = [[DRAFT.id, 'bottom/bottom001', 'shoes/shoes001', ''], ['top/top005', 'bottom/bottom017', 'shoes/shoes014', 'socks/socks015'], ['top/top013', 'bottom/bottom008', '', 'socks/socks005'], ['top/top017', 'bottom/bottom013', 'none', 'socks/socks001'],
        ['top/top019', 'bottom/bottom024', 'shoes/shoes003', ''], ['top/top016', '', 'shoes/shoes005', ''], ['', 'bottom/bottom002', '', ''], ['', '', '', '']].map(([top, bottom, shoes, socks]) => ({ top, bottom, shoes, socks }));
      const setups = ['setup016', 'setup017', 'setup034', 'spitem001', 'spitem003', 'spitem004'].map((setup) => ({ setup }));
      for (const worn of [...looks, ...setups]) await look('as it is', worn);
      // carried and worn things among the clothes, each piece saying whose it is
      const thing = (bone, band, slot, held, x, y, c) => ({ bone, band, slot, held, item: slot + band, template: `<path d="M${x} ${y}h60v60h-60z" fill="{{0}}"/>`, values: [{ u: [c], k: [0] }] });
      const layers = [thing('head', 50, 'hair', null, 300, 100, '#101080'), thing('head', 400, 'hair', null, 330, 120, '#208020'), thing('torso', 60, 'bditem', null, 240, 420, '#aa2222'), thing('torso', 300, 'bditem', null, 330, 420, '#22aaaa'),
        thing('foreL', 60, 'item', 'L', 180, 470, '#aaaa22'), thing('foreL', 300, 'item', 'L', 190, 480, '#aa22aa'), thing('foreR', 300, 'item', 'R', 480, 470, '#2222aa'), thing('both', 300, 'item', 'LR', 330, 480, '#00ff88')];
      avatarAt = () => ({ layers, f: 0, skin: '#E0B090' }); ownMarks = true;
      for (const worn of [...looks, ...setups]) await look('an avatar', worn);
      avatarAt = had; ownMarks = false;
      // not saved yet: pieces moved and painted, a colour picked, the fits, the hips, the joints' ranges
      for (const { top, bottom } of looks) for (const id of [top, bottom && bottom + hipSfx(bottom)]) if (id) {
        const p = PIECES_AS_CONVERTED[id][0];
        partOverrides[id] = { ...partOverrides[id], 0: { from: pieceHash(p.d), paths: [{ d: warpFitD(p.d, ([x, y]) => [x + 1.5, y + 1]), fill: '#33CC77' }] } }; replacePieces(id);
      }
      rules = { ...rules, upperL: [-40, 40], torso: [-5, 5] }; topFits['top/top005'] = { length: 'tuck', width: 'drawn' }; topFits['top/top013'] = { skirt: 'out' }; hipModes['bottom/bottom013'] = 'match'; $('outfitColor').value = '#3B6FD8';
      for (const worn of looks) await look('not saved', worn);
      return { drawn, off };
    })));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
