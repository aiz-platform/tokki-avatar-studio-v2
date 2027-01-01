// 모션 점검 of motions broken on purpose (test_motion_check.py): node motion_check_faults.js -> {name: [[kind, level]]}
const path = require('path');
const puppeteer = require('../tools/node_modules/puppeteer-core');
const PAGE = path.join(__dirname, '..', 'catalog', 'rig_test', 'index.html');
(async () => {
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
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
    // effects: one that flashes and one by the hand are seen; one off the stage, one too small, and one behind the body in any clothes are not; at three places the app holds no more than two
    out.effects = await page.evaluate(async () => {
      const got = {}, on = [[0, 0], [10, 1], [50, 1], [60, 0]], made = (effects) => madeMotion({ label: 'x', frames: 60, face: '', over: '', tracks: {}, effects });
      const one = (name, x, y, r, more = {}, show = on) => ({ name, kind: 'draw', layer: 'front', on: 'stage', shapes: [{ d: `M${x - r} ${y - r}H${x + r}V${y + r}H${x - r}Z`, color: '#FF8800', width: 0 }], pivot: [x, y], tracks: { show }, ...more });
      const motions = { seen: [one('flash', 30, 60, 8, {}, [[0, 0], [28, 0], [30, 1], [32, 0], [60, 0]]), one('hand', 129, 197, 8, { on: 'handR' })], off: [one('off', 320, 60, 8, { label: '별' }), one('off_2', 340, 60, 8, { label: '별' })], half: [one('on', 30, 60, 8, { label: '별' }), one('off', 340, 60, 8, { label: '별' })], small: [one('small', 30, 60, 0.8)],
        behind: [one('behind', 100, 165, 4, { layer: 'body' })], spread: ['back', 'body', 'front'].map((layer, i) => one('at_' + i, 20, 60 + 30 * i, 8, { layer })) };
      for (const [k, effects] of Object.entries(motions)) { MOTIONS['fx_' + k] = made(effects); got[k] = (await motionCheck(['fx_' + k])).filter((f) => f.kind.startsWith('fx')).map((f) => [f.kind, f.level, f.message.split(' 효과')[0].slice(0, 12)]); }
      got.walk = (await motionCheck(['walk_left', 'walk_right'])).filter((f) => f.kind.startsWith('fx'));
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
    // a motion made by words: the forearm of a hand up by the head is over it, its upper arm no higher than ARM_HIGH and the forearm pointing where
    // it did; not a hand told to go behind the head, nor one kept from before that was told -> [over the head, found, held under, points the same]
    out.made = await page.evaluate(() => {
      const got = {}, up = (v) => [[0, 0], [14, v], [46, v], [60, 0]];
      const make = (own, more) => ({ label: 'x', frames: 60, face: '', over: '', tracks: Object.fromEntries(Object.entries(own).map(([k, v]) => [k, up(v)])), ...more });
      const both = { armL: 70, elbowL: 70, armR: 70, elbowR: 70 };
      for (const [k, own, more] of [['high', both, { behind: '' }], ['straight', { armR: 80, elbowR: 20 }, { behind: '' }], ['behind', { armR: 50, elbowR: 122 }, { behind: 'R' }], ['kept', both, {}],
        ['over', { armR: 0, elbowR: -160 }, { over: 'R', behind: '' }], ['based', { armR: 60, elbowR: 60 }, { base: 'idle', behind: '' }]]) {
        const m = MOTIONS['made_' + k] = madeMotion(make(own, more)), st = motionAt(m, 30).angles, dir = (sd) => normAng(st['upper' + sd] + st['fore' + sd]);
        const asked = (sd) => (sd === 'L' ? 1 : -1) * ((own['arm' + sd] || 0) + (own['elbow' + sd] || 0) - REST_ARM);
        got[k] = [m.raised || null, mcMoves('made_' + k).filter((f) => f.kind === 'hat').map((f) => [f.kind, f.level]), ['L', 'R'].every((sd) => (sd === 'L' ? 1 : -1) * st['upper' + sd] + REST_ARM <= ARM_HIGH + 0.01),
          ['L', 'R'].every((sd) => !own['arm' + sd] || Math.abs(normAng(dir(sd) - asked(sd))) < 0.01)];
      }
      return got;
    });
    // a forearm raised over the head (RAISED): drawn last, gone at both ends, its upper arm not there, and nothing of the body changed by it
    out.raised = await page.evaluate(async () => {
      const bad = [], was = avatarAt;
      avatarAt = () => ({ frames: 0, skin: null, f: 0, layers: [{ slot: 'headwear', item: 'x', bone: 'head', band: 700, turn: false, held: null, template: '<path d="M0 0H9V9Z"/>', values: [] }] });
      for (const w of ['setup002', 'setup018']) for (const [key, [arms, a, b]] of Object.entries(RAISED)) {
        wear(setupWorn(w));
        const m = MOTIONS[key], st = motionAt(m, Math.round((a + b) / 2)), s = rigSvg(st), last = s.lastIndexOf('data-worn="headwear"');
        if (last < 0) bad.push([w, key, 'no hat']);
        if (![...arms].every((sd) => s.lastIndexOf(`data-v2="upper${sd}"`) < last && s.lastIndexOf(`data-v2="fore${sd}"`) > last)) bad.push([w, key, 'behind']);
        if ([0, motionEnd(m)].some((f) => motionAt(m, f).raised.a > 0)) bad.push([w, key, 'ends']);
        const { side } = mcSquare(await mcPixels(mcBody(st)), await mcPixels(mcBody({ ...st, raised: null })));
        if (side >= 1.5) bad.push([w, key, side]);
      }
      avatarAt = was;
      return bad;
    });
    // 모양이 튐: a square coming on in the middle of a frame, and another in the same frame; a knee kept as it is; a mended outfit
    out.shapes = await page.evaluate(async () => {
      const got = {}, says = (r) => Object.values(r).map((f) => [f.kind, f.level, f.frame, f.value]), drawn = rigSvg;
      wear({ top: 'top/top001', bottom: 'bottom/bottom008', shoes: '', socks: '' });
      got.knee = says(await mcShapes(['stomp'])).map(([k, l]) => [k, l]);
      const least = MC.KEPT; MC.KEPT = 3;  // (the same knee, wider than what is let be)
      try { got.wide = says(await mcShapes(['stomp'])).map(([k, l]) => [k, l]); } finally { MC.KEPT = least; }
      wear(setupWorn('setup044')); document.getElementById('outfitSetup').value = 'setup044';
      got.over = says(await mcShapes(['stomp'])).map(([k, l, , v]) => [k, l, v > least]);
      document.getElementById('outfitSetup').value = '';
      wear(setupWorn('setup045'));
      got.mended = says(await mcShapes(['wave']));
      const y = (f) => motionAt(MOTIONS.hop, f).angles.upperL, [small, big] = [y(5.3), y(5.6)], up = y(6) > y(5) ? 1 : -1;
      rigSvg = (st) => drawn(st) + ((st.angles.upperL - small) * up > 0 ? '<path fill="#00ff00" d="M20 20h1v1h-1z"/>' : '') + ((st.angles.upperL - big) * up > 0 ? '<path fill="#0000ff" d="M20 40h6v6h-6z"/>' : '');
      try { got.broken = says(await mcShapes(['hop'])); } finally { rigSvg = drawn; }
      return got;
    });
    // the sample's shoe over its bare leg in every order; and drawn under it in some orders, as it was before that rule
    out.ankle = await page.evaluate(async () => { wear({ top: '', bottom: 'bottom/bottom001', shoes: '', socks: '' }); return Object.keys(await mcAnkles(['idle', 'march', 'dance_combo'])); });
    out.ankleBefore = await page.evaluate(async () => {
      const drawn = rigSvg, legs = (order) => order.filter((id) => SHOE_SIDE[id] || SAMPLE_PANTS.includes(id)).join(), rest = legs(down.order);
      rigSvg = (st) => {
        if (legs(st.order) === rest) return drawn(st);
        const box = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); box.innerHTML = drawn(st);
        for (const id of Object.keys(SHOE_SIDE).reverse()) { let g = box.querySelector(mcIds([id])); while (g.parentNode !== box) g = g.parentNode; box.prepend(g); }
        return box.innerHTML;
      };
      try { return Object.keys(await mcAnkles(['idle', 'march', 'dance_combo'])); } finally { rigSvg = drawn; }
    });
  } finally { await browser.close(); }
  process.stdout.write(JSON.stringify(out), () => process.exit(0));
})().catch((e) => { console.error(e); process.exit(1); });
