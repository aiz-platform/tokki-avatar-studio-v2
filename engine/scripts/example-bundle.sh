#!/usr/bin/env bash
# engine/scripts/example-bundle.sh: the iOS example's data -> build/example: bundle/ (every item of the catalog this Mac uses,
# another one: AVATAR_CATALOG_DIR=catalogs/<version>; in v2/ the clothes of parts v2) and motions.json (the studio's motions of
# parts v1 and v2, named and grouped as the studio lists them). Needs Chrome.
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT=build/example
PYTHON="${PYTHON:-.venv/bin/python}"
rm -rf "$OUT/bundle"
"$PYTHON" pipeline/engine_bundle.py --all --out "$OUT/bundle"
node tools/pose_rig_lab/v2_kit.js "$OUT/bundle/v2"
V1=$(PYTHONPATH=pipeline "$PYTHON" -c '
import json, sys, catalog_rig
names = catalog_rig.motion_labels()
print(json.dumps([dict(zip(("group", "label"), names.get(m, ("그 밖", m))), id=m) for m in json.load(open(sys.argv[1]))["motions"]]))' "$OUT/bundle/manifest.json")
V1="$V1" node - "$OUT" <<'JS'
const puppeteer = require('./tools/node_modules/puppeteer-core'), fs = require('fs'), path = require('path');
(async () => {
  const out = process.argv[2], b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const p = await b.newPage();
    await p.goto('file://' + path.resolve('catalog/rig_test/index.html'));
    const named = await p.evaluate(() => Object.entries(MOTIONS).map(([id, m]) => ({ id, group: motionGroupOf(id, m), label: m.label })));
    const kit = JSON.parse(fs.readFileSync(`${out}/bundle/v2/kit.json`)).motions, order = ['동작', '감정', '운동 · 춤'];
    const at = (m) => (order.indexOf(m.group) + order.length + 1) % (order.length + 1);
    const v2 = named.filter((m) => kit[m.id]).sort((a, c) => at(a) - at(c));
    fs.writeFileSync(`${out}/motions.json`, JSON.stringify({ v1: JSON.parse(process.env.V1), v2 }));
    console.log(`motions.json: v1 ${JSON.parse(process.env.V1).length}, v2 ${v2.length}`);
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
JS
echo "example data: $OUT"
