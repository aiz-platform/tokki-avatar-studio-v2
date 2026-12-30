// 모션 점검 of motions broken on purpose (test_motion_check.py): node motion_check_faults.js -> {name: [[kind, level]]}
const fs = require('fs'), os = require('os'), path = require('path');
const puppeteer = require('../tools/node_modules/puppeteer-core');
const PAGE = path.join(__dirname, '..', 'catalog', 'rig_test', 'index.html');
(async () => {
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
  let out;
  try {
    const page = await browser.newPage();
    await page.goto('file://' + PAGE, { waitUntil: 'load' });
    out = await page.evaluate(async () => {
      const got = {}, still = (tracks, more = {}) => ({ label: 'x', group: 'studio', frames: 40, tracks, ...more });
      const over = { foreL: [[0, down.angles.foreL], [12, -110], [28, -110], [40, down.angles.foreL]], upperL: [[0, down.angles.upperL], [40, down.angles.upperL]] };
      const made = {
        calm: still({ ry: [[0, 0], [20, 2], [40, 0]] }),
        jerk: still({ foreL: [[0, 0], [10, 0], [11, -80], [20, -80], [40, 0]] }),
        unrested: still({ foreL: [[0, -40], [40, -40]] }),
        swapped: still(over, { front: ['foreL'], orders: [[0, down.order], [20, ARMS_BEHIND], [36, down.order]] }),
        shown: { ...MOTIONS.auto_curious, tracks: { ...MOTIONS.auto_curious.tracks, foreL: MOTIONS.auto_curious.tracks.foreL.map(([f, v]) => [f, v * 67 / 81]), foreR: MOTIONS.auto_curious.tracks.foreR.map(([f, v]) => [f, v * 67 / 81]) } },
      };
      for (const [k, m] of Object.entries(made)) { MOTIONS[k] = m; got[k] = (await motionCheck([k])).filter((f) => f.level === 'fix').map((f) => f.kind); }
      return got;
    });
    // hands together on one spot, as they were before 666fa4de (the AI's pose then), and as mended; hands behind on one spot; arms up behind the head, put over it, and passing by
    out.hands = await page.evaluate(async () => {
      const got = {}, up = (v, from = 0, on = 14, off = 46, to = 60) => [[0, 0], ...(from ? [[from, 0]] : []), [on, v], [off, v], [to, 0], ...(to < 60 ? [[60, 0]] : [])];
      const two = (a, b, over = '', ...at) => madeMotion({ label: 'x', frames: 60, face: '', over, tracks: { armL: up(a[0], ...at), elbowL: up(a[1], ...at), armR: up(b[0], ...at), elbowR: up(b[1], ...at) } });
      const cheer = two([46, 55], [46, 55]), shaking = two([16, -150], [16, -150], 'LR');  // (무서움 as it was: its hands shook, and were on one spot all the same)
      for (const [b, s] of [['foreL', 1], ['foreR', -1]]) shaking.tracks[b] = shaking.tracks[b].map(([f, v]) => [f, f > 14 && f < 46 ? v + s * 2 * Math.sin(Math.PI * f / 2) : v]);
      const made = { lump: two([24, -132], [24, -132], 'LR'), mended: two([15, -113], [10, -127], 'LR'), shaking: shaking, raised: cheer, passing: two([46, 55], [46, 55], '', 26, 29, 31, 34),
        over: { ...cheer, raised: ['upperL', 'foreL', 'upperR', 'foreR'], tracks: { ...cheer.tracks, raised: [[0, 0], [4, 0], [8, 1], [52, 1], [56, 0]] } } };
      for (const [k, m] of Object.entries(made)) { MOTIONS['hands_' + k] = m; got[k] = mcMoves('hands_' + k).filter((f) => ['clasp', 'hat'].includes(f.kind)).map((f) => [f.kind, f.level]); }
      for (const k of ['auto_curious', 'auto_awkward', 'auto_celebrate', 'auto_sorry', 'auto_scared', 'squat']) got[k] = mcMoves(k).filter((f) => ['clasp', 'hat'].includes(f.kind)).map((f) => [f.kind, f.level]);
      return got;
    });
    // instants where an outfit's drawing changed at once (-> how wide, in units: under 1.5 nothing shows)
    out.jumps = await page.evaluate(async () => {
      const wide = [], two = (n) => ({ top: 'top/top' + n, bottom: 'bottom/bottom' + n, shoes: '', socks: '' });
      for (const [w, motion, at] of [['setup045', 'wave', 0.01], ['setup043', 'wave', 0.01], [two('019'), 'wave', 0.01], ['setup033', 'march', 3.15],
        ['setup016', 'lunge', 9.67], ['setup062', 'squat', 9.92], ['setup060', 'clap', 3.49], [two('001'), 'dance_combo', 22.87], ['setup054', 'hop', 7.17]]) {
        wear(typeof w === 'string' ? setupWorn(w) : w);
        const [a, b] = [at - 0.03, at + 0.03].map((f) => mcBody(motionAt(MOTIONS[motion], Math.max(0, f)))), { side } = mcSquare(await mcPixels(a), await mcPixels(b));
        if (side >= 1.5) wide.push([typeof w === 'string' ? w : w.top, motion, side]);
      }
      return wide;
    });
    // an arm raised over the head (RAISED): drawn last, gone at both ends, and nothing of the body changed by it
    out.raised = await page.evaluate(async () => {
      const bad = [];
      for (const w of ['setup002', 'setup018']) for (const [key, [arms, a, b]] of Object.entries(RAISED)) {
        wear(setupWorn(w));
        const m = MOTIONS[key], st = motionAt(m, Math.round((a + b) / 2)), s = rigSvg(st), last = s.lastIndexOf('data-v2="head"') < 0 ? 0 : s.lastIndexOf('data-v2="head"');
        if (![...arms].every((sd) => s.lastIndexOf(`data-v2="upper${sd}"`) > last && s.lastIndexOf(`data-v2="fore${sd}"`) > last)) bad.push([w, key, 'behind']);
        if ([0, motionEnd(m)].some((f) => motionAt(m, f).raised.a > 0)) bad.push([w, key, 'ends']);
        const { side } = mcSquare(await mcPixels(mcBody(st)), await mcPixels(mcBody({ ...st, raised: null })));
        if (side >= 1.5) bad.push([w, key, side]);
      }
      return bad;
    });
    // 모양이 튐: a square coming on in the middle of a frame, and another in the same frame; a knee kept as it is; a mended outfit
    out.shapes = await page.evaluate(async () => {
      const got = {}, says = (r) => Object.values(r).map((f) => [f.kind, f.level, f.frame, f.value]), drawn = rigSvg;
      wear({ top: 'top/top001', bottom: 'bottom/bottom008', shoes: '', socks: '' });
      got.knee = says(await mcShapes(['stomp'])).map(([k, l]) => [k, l]);
      wear(setupWorn('setup045'));
      got.mended = says(await mcShapes(['wave']));
      const y = (f) => motionAt(MOTIONS.hop, f).angles.upperL, [small, big] = [y(5.3), y(5.6)], up = y(6) > y(5) ? 1 : -1;
      rigSvg = (st) => drawn(st) + ((st.angles.upperL - small) * up > 0 ? '<path fill="#00ff00" d="M20 20h1v1h-1z"/>' : '') + ((st.angles.upperL - big) * up > 0 ? '<path fill="#0000ff" d="M20 40h6v6h-6z"/>' : '');
      try { got.broken = says(await mcShapes(['hop'])); } finally { rigSvg = drawn; }
      return got;
    });
    // the sample's shoe over its bare leg in every order, and as it was before that rule (rigSvg: SAMPLE_SHOE_TOP)
    const html = fs.readFileSync(PAGE, 'utf8'), old = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'motion_check_')), 'old.html');
    const unruled = html.replace('+ HEM_LOW > SAMPLE_SHOE_TOP) continue', '+ HEM_LOW > -1e9) continue');
    if (unruled === html) throw new Error('the rule has moved');
    fs.writeFileSync(old, unruled);
    for (const [name, file] of [['ankle', PAGE], ['ankleBefore', old]]) {
      await page.goto('file://' + file, { waitUntil: 'load' });
      out[name] = await page.evaluate(async () => { wear({ top: '', bottom: 'bottom/bottom001', shoes: '', socks: '' }); return Object.keys(await mcAnkles(['idle', 'march', 'dance_combo'])); });
    }
    fs.rmSync(path.dirname(old), { recursive: true });
  } finally { await browser.close(); }
  process.stdout.write(JSON.stringify(out), () => process.exit(0));
})().catch((e) => { console.error(e); process.exit(1); });
