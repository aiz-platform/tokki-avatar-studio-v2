// The 리깅 테스트 page's drawings for the item Lotties (item_lottie.py), each piece saying whose it is (the page's ownMarks).
//
// usage: node item_frames.js <page .html> <a JSON file: {made: [the designer's motions, pipeline/motion_v2.py], jobs, avatars: {name: {a studio motion: parts_v2_avatar.avatar}}}>
//   jobs: [[top, bottom, shoes, motion, n, socks, avatar: its head in place of the sample's]] (shoes "none": the socks alone, socks/none: a bare foot; or a one-piece outfit in the top's place, setup/… or spitem/…, the two others ''): n drawings spread over the motion, [frames]: those, 0: every frame
//   -> a line a job: its drawings; without jobs one line: [{name, label, group: as the motion tab's, frames, face: the studio motion its face is of}], the page's motions; then {a sock: the colour it gives a bare foot in a shoe}
const puppeteer = require('puppeteer-core');
const fs = require('fs');

// A foot with nothing on: the shape of these socks in the skin's colour (the user's choice, 2026-12-30). Drawn as a sock alone.
const BARE = 'socks/setup010';

async function main() {
  process.exitCode = 1;  // (till it is done: node ends with 0 when a Chrome that is gone leaves it nothing to wait for)
  const [file, asked] = process.argv.slice(2), { made, jobs, avatars } = JSON.parse(fs.readFileSync(asked));
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 0 });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(0);
    await page.goto('file://' + file, { waitUntil: 'load' });
    const motions = await page.evaluate((made, avatars, bare) => {
      window.avatars = avatars;
      const bareOf = (svg) => svg.replace(/ data-color="[^"]*"/g, '').replace(/ fill="#[0-9A-F]+"/gi, ' fill="#F39F8D" data-color="body"');
      SOCKS_V2['socks/none'] = { L: bareOf(SOCKS_V2[bare].L), R: bareOf(SOCKS_V2[bare].R), boot: 226, fill: '#F39F8D' };
      $('outfitSocks').add(new Option('맨발', 'socks/none'));
      for (const r of made) MOTIONS[r.name] = { ...madeMotion(r), group: 'released' };
      sampleOn = ownMarks = true;
      return Object.entries(MOTIONS).filter(([, m]) => m.tracks && m.group !== 'made').map(([name, m]) => ({ name, label: m.label, group: m.group === 'released' ? '내가 만든 모션' : motionGroupOf(name, m), frames: motionEnd(m), face: m.studioFace || null }));
    }, made, avatars || {}, BARE);
    if (!jobs) process.stdout.write(JSON.stringify(motions) + '\n' + JSON.stringify(await page.evaluate(() => Object.fromEntries(Object.entries(SOCKS_V2).filter(([id]) => id !== 'socks/none').map(([id, s]) => [id, s.fill])))) + '\n');
    for (const job of jobs || []) {
      const frames = await page.evaluate((top, bottom, shoes, motion, n, socks = '', avatar = '') => {
        sampleOn = !avatar;
        editSelection = avatar ? {} : null;
        avatarAsk = new Map(Object.entries(window.avatars[avatar] || {}).map(([name, got]) => [name, { got }]));
        const one = /^(setup|spitem)\/(.+)/.exec(top)?.[2] || '', worn = one ? setupWorn(one) : { top, bottom, shoes, socks };
        wear(worn);
        $('outfitSetup').value = one;
        ({ top, bottom, shoes } = worn);
        for (const [id, v] of [['outfitSetup', one], ['outfitV2', top], ['outfitV2Bottom', bottom], ['outfitShoes', shoes], ...(one ? [] : [['outfitSocks', socks]])]) if ($(id).value !== v) throw new Error('no such outfit: ' + v);
        const m = MOTIONS[motion], end = motionEnd(m);
        if (!n) return motionFrames(m);
        return (Array.isArray(n) ? n : Array.from({ length: n }, (_, i) => Math.round(end * (i + 1) / (n + 1)))).map((f) => rigSvg(state = sizedState(motionAt(m, f))));
      }, ...job);
      await new Promise((ok, no) => process.stdout.write(JSON.stringify(frames) + '\n', (e) => (e ? no(e) : ok())));  // (read before the next is drawn: 20 MB each)
    }
  } finally {
    await browser.close();
  }
}
main().then(() => process.stdout.write('', () => process.exit(0)), (e) => { console.error(e); process.exit(1); });
