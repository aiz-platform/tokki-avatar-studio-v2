// How each hat and hair lies by a raised hand, measured in the 리깅 테스트 page (hat_check.py).
//
// usage: node hat_check_run.js <page .html> <{item: {layers: its own in front of the body, avatar: the whole of who wears it}}, a .json>
//   -> a line each found: {item, kind, value, message, png}: hat_wide, past MC_HATS (motion_check.js) by over 1; hat_low, over
//      half of the elbow of an arm held at ARM_HIGH (page.html)
const puppeteer = require('puppeteer-core'), fs = require('fs');

async function main() {
  const [file, hats] = process.argv.slice(2);
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  try {
    const page = await browser.newPage();
    await page.goto('file://' + file, { waitUntil: 'load' });
    for (const [item, { layers, avatar }] of Object.entries(JSON.parse(fs.readFileSync(hats, 'utf8')))) {
      const found = await page.evaluate(async (layers, avatar) => {
        const S = 2, w = 200 * S, h = 280 * S, c = document.createElement('canvas'), x = c.getContext('2d', { willReadFrequently: true }), im = new Image(), out = [];
        c.width = w; c.height = h;
        const drawn = (l) => l.template.replace(/\{\{(\d+)\}\}/g, (_, i) => { const v = l.values[i]; return v.u ? v.u[v.k[0]] : v[0]; });
        im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 200 280"><g transform="matrix(${STUDIO_FACE.xform.join(' ')})">${layers.map(drawn).join('')}</g></svg>`);
        await im.decode(); x.drawImage(im, 0, 0);
        const d = x.getImageData(0, 0, w, h).data, inked = (X, Y) => d[(Y * w + X) * 4 + 3] > 128;
        let wide = [1];
        for (const [y, from, to] of MC_HATS) for (let Y = (y - 3) * S; Y < (y + 3) * S; Y++) for (let X = 0; X < w; X++) if (inked(X, Y)) {
          const by = Math.max(from - X / S, (X + 1) / S - to);
          if (by > wide[0]) wide = [by, y];
        }
        if (wide.length > 1) out.push({ kind: 'hat_wide', value: +wide[0].toFixed(1), message: `지금까지 가장 넓은 모자보다 ${wide[0].toFixed(1)}만큼 더 넓습니다(높이 ${wide[1]}): 손이 앞으로 나오기 전에 가려질 수 있습니다` });
        const W = worlds(withAngles(down, { upperL: ARM_HIGH - REST_ARM, upperR: REST_ARM - ARM_HIGH }), true), R = 6;
        const low = Math.max(...['L', 'R'].map((sd) => {
          const [ex, ey] = apply(W['fore' + sd], RIG.pivots['fore' + sd]);
          let n = 0, all = 0;
          for (let i = -R; i <= R; i++) for (let j = -R; j <= R; j++) if (i * i + j * j <= R * R) { all++; if (inked(Math.round((ex + i) * S), Math.round((ey + j) * S))) n++; }
          return n / all;
        }));
        if (low >= 0.5) out.push({ kind: 'hat_low', value: Math.round(low * 100), message: `든 팔의 팔꿈치를 ${Math.round(low * 100)}% 가립니다: 아래팔만 떠 보일 수 있습니다` });
        if (out.length) {
          avatarAt = () => ({ ...avatar, f: 0 });
          const png = await motionShot('auto_celebrate', 40);
          for (const f of out) f.png = png;
        }
        return out;
      }, layers, avatar);
      for (const f of found) process.stdout.write(JSON.stringify({ item, ...f }) + '\n');
    }
  } finally {
    await browser.close();
  }
}
main().then(() => process.stdout.write('', () => process.exit(0)), (e) => { console.error(e); process.exit(1); });
