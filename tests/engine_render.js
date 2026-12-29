// Draw poses with the rig engine prototype (engine/fixtures/rig_engine.js) in a browser, at the canvas' own size, and save
// each as a PNG, to compare with the pipeline's picture of the same pose (tests/test_viewer.py).
// usage: node tests/engine_render.js <dir with package.json, tables.json and poses.json {name: pose}: the pictures go there>
const fs = require('fs');
const path = require('path');
const puppeteer = require('../tools/node_modules/puppeteer-core');

(async () => {
  const [dir] = process.argv.slice(2);
  const read = (name) => JSON.parse(fs.readFileSync(path.join(dir, name), 'utf8'));
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const page = await browser.newPage();
    const shots = await page.evaluate((source, pkg, tables, poses) => {
      eval(source);
      const engine = new RigEngine(pkg, tables);
      const canvas = document.createElement('canvas');
      canvas.width = pkg.canvas[0] * 2; canvas.height = pkg.canvas[1] * 2;
      const ctx = canvas.getContext('2d');
      return Object.fromEntries(Object.entries(poses).map(([name, pose]) => {
        engine.setTarget(pose); engine.snap();
        engine.draw(ctx, canvas.width, canvas.height);
        return [name, canvas.toDataURL('image/png')];
      }));
    }, fs.readFileSync(path.join(__dirname, '../engine/fixtures/rig_engine.js'), 'utf8'), read('package.json'), read('tables.json'), read('poses.json'));
    for (const [name, data] of Object.entries(shots)) fs.writeFileSync(path.join(dir, `engine_${name}.png`), Buffer.from(data.split(',')[1], 'base64'));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
