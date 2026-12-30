// how far each hat and hair reaches (test_motion_check.py): node hat_reach.js <{item: its layers}, a .json> -> [[item, y, x]] past MC_HATS by over 1
const fs = require('fs'), path = require('path');
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage();
    await page.goto('file://' + path.join(__dirname, '..', 'catalog', 'rig_test', 'index.html'), { waitUntil: 'load' });
    const out = await page.evaluate(async (hats) => {
      const past = [], c = document.createElement('canvas'), x = c.getContext('2d', { willReadFrequently: true }), S = 2, w = c.width = 200 * S, h = c.height = 280 * S;
      const drawn = (l) => l.template.replace(/\{\{(\d+)\}\}/g, (_, i) => { const v = l.values[i]; return v.u ? v.u[v.k[0]] : v[0]; });
      for (const [id, layers] of Object.entries(hats)) {
        const im = new Image();
        im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 200 280"><g transform="matrix(${STUDIO_FACE.xform.join(' ')})">${layers.map(drawn).join('')}</g></svg>`);
        await im.decode(); x.clearRect(0, 0, w, h); x.drawImage(im, 0, 0);
        const d = x.getImageData(0, 0, w, h).data;
        let worst = [1];
        for (const [y, from, to] of MC_HATS) for (let Y = (y - 3) * S; Y < (y + 3) * S; Y++) for (let X = 0; X < w; X++) if (d[(Y * w + X) * 4 + 3] > 128) {
          const by = Math.max(from - X / S, (X + 1) / S - to);
          if (by > worst[0]) worst = [by, id, y, X / S];
        }
        if (worst.length > 1) past.push(worst.slice(1));
      }
      return past;
    }, JSON.parse(fs.readFileSync(process.argv[2], 'utf8')));
    process.stdout.write(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
