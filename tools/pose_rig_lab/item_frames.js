// The 리깅 테스트 page's drawings for the item Lotties (item_lottie.py), each piece saying whose it is (the page's ownMarks).
//
// usage: node item_frames.js <page .html> <a JSON file: {made: [the designer's motions, pipeline/motion_v2.py], jobs}>
//   jobs: [[top, bottom, shoes, motion, n]]: n drawings spread over the motion, 0: every frame
//   -> a line a job: its drawings; without jobs one line: [{name, label, group: as the motion tab's, frames}], the page's motions
const puppeteer = require('puppeteer-core');
const fs = require('fs');

async function main() {
  process.exitCode = 1;  // (till it is done: node ends with 0 when a Chrome that is gone leaves it nothing to wait for)
  const [file, asked] = process.argv.slice(2), { made, jobs } = JSON.parse(fs.readFileSync(asked));
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 0 });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(0);
    await page.goto('file://' + file, { waitUntil: 'load' });
    const motions = await page.evaluate((made) => {
      for (const r of made) MOTIONS[r.name] = { ...madeMotion(r), group: 'released' };
      sampleOn = ownMarks = true;
      return Object.entries(MOTIONS).filter(([, m]) => m.tracks && m.group !== 'made').map(([name, m]) => ({ name, label: m.label, group: m.group === 'released' ? '내가 만든 모션' : motionGroupOf(name, m), frames: motionEnd(m) }));
    }, made);
    if (!jobs) process.stdout.write(JSON.stringify(motions) + '\n');
    for (const job of jobs || []) {
      const frames = await page.evaluate((top, bottom, shoes, motion, n) => {
        wear({ top, bottom, shoes, socks: '' });
        for (const [id, v] of [['outfitV2', top], ['outfitV2Bottom', bottom], ['outfitShoes', shoes]]) if ($(id).value !== v) throw new Error('no such outfit: ' + v);
        const m = MOTIONS[motion], end = motionEnd(m);
        if (!n) return motionFrames(m);
        return Array.from({ length: n }, (_, i) => rigSvg(state = sizedState(motionAt(m, Math.round(end * (i + 1) / (n + 1))))));
      }, ...job);
      await new Promise((ok, no) => process.stdout.write(JSON.stringify(frames) + '\n', (e) => (e ? no(e) : ok())));  // (read before the next is drawn: 20 MB each)
    }
  } finally {
    await browser.close();
  }
}
main().then(() => process.stdout.write('', () => process.exit(0)), (e) => { console.error(e); process.exit(1); });
