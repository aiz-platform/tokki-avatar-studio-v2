// What a 시안's checks found, drawn for Claude to mend it (pipeline/draft_mend.py): the whole figure and the place near, side by side.
//
// usage: node draft_shots.js <the page with the 시안 in it .html> <[{pose, with, at: [[x, y], ...]}], a .json>   -> a JSON list of PNGs, base64
const puppeteer = require('puppeteer-core'), fs = require('fs');

async function main() {
  const [file, places] = process.argv.slice(2);
  const browser = await puppeteer.launch(require('../chrome_path'));
  try {
    const page = await browser.newPage();
    await page.goto('file://' + file, { waitUntil: 'load' });
    const out = await page.evaluate(async (places) => {
      const k = 3, pics = [];
      for (const p of places) {
        wear(draftWorn(p.with && !p.with.startsWith('shoes/') ? p.with : ''));
        const body = rigSvg(poseNamed(p.pose)) + p.at.map(([x, y]) => `<circle cx="${+x}" cy="${+y}" r="5" fill="none" stroke="#ff00c8" stroke-width=".6"/>`).join('');
        const c = document.createElement('canvas'), x = c.getContext('2d'), [X, Y] = p.at[0];
        c.width = 400 * k; c.height = 200 * k;
        for (const [i, view] of ['0 60 200 200', `${X - 20} ${Y - 20} 40 40`].entries()) {
          const im = new Image();
          im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${200 * k}" height="${200 * k}" viewBox="${view}"><rect x="-100" y="-100" width="500" height="500" fill="#EEF1FA"/>${body}</svg>`);
          await im.decode(); x.drawImage(im, i * 200 * k, 0);
        }
        pics.push(c.toDataURL('image/png').split(',')[1]);
      }
      return pics;
    }, JSON.parse(fs.readFileSync(places, 'utf8')));
    process.stdout.write(JSON.stringify(out));
  } finally {
    await browser.close();
  }
}
main().then(() => process.stdout.write('', () => process.exit(0)), (e) => { console.error(e); process.exit(1); });
