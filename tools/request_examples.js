// The frames of 「요청 예시」's motions as the 리깅 테스트 page draws them (motionPictures), on the avatar given.
// -> stdout: {name: [png in base64, ...]}. usage: node tools/request_examples.js <page url> <made.json> <name ...> (tools/request_examples.py runs it)
const puppeteer = require('./node_modules/puppeteer-core');

(async () => {
  const [, , url, file, ...names] = process.argv, { selection, examples } = JSON.parse(require('fs').readFileSync(file, 'utf8'));
  const browser = await puppeteer.launch(require('./chrome_path'));
  try {
    const page = await browser.newPage();
    await page.goto(url, { waitUntil: 'networkidle0' });
    const out = {};
    for (const name of names) {
      out[name] = await page.evaluate(async (selection, x) => {
        if (!editSelection) { window.postMessage({ type: 'rig-test:avatar', selection, top: selection.top, bottom: selection.bottom, background: '#E8EEF9' }, location.origin); while (!editSelection) await new Promise((r) => setTimeout(r, 50)); }
        paintBack(x.back || '#E8EEF9');
        const m = MOTIONS.example = madeMotion(motionOf({ motion: x.record, fx: x.fx }));
        motionFrames(m);  // (asks for the avatar's face in this motion)
        while (avatarAsk.size < 1) await new Promise((r) => setTimeout(r, 50));
        await Promise.all([askAvatar('idle'), ...avatarAsk.values()]);
        const bad = [...avatarAsk.values()].find((p) => p.error);
        if (bad) throw new Error(bad.error);
        return motionPictures(m);
      }, selection, examples[name]);
    }
    process.stdout.write(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
