// For test_engine_clothes.py. usage: node viewer_engine_clothes.js <page .html> -> {change: [drawn otherwise, as before once taken back]}
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const page = await browser.newPage();
    await page.goto('file://' + process.argv[2]);
    console.log(JSON.stringify(await page.evaluate(() => {
      stopMotion();
      wear({ top: 'top/top005', bottom: 'bottom/bottom013', shoes: '', socks: '' });
      const out = {}, look = () => { v2Cache = null; return rigSvg(clone(POSES['동작03'])); }, was = look();
      const change = (name, on, off) => { on(); const now = look(); off(); out[name] = [now !== was, look() === was]; };
      const id = 'top/top005', d = PIECES_AS_CONVERTED[id][0].d, kept = partOverrides[id], ranges = rules, fit = topFits[id], hip = hipModes['bottom/bottom013'];
      change('piece', () => { partOverrides[id] = { 0: { from: pieceHash(d), paths: [{ d: warpFitD(d, ([x, y]) => [x + 1.5, y + 1]), fill: '#33CC77' }] } }; replacePieces(id); },
        () => { if (kept) partOverrides[id] = kept; else delete partOverrides[id]; replacePieces(id); });
      change('colour', () => { $('outfitColor').value = '#3B6FD8'; }, () => { $('outfitColor').value = ''; });
      change('length', () => { topFits[id] = { length: 'tuck', width: 'drawn' }; }, () => { if (fit) topFits[id] = fit; else delete topFits[id]; });
      change('hips', () => { hipModes['bottom/bottom013'] = 'match'; }, () => { if (hip) hipModes['bottom/bottom013'] = hip; else delete hipModes['bottom/bottom013']; });
      change('joints', () => { rules = { ...rules, upperL: [-5, 5] }; }, () => { rules = ranges; });
      change('worn', () => wear({ top: 'top/top013', bottom: 'bottom/bottom013', shoes: '', socks: '' }), () => wear({ top: id, bottom: 'bottom/bottom013', shoes: '', socks: '' }));
      return out;
    })));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
