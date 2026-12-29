#!/usr/bin/env bash
# engine/scripts/example-bundle.sh: the iOS example's data -> build/example: bundle/ (every item of the catalog this Mac uses,
# another one: AVATAR_CATALOG_DIR=catalogs/<version>; the clothes in v2/) and motions.json (the studio's motions,
# named and grouped as the studio lists them). Needs Chrome.
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT=build/example
PYTHON="${PYTHON:-.venv/bin/python}"
rm -rf "$OUT/bundle"
"$PYTHON" pipeline/engine_bundle.py --all --no-outfits --out "$OUT/bundle"
node tools/pose_rig_lab/v2_kit.js "$OUT/bundle/v2"
node - "$OUT" <<'JS'
const puppeteer = require('./tools/node_modules/puppeteer-core'), fs = require('fs'), path = require('path');
(async () => {
  const out = process.argv[2], b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const p = await b.newPage();
    await p.goto('file://' + path.resolve('catalog/rig_test/index.html'));
    const named = await p.evaluate(() => Object.entries(MOTIONS).map(([id, m]) => ({ id, group: motionGroupOf(id, m), label: m.label })));
    const kit = JSON.parse(fs.readFileSync(`${out}/bundle/v2/kit.json`)).motions, order = ['동작', '감정', '운동 · 춤'];
    const at = (m) => (order.indexOf(m.group) + order.length + 1) % (order.length + 1);
    const motions = named.filter((m) => kit[m.id]).sort((a, c) => at(a) - at(c));
    fs.writeFileSync(`${out}/motions.json`, JSON.stringify(motions));
    console.log(`motions.json: ${motions.length}`);
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
JS
echo "example data: $OUT"
