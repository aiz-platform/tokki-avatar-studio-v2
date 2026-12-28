// 말로 모션 만들기 on the v2 motions' page: made, changed, kept over a reload, saved; and the channels as the page's tracks.
// usage: node tests/viewer_motion_v2.js <url of rig_test/index.html?view=motions>
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const browser = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: 'new' });
  try {
    const page = await browser.newPage(), errors = [], out = { errors };
    page.on('pageerror', (e) => errors.push(e.message));
    const said = (re) => page.waitForFunction((s) => new RegExp(s).test(document.getElementById('makeState').textContent), { timeout: 30000 }, re);
    await page.goto(process.argv[2]);
    await page.waitForFunction(() => /휴지통 0/.test($('btnTrash').textContent), { timeout: 30000 });
    out.screen = await page.evaluate(() => { const seen = (id) => !!$(id).offsetHeight, list = [seen('maker'), seen('motionBtns')];
      $('btnNewMotion').click(); return [list, [seen('maker'), seen('motionBtns')], $('makeTitle').textContent, $('btnMadeSave').disabled]; });
    await page.evaluate(() => { $('makeRequest').value = '손 흔들어 줘'; $('btnMake').click(); });
    await said('시안을 재생');
    await page.evaluate(() => { $('makeState').textContent = ''; $('makeRequest').value = '덜'; $('btnMakeAgain').click(); });
    await said('시안을 재생');
    out.draft = await page.evaluate(() => ({ playing, group: !!document.querySelector('[data-m="draft"]'), face: MOTIONS.draft.studioFace,
      kept: !!localStorage.getItem(DRAFT_KEY), again: Math.max(...madeNow().tracks.elbowR.map((k) => k[1])) === 100,
      history: [...document.querySelectorAll('#makeHistory button')].map((b) => [b.textContent, b.getAttribute('aria-pressed')]) }));
    out.first = await page.evaluate(() => { document.querySelector('#makeHistory button').click(); const v = Math.max(...madeNow().tracks.elbowR.map((k) => k[1]));
      document.querySelectorAll('#makeHistory button')[1].click(); $('btnMakeBack').click(); return [v, !!$('maker').offsetHeight, $('btnDraftOpen').textContent]; });
    await page.reload();
    await page.waitForFunction(() => $('btnDraftOpen').offsetHeight, { timeout: 30000 });
    await page.evaluate(() => $('btnDraftOpen').click());
    out.reloaded = await page.evaluate(() => ({ about: $('madeAbout').textContent, playing }));
    await page.evaluate(() => { $('madeName').value = '<b>인사</b>'; $('btnMadeSave').click(); });
    await said('저장했습니다');
    out.saved = await page.evaluate(() => { const b = document.querySelector('#motionBtns button[data-m]');
      return { first: b.querySelector('b').textContent, bold: b.querySelectorAll('b b').length, group: document.querySelector('.motion-group').textContent,
               playing, kept: !!localStorage.getItem(DRAFT_KEY) }; });
    // 운동·춤 wearing a studio face: as long as the motion, at rest at both ends, the face's own motion still listed
    // the most an elbow turns in a frame, a motion each; and how far a swaying figure's feet tilt and leave the floor
    out.elbows = await page.evaluate(() => Object.entries(MOTIONS).filter(([, m]) => m.tracks && m.group !== 'made').map(([k, m]) => [k, Math.max(...Array.from({ length: m.frames }, (_, f) => {
      const [a, b] = [f, f + 1].map((i) => trackState(m, i).angles); return Math.max(...['foreL', 'foreR'].map((e) => Math.abs(b[e] - a[e]))); }))]).filter(([, v]) => v > 50));
    out.sways = await page.evaluate(() => { const W0 = worlds(down); return ['sway'].map((k) => { const m = MOTIONS[k]; let tilt = 0, off = 0;
      for (let f = 0; f <= m.frames; f++) { const st = trackState(m, f), W = worlds(st, true); for (const sd of ['L', 'R']) {
        tilt = Math.max(tilt, Math.abs(st.root.angle + st.angles['thigh' + sd] + st.angles['calf' + sd]));
        off = Math.max(off, Math.abs(apply(W['calf' + sd], apply(inv(W0['calf' + sd]), [RIG.pivots['calf' + sd][0], FLOOR_Y]))[1] - FLOOR_Y)); } } return tilt < 3.1 && off < 1.5; }); });
    // two hands together: how far apart their middles are as a motion holds them, and the line between two bare arms
    out.hands = await page.evaluate(() => { const near = ['love', 'touched', 'sorry', 'expect', 'nervous', 'disgust', 'nod'].filter((n) => { const m = MOTIONS['auto_' + n], [a, b] = Object.values(armLines(motionAt(m, m.frames / 2))).map((l) => l[2]); return Math.hypot(a[0] - b[0], a[1] - b[1]) < 6; });
      const line = (st) => { const box = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); box.innerHTML = rigSvg(st); return box.querySelectorAll('g[clip-path*="v2-hand-"] path[stroke]').length; };
      return { near, folded: line(clone(POSES['동작04'])) > 0 }; });
    out.worn = await page.evaluate(() => Object.keys(POSE_MOTIONS).map((k) => { const face = POSE_FACES[k], m = MOTIONS[k], n = motionEnd(m);
      return [k, m.studioFace === face, !!document.querySelector(`[data-m="auto_${face}"], [data-m="st_${face}"]`), Math.round(motionAt(m, 0).studio.t * 30),
              Math.round(motionAt(m, n).studio.t * 30) === STUDIO_FACE.motions[face].frames]; }));
    // a hop: the feet off the floor by it alone, on it with the knees bent; the first frame the rest pose
    Object.assign(out, await page.evaluate(() => {
      const up = (v) => [[0, 0], [10, v], [20, v], [40, 0]];
      const m = madeMotion({ label: '', frames: 40, face: '', over: 'L', tracks: { hop: up(12), legL: up(20), kneeL: up(20), legR: up(20), kneeR: up(20), elbowL: up(-120) } });
      const W0 = worlds(down), low = (f) => { const W = worlds(motionState(m, f), true);
        return Math.round(Math.max(...['calfL', 'calfR'].map((b) => apply(W[b], apply(inv(W0[b]), [RIG.pivots[b][0], FLOOR_Y]))[1]))); };
      const plain = (s) => s.replace(/(id="|url\(#|href="#)[^")]*/g, '$1');
      const long = madeMotion({ label: '', frames: 120, face: 'smile', over: '', tracks: { head: [[0, 0], [60, 4], [120, 0]] } });
      return { face: [60, 120].map((f) => Math.round(motionState(long, f).studio.t * 30)), feet: [low(15), low(40)], rest: plain(rigSvg(motionState(m, 0))) === plain(rigSvg({ ...clone(down), moving: true })) };
    }));
    await page.reload();
    await page.waitForFunction(() => document.querySelector('[data-m^="m2_"]'), { timeout: 30000 });
    out.after = await page.evaluate(() => document.querySelectorAll('[data-m^="m2_"]').length);
    // a kept one changed and saved over, put in the trash and back; a built-in one has neither button
    const cards = () => document.querySelectorAll('[data-m^="m2_"]').length;
    await page.evaluate(`window.cards = ${cards}`);
    out.code = await page.evaluate(() => { play('st_wave'); return [$('btnMadeEdit').hidden, $('btnMadeTrash').hidden]; });
    // (the bar: 편집 right after 메모; the row of poses has no channels to change)
    out.bar = await page.evaluate(() => { play('poses'); return [$('btnMotionMemo').nextElementSibling.id, $('btnMadeEdit').hidden]; });
    out.edit = await page.evaluate(() => { document.querySelector('[data-m^="m2_"]').click(); $('btnMadeEdit').click();
      return { title: $('makeTitle').textContent, save: $('btnMadeSave').textContent, name: $('madeName').value, history: $('makeHistory').textContent }; });
    await page.evaluate(() => { $('makeRequest').value = '덜'; $('btnMakeAgain').click(); });
    await said('시안을 재생');
    await page.evaluate(() => { $('makeState').textContent = ''; $('btnMadeSave').click(); });
    await said('저장했습니다');
    await page.waitForFunction(() => $('btnTrash').textContent === '휴지통 1');
    out.over = await page.evaluate(() => ({ cards: cards(), trash: $('btnTrash').textContent, less: Math.max(...Object.values(kept2)[0].tracks.elbowR.map((k) => k[1])) === 100 }));
    await page.evaluate(() => $('btnMadeTrash').click());
    await said('옮겼습니다');
    out.binned = await page.evaluate(() => ({ cards: cards(), trash: $('btnTrash').textContent, playing }));
    await page.evaluate(() => { $('btnTrash').click(); document.querySelector('#trashList [data-do="restore"]').click(); });
    await said('복구했습니다');
    out.back = await page.evaluate(() => ({ cards: cards(), trash: $('btnTrash').textContent }));
    // a motion of the page's own with nothing changed over it is itself; its channels as told to the AI (a few keys) follow its
    // joints, some degrees off in the middle of the quickest swings
    out.same = await page.evaluate(() => { const bad = []; let n = 0, told_ = 0;
      const d = (a, b) => Math.max(...BONES.map((x) => Math.abs(normAng((a.angles[x] || 0) - (b.angles[x] || 0)))));
      for (const [k, m] of Object.entries(MOTIONS)) { if (!m.tracks || m.group === 'made') continue; n++;
        const told = channelsOf(m), made = (tracks) => madeMotion({ base: k, label: '', frames: m.frames, face: told.face, over: told.over, tracks });
        const plain = made({}), all = made(told.tracks), f = Math.floor(m.frames * 0.4);
        const off = Math.max(...Array.from({ length: m.frames + 1 }, (_, i) => d(trackState(m, i), trackState(all, i))));
        if (JSON.stringify(motionAt(m, f)) !== JSON.stringify(motionAt(plain, f)) || rigSvg(motionAt(m, f)) !== rigSvg(motionAt(plain, f)) ) bad.push(k); told_ = Math.max(told_, off); }
      return { n, bad, told: told_ < 15 }; });
    // 편집 of one: only what the answer changes, its face, order and joints' offsets kept; twice as long, all of it stretched
    out.laid = await page.evaluate(() => { const b = MOTIONS.auto_celebrate, told = channelsOf(b), n = b.frames * 2;
      const m = madeMotion({ base: 'auto_celebrate', label: '', frames: n, face: told.face, over: told.over, tracks: { head: [[0, 0], [n / 2, 9], [n, 0]] } });
      const a = trackState(b, 30), c = trackState(m, 60);
      return [trackState(m, n / 2).angles.head, Math.abs(a.angles.upperL - c.angles.upperL) < 0.5, Math.abs(a.root.move[1] - c.root.move[1]) < 0.5, m.studioFace === b.studioFace, m.raised.length === b.raised.length]; });
    await page.evaluate(() => { play('auto_celebrate'); $('btnMadeEdit').click(); });
    out.ownBefore = await page.evaluate(() => ({ title: $('makeTitle').textContent, save: [$('btnMadeSave').textContent, $('btnMadeSave').disabled, $('btnMadeSaveNew').hidden], picked }));
    await page.evaluate(() => { $('makeState').textContent = ''; $('makeRequest').value = '팔을 덜'; $('btnMakeAgain').click(); });
    await said('시안을 재생');
    await page.evaluate(() => { window.askedWith = made.base; document.querySelector('#makeHistory button').click(); });
    out.ownOrigin = await page.evaluate(() => [picked, $('btnMadeSave').disabled]);
    await page.evaluate(() => { document.querySelectorAll('#makeHistory button')[1].click(); $('makeState').textContent = ''; $('btnMadeSave').click(); });
    await said('저장했습니다');
    out.ownSaved = await page.evaluate(() => { const r = Object.values(kept2).find((x) => x.base); return [r.base, r.label, Object.keys(r.tracks).sort(), !!MOTIONS.auto_celebrate, picked === r.name, cards()]; });
    // 연출안: read, a choice picked, a comment answered by 다시 다듬기 (what has none stays as left), an item out, made as it stands
    await page.evaluate(() => { $('btnNewMotion').click(); $('makeState').textContent = ''; $('makeRequest').value = '<i>인사</i>'; $('btnPlan').click(); });
    await said('연출안을 확인');
    const card = () => page.evaluate(() => ({ items: [...document.querySelectorAll('.plan-item')].map((e) => [e.querySelector('b').textContent, e.classList.contains('removed'), [...e.querySelectorAll('.plan-badge')].map((b) => b.textContent).join()]),
      picked: $('planCard').querySelector('.plan-rd.on b')?.textContent, off: ['refine', 'make'].map((d) => $('planCard').querySelector(`[data-do="${d}"]`).disabled), tags: $('planCard').querySelectorAll('i').length }));
    out.plan = await card();
    await page.evaluate(() => { const at = (i, s) => document.querySelector(`.plan-item[data-i="${i}"] ${s}`); at(1, 'input[value="1"]').click(); at(2, '[data-do="comment"]').click();
      const t = at(2, 'textarea'); t.value = '더 높이'; t.dispatchEvent(new Event('input')); $('makeState').textContent = ''; $('planCard').querySelector('[data-do="refine"]').click(); });
    await said('연출안을 확인');
    out.refined = await card();
    out.arms = await page.evaluate(() => document.querySelector('.plan-item[data-i="2"] > div:nth-child(2)').textContent);
    await page.evaluate(() => document.querySelector('.plan-item[data-i="1"] [data-do="remove"]').click());
    await page.reload();
    await page.waitForFunction(() => $('btnDraftOpen').offsetHeight, { timeout: 30000 });
    await page.evaluate(() => { $('btnDraftOpen').click(); });
    out.keptPlan = await card();
    await page.evaluate(() => { $('makeState').textContent = ''; $('planCard').querySelector('[data-do="make"]').click(); });
    await said('시안을 재생');
    out.planMade = await page.evaluate(() => [picked, made.versions.length, !$('planCard').hidden]);
    // 베이스 picked there: the same screen on that motion, the request kept
    out.base = await page.evaluate(() => { window.confirm = () => true; $('makeBase').value = 'auto_celebrate'; $('makeBase').dispatchEvent(new Event('change'));
      return [$('makeTitle').textContent, $('makeRequest').value, picked, $('planCard').hidden, $('makeBase').value]; });
    // 첨부: a picture, a Lottie and a moving GIF dropped, what is none refused; said in the request, sent, kept with the version and over a reload
    await page.evaluate(async () => {
      const c = Object.assign(document.createElement('canvas'), { width: 3000, height: 1500 }); c.getContext('2d').fillRect(0, 0, 900, 900);
      const png = await new Promise((ok) => c.toBlob(ok));
      const rect = { ty: 4, ip: 0, op: 30, st: 0, ks: { p: { a: 1, k: [{ t: 0, s: [10, 50], i: { x: 1, y: 1 }, o: { x: 0, y: 0 } }, { t: 30, s: [90, 50] }] } },
        shapes: [{ ty: 'gr', it: [{ ty: 'rc', p: { a: 0, k: [0, 0] }, s: { a: 0, k: [20, 20] }, r: { a: 0, k: 0 } }, { ty: 'fl', c: { a: 0, k: [1, 0, 0, 1] }, o: { a: 0, k: 100 } }, { ty: 'tr', p: { a: 0, k: [0, 0] }, a: { a: 0, k: [0, 0] }, s: { a: 0, k: [100, 100] }, r: { a: 0, k: 0 }, o: { a: 0, k: 100 } }] }] };
      const gif = Uint8Array.from(atob('R0lGODlhAQABAPAAAP8AAAAAACH5BAAKAAAALAAAAAABAAEAAAICRAEAIfkEAAoAAAAsAAAAAAEAAQAAAgJEAQA7'), (x) => x.charCodeAt(0));
      const dt = new DataTransfer();
      for (const [b, n, t] of [[png, '<b>포즈</b>.png', 'image/png'], [JSON.stringify({ v: '5', w: 100, h: 100, ip: 0, op: 30, fr: 30, layers: [rect] }), '걷기.json', 'application/json'], [gif, 'g.gif', 'image/gif'], ['{}', '빈.json', 'application/json'], ['x', 'a.mp4', 'video/mp4']]) dt.items.add(new File([b], n, { type: t }));
      for (const type of ['dragover', 'drop']) { const e = new DragEvent(type, { dataTransfer: dt, bubbles: true, cancelable: true }); $('makeHistory').dispatchEvent(e);
        if (type === 'dragover') window.over = [e.defaultPrevented, document.body.classList.contains('ref-over')]; }
    });
    await page.waitForFunction(() => /a.mp4/.test($('refSays').textContent), { timeout: 30000 });
    out.refs = await page.evaluate(async () => { const size = async (x) => { const i = new Image(); i.src = `data:${x.mediaType};base64,${x.data}`; await i.decode(); return [i.width, i.height]; };
      const red = async (x, w, h) => { const i = new Image(); i.src = `data:${x.mediaType};base64,${x.data}`; await i.decode(); const c = Object.assign(document.createElement('canvas'), { width: i.width, height: i.height }), g = c.getContext('2d'); g.drawImage(i, 0, 0);
        return [0, 1, 2].map((k) => { const d = g.getImageData(k * 512, 24, 512, 512).data; let sum = 0, n = 0; for (let p = 0; p < d.length; p += 4) if (d[p] > 200 && d[p + 1] < 80) { sum += (p / 4) % 512; n++; } return n ? sum / n : -1; }); };
      const xs = await red(made.refs[1]);
      return { over, names: made.refs.map((x) => x.name), sizes: await Promise.all(made.refs.map(size)), moves: xs[0] >= 0 && xs[0] < xs[1] && xs[1] < xs[2], text: made.refs[1].text, says: $('refSays').textContent.split('\n').length, tags: $('refChips').querySelectorAll('b').length, off: document.body.classList.contains('ref-over') }; });
    await page.evaluate(() => { $('makeRequest').value = '손 흔들기 @이미지9'; $('btnMakeAgain').click(); });
    out.gone = await page.evaluate(() => [$('makeState').textContent, making]);
    await page.evaluate(() => { const t = $('makeRequest'); t.value = '이렇게'; t.setSelectionRange(3, 3); $('refChips').querySelector('button').click();
      const real = window.fetch; window.fetch = async (u, o) => { if (/create/.test(u)) await new Promise((ok) => setTimeout(ok, 700)); return real(u, o); }; window.made0 = made.versions.length; $('btnMakeAgain').click(); });
    out.going = await page.evaluate(() => [$('makeRequest').value, !!$('makeProgress').offsetHeight, $('makeDoing').textContent, /초$/.test($('makeSecs').textContent), $('makeHistory').querySelector('.now')?.textContent]);
    out.goingList = await page.evaluate(() => { $('btnMakeBack').click(); return [!!$('maker').offsetHeight, !!$('makeProgress').offsetHeight]; });
    await said('시안이 완성');
    await page.reload();
    await page.waitForFunction(() => $('btnDraftOpen').offsetHeight, { timeout: 30000 });
    // (a second from the first, then one more from the first again: each says which it goes on from, the way to the one picked marked)
    for (let i = 0; i < 2; i++) { await page.evaluate(() => { if (!makerOpen()) $('btnDraftOpen').click(); made.at = 0; showMade(); $('makeState').textContent = ''; $('makeRequest').value = '덜'; $('btnMakeAgain').click(); }); await said('시안을 재생'); }
    out.linked = await page.evaluate(() => ({ done: !$('makeProgress').offsetHeight, about: made.versions[0].motion.about, refs: made.refs.length, from: $('makeFrom').textContent,
      rows: [...document.querySelectorAll('#makeHistory .was')].map((b) => [b.querySelector('.from')?.textContent || '', b.classList.contains('linked'), b.classList.contains('way')]) }));
    // a link: what the studio says is there, attached; one it cannot read said
    out.link = await page.evaluate(async () => { const real = window.fetch; window.fetch = async (u, o) => (/link/.test(u) ? new Response(JSON.stringify({ kind: 'page', title: '<i>걷기</i>', text: '느리게' })) : real(u, o));
      $('refUrl').value = 'https://example.com/a'; await $('btnRefUrl').onclick(); window.fetch = real; const x = made.refs.at(-1), got = [x.name, x.title, x.text, $('refUrl').value, $('refChips').querySelectorAll('i').length];
      $('refUrl').value = 'http://127.0.0.1/a'; await $('btnRefUrl').onclick(); return [...got, $('refSays').textContent, $('refUrl').value]; });
    console.log(JSON.stringify(out));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
