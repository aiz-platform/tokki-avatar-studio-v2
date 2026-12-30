// A motion that steers its own face (motion_v2.FACE) on the page: the avatar's pupils go where it says over no face and over
// one of the motions', its fit for a skirt wears the same face, and the AI is told it back.
// usage: node tests/viewer_made_face.js <page url ?view=motions> <selection json> [<folder for pictures> <motion json>]
const fs = require('fs'), path = require('path');
const puppeteer = require('../tools/node_modules/puppeteer-core');

(async () => {
  const [url, selection, folder, motion] = process.argv.slice(2);
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const page = await browser.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(String(e.message || e)));
    await page.goto(url, { waitUntil: 'networkidle0' });
    await page.evaluate((s) => { stopMotion(); sampleOn = false; editSelection = s; avatarAsk = new Map(); return askAvatar('idle'); }, JSON.parse(selection));
    if (folder) {
      const shots = await page.evaluate(async (made) => {
        const m = madeMotion(made); await askAvatar(faceOf(m) || 'idle');
        return Array.from({ length: m.frames + 1 }, (_, f) => rigSvg(motionAt(m, f)));
      }, JSON.parse(fs.readFileSync(motion, 'utf8')));
      shots.forEach((s, f) => fs.writeFileSync(path.join(folder, `${String(f).padStart(3, '0')}.svg`), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 280" width="400" height="560"><rect width="200" height="280" fill="#fff"/>${s}</svg>`));
      process.stdout.write(JSON.stringify({ errors, frames: shots.length }));
      return;
    }
    const out = await page.evaluate(async () => {
      const look = [[0, 0], [8, -1], [28, -1], [36, 1], [52, 1], [60, 0]], move = { head: [[0, 0], [30, 3], [60, 0]] };
      const of = async (more, tracks) => { const m = madeMotion({ label: '', frames: 60, over: '', ...more, tracks: { ...move, ...tracks } }); await askAvatar(faceOf(m) || 'idle'); return m; };
      const drawn = (m, f) => { const st = motionAt(m, f), av = avatarAt(st); return { f: av.f, face: av.layers.filter((l) => l.slot === 'faceexpression').map((l) => l.template.replace(/\{\{(\d+)\}\}/g, (_, i) => l.values[i].u[l.values[i].k[av.f]])).join('') }; };
      const res = { still: {} };
      for (const [k, face] of [['none', ''], ['worn', 'wave'], ['long', 'wave']]) {
        const n = k === 'long' ? 120 : 60, slow = look.map(([f, v]) => [f * n / 60, v]);
        const m = await of({ face, frames: n }, { gaze_x: slow }), plain = await of({ face, frames: n }, {}), at = (f) => drawn(m, f * n / 60);
        res[k] = { error: avatarAsk.get(faceOf(m)).error, apart: new Set([0, 18, 44].map((f) => at(f).face)).size, plain: plain.ownFace === undefined, told: JSON.stringify(channelsOf(m).tracks.gaze_x) === JSON.stringify(slow) };
        res.still[k] = [0, n, 18 * n / 60].map((f) => [plain, m].map((x) => rigSvg(motionAt(x, f))));
      }
      const both = await of({ face: 'smile', fits: { skirt: { over: '', tracks: { shiftX: [[0, 0], [30, 4], [60, 0]] } } } }, { gaze_x: look, blush: look });
      res.fit = both.fits.skirt.ownFace === both.ownFace; res.only = Object.keys(both.faceTracks);
      const base = await of({ base: 'auto_celebrate', face: MOTIONS.auto_celebrate.studioFace, frames: MOTIONS.auto_celebrate.frames }, { gaze_x: look });
      res.base = [base.studioFace, !!base.ownFace, partsOf({ tracks: { gaze_x: look, blink_L: look, legL: look } })];
      return res;
    });
    process.stdout.write(JSON.stringify({ errors, ...out }));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
