'use strict';
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const test = require('node:test');
const { spawnSync } = require('child_process');
const { ownFolder } = require('../page_script.js');

test('each page script has a folder of its own, and an ended one\'s is taken away', () => {
  const all = fs.mkdtempSync(path.join(os.tmpdir(), 'page-script-test-'));
  try {
    const ended = String(spawnSync(process.execPath, ['-e', '']).pid), going = String(process.ppid);
    for (const name of [ended, going, 'GPUCache']) fs.mkdirSync(path.join(all, name));
    assert.strictEqual(ownFolder(all), path.join(all, String(process.pid)));
    assert.deepStrictEqual(fs.readdirSync(all).sort(), ['GPUCache', going].sort());
  } finally { fs.rmSync(all, { recursive: true }); }
});
