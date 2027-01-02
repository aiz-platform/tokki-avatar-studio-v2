// 말로 모션 만들기 on the v2 motions' page: made, changed, kept over a reload, saved; and the channels as the page's tracks.
// usage: node tests/viewer_motion_v2.js <url of rig_test/index.html?view=motions>
const puppeteer = require('../tools/node_modules/puppeteer-core');
(async () => {
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  try {
    const page = await browser.newPage(), errors = [], out = { errors };
    page.on('pageerror', (e) => errors.push(e.message));
    const said = (re) => page.waitForFunction((s) => new RegExp(s).test(document.getElementById('makeState').textContent), { timeout: 30000 }, re);
    await page.goto(process.argv[2]);
    await page.waitForFunction(() => /휴지통 0/.test($('btnTrash').textContent), { timeout: 30000 });
    out.screen = await page.evaluate(() => { const seen = (id) => !!$(id).offsetHeight, list = [seen('maker'), seen('motionBtns')];
      $('btnNewMotion').click(); return [list, [seen('maker'), seen('motionBtns')], $('makeTitle').textContent, $('btnMadeSave').disabled]; });
    // (an empty record: the box right under its hint, not pushed down)
    out.emptyGap = await page.evaluate(() => [Math.round($('makeComposer').getBoundingClientRect().top - $('btnMakeBack').getBoundingClientRect().bottom), $('makeThread').offsetHeight,
      (() => { const d = $('makeHistory').querySelector('.empty .dot')?.getBoundingClientRect(), t = $('makeHistory').querySelector('.empty .note').getBoundingClientRect(), l = document.querySelector('label.maker-label[for="makeBase"]').getBoundingClientRect().left;
        const c = getComputedStyle($('makeHistory').querySelector('.empty .dot'));
        return d ? [Math.round(d.left - l), t.left > d.right, Math.abs((d.top + d.bottom) / 2 - (t.top + t.bottom) / 2) < 2, Math.round(d.width), c.backgroundColor === getComputedStyle($('makeHistory').querySelector('.empty .note')).color] : null; })()]);
    await page.evaluate(() => { $('makeRequest').value = '손 흔들어 줘'; $('btnMake').click(); });
    await said('시안을 재생');
    await page.evaluate(() => { $('makeState').textContent = ''; $('makeRequest').value = '덜'; $('btnMake').click(); });
    await said('시안을 재생');
    out.draft = await page.evaluate(() => ({ playing, group: !!document.querySelector('[data-m="draft"]'), face: MOTIONS.draft.studioFace,
      kept: workTexts.has(made.id), again: Math.max(...madeNow().tracks.elbowR.map((k) => k[1])) === 100,
      history: [...document.querySelectorAll('#makeHistory .trow')].map((r) => [r.querySelector('.ver span').textContent, r.querySelector('.ver').getAttribute('aria-pressed'), r.style.paddingLeft]),
      box: $('makeRequest').value, thread: [...document.querySelectorAll('#makeThread .ask')].map((e) => e.textContent) }));
    out.first = await page.evaluate(() => { document.querySelector('#makeHistory .ver').click(); const v = Math.max(...madeNow().tracks.elbowR.map((k) => k[1]));
      const thread = document.querySelectorAll('#makeThread .ask').length;
      document.querySelectorAll('#makeHistory .ver')[1].click(); $('btnMakeBack').click(); return [v, thread, !!$('maker').offsetHeight, $('btnWorks').textContent]; });
    const openWork = () => page.evaluate(() => { $('btnWorks').click(); document.querySelector('#worksList .work').click(); });
    // (the studio has it, this browser no more: another port, as the app's each time it is started, lists it too)
    out.server = await page.evaluate(async () => { await sending; await new Promise((ok) => setTimeout(ok, 50));
      return [(await api('/api/motion-v2/works')).map((w) => w.versions.length), Object.keys(localStorage).filter((k) => k.startsWith('pose-rig-lab.')).length]; });
    await page.reload();
    await page.waitForFunction(() => works.length && $('btnWorks').offsetHeight, { timeout: 30000 });
    // (one brought in while the page is open: listed with no reload, and opened to go on with)
    out.broughtIn = await page.evaluate(async () => { const w = { ...JSON.parse([...workTexts.values()][0]), id: 'broughtin1', title: '받은 작업', touched: 1 };
      await api('/api/motion-v2/works', { do: 'keep', work: w }); await refreshMade();
      $('btnWorks').click(); const rows = [...document.querySelectorAll('#worksList .work b')].map((b) => b.textContent);
      document.querySelector('#worksList .work[data-id="broughtin1"]').click(); const got = [rows, made.id, liveOf(made).length, playing]; dropMade(); closeMaker(); await sending;
      return [...got, (await api('/api/motion-v2/works')).length]; });
    await openWork();
    const text = await page.evaluate(() => [...workTexts.values()][0]);
    out.reloaded = await page.evaluate(() => ({ about: document.querySelector('#makeThread .ver-card.on .says')?.textContent, playing, list: $('worksList').hidden }));
    await page.evaluate(() => { $('madeName').value = '<b>인사</b>'; $('btnMadeSave').click(); });
    await said('저장했습니다');
    out.saved = await page.evaluate(() => { const b = document.querySelector('#motionBtns button[data-m]');
      return { first: b.querySelector('b').textContent, bold: b.querySelectorAll('b b').length, group: document.querySelector('.motion-group').textContent,
               playing, kept: works.length + Object.keys(localStorage).filter((k) => k.startsWith('pose-rig-lab.motion-work.')).length }; });
    // another work opened while one is being saved: that one stays, open; the one saved is gone
    out.meanwhile = await page.evaluate(async (text) => {
      const ids = ['saving0001', 'another001'], real = api;
      for (const id of ids) await real('/api/motion-v2/works', { do: 'keep', work: { ...JSON.parse(text), id, touched: 1 } });
      await refreshMade();
      api = async (path, body) => (path.endsWith('/save') ? (await new Promise((ok) => setTimeout(ok, 100)), { name: 'm2_none', label: '' }) : real(path, body));  // (nothing kept: the rest as it was)
      openMaker(readWork(ids[0]));
      const saving = saveMade(null);
      openMaker(readWork(ids[1])); await saving; await sending; api = real;
      const got = [made?.id, makerOpen(), works.map((w) => w.id), (await api('/api/motion-v2/works')).map((w) => w.id)];
      if (made) dropMade(); closeMaker(); await sending; return got;
    }, text);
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
    // a foot turned to the side: every shoe and sock has a side (none: those without), at rest the drawing with no such track, turned
    // another one (still: those that stay), the toe to the way it goes; a one-piece outfit's own shoes too (own)
    out.side = await page.evaluate(() => {
      const track = (v) => [[0, 0], [10, v], [20, v], [30, 0]], plain = (s) => s.replace(/(id="|url\(#|href="#)[^")]*/g, '$1');
      const make = (v) => madeMotion({ label: '', frames: 30, face: '', over: '', tracks: v ? { footL: track(v), footR: track(v) } : { head: track(0) } });
      const [none, right, left] = [0, 1, -1].map(make), draw = (m, f) => plain(rigSvg(motionState(m, f)));
      const pairs = [...Object.keys(SHOES_V2), ...Object.keys(SOCKS_V2)].filter((id) => !id.includes('/setup')), was = [$('outfitShoes').value, $('outfitSocks').value];
      const wear1 = (id) => { $('outfitShoes').value = id.startsWith('socks/') ? 'none' : id; $('outfitSocks').value = id.startsWith('socks/') ? id : ''; };
      const got = { none: [...pairs, ...Object.keys(SHOES_V2)].filter((id) => !FEET_SIDE[id]), same: true, still: [], mirrored: [] };
      for (const id of ['', ...pairs]) {
        wear1(id);
        const front = draw(none, 15), side = draw(right, 15);
        if (!id || id === pairs.at(-1)) got.same &&= draw(right, 0) === draw(none, 0) && draw(right, 30) === draw(none, 30);
        if (side === front) got.still.push(id);
        if (side === draw(left, 15)) got.mirrored.push(id);
      }
      const own = Object.keys(SHOES_V2).find((id) => id.includes('/setup'));
      wear1(own); got.own = draw(right, 15) !== draw(none, 15);
      [$('outfitShoes').value, $('outfitSocks').value] = was;
      return got;
    });
    await page.reload();
    await page.waitForFunction(() => document.querySelector('[data-m^="m2_"]'), { timeout: 30000 });
    out.after = await page.evaluate(() => document.querySelectorAll('[data-m^="m2_"]').length);
    // a kept one changed and saved over, put in the trash and back; a built-in one has neither button
    const cards = () => document.querySelectorAll('[data-m^="m2_"]').length;
    await page.evaluate(`window.cards = ${cards}`);
    out.code = await page.evaluate(() => { play('st_wave'); return [$('btnMadeEdit').hidden, $('btnMadeTrash').hidden]; });
    // (the bar's order; the row of poses has no channels to change)
    out.bar = await page.evaluate(() => { play('poses'); return [[...document.querySelectorAll('.export-bar > button, .export-pick > button')].map((b) => b.id), $('btnMadeEdit').hidden]; });
    // (운동 · 춤 and 시험 샘플 are the 리깅 테스트's: no card, no base)
    out.groups = await page.evaluate(() => [...document.querySelectorAll('#motionBtns .motion-group')].map((e) => e.textContent));
    // 출시에 넣기: checked in the outfits first, then watched to the end; and back: said over the bar
    await page.evaluate(() => { document.querySelector('[data-m^="m2_"]').click(); window.wornBefore = wornIs(); $('btnMadeRelease').click(); });
    await page.waitForFunction(() => document.querySelector('#relPlay svg') || document.querySelector('#relBody .failed'), { timeout: 60000 });
    out.gate = await page.evaluate(() => ({ outfits: $('relBody').firstElementChild.textContent, before: [$('relIn').disabled, document.querySelector('[data-ok="watched"]').disabled] }));
    await page.waitForFunction(() => !document.querySelector('[data-ok="watched"]').disabled, { timeout: 60000 });
    Object.assign(out.gate, await page.evaluate(() => { document.querySelector('[data-ok="watched"]').click();
      return { after: $('relIn').disabled, drawn: [...document.querySelectorAll('#relPlay svg')].filter((s) => s.innerHTML.length > 1000).length, worn: wornIs() === window.wornBefore }; }));
    out.release = await page.evaluate(async () => { document.querySelector('[data-m^="m2_"]').click(); const says = [];
      for (const word of ['추가했습니다', '뺐습니다']) { $(word === '뺐습니다' ? 'btnMadeRelease' : 'relIn').click(); for (let i = 0; i < 100 && !$('barToast').textContent.includes(word); i++) await new Promise((r) => setTimeout(r, 50));
        says.push([$('barToast').textContent.replace(/「.*」/, '「」'), $('barToast').classList.contains('on'), $('btnMadeRelease').textContent, $('exportAll').textContent.includes('「출시에 넣기」')]); }
      play('st_wave'); says.push([$('exportAll').hidden, $('exportAll').textContent.includes('「출시에 넣기」')]);
      play('poses'); says.push([$('exportAll').hidden]); return says; });
    out.edit = await page.evaluate(() => { document.querySelector('[data-m^="m2_"]').click(); $('btnMadeEdit').click();
      return { title: $('makeTitle').textContent, save: $('btnMadeSave').textContent, name: $('madeName').value, history: $('makeHistory').querySelector('.ver span').textContent }; });
    await page.evaluate(() => { $('makeRequest').value = '덜'; $('btnMake').click(); });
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
    out.walk = await page.evaluate(() => { const [l, r] = [MOTIONS.walk_left, MOTIONS.walk_right], near = (a, b) => Math.abs(a - b) < 0.02, angles = (m, f) => motionState(m, f).angles, other = (b) => b.replace(/[LR]$/, (x) => (x === 'L' ? 'R' : 'L'));
      const all = [[l, r], ...['skirt', 'long'].map((k) => [l.fits[k], r.fits[k]])], frames = Array.from({ length: l.frames + 1 }, (_, f) => f);
      const kept = madeMotion({ base: 'walk_left', label: '', frames: l.frames, face: '', over: '', tracks: { head: [[0, 0], [30, 5], [l.frames, 0]] } });
      const rounds = [1, 2, 3, 4].map((i) => WALK.out + WALK.round * i), foot = (m, f, sd) => apply(worlds(trackState(m, f), true)['calf' + sd], [RIG.pivots['calf' + sd][0], FLOOR_Y])[0];
      return { rest: all.flat().every((m) => [0, m.frames].every((f) => BONES.every((b) => near(angles(m, f)[b] || 0, down.angles[b] || 0)) && near(motionState(m, f).root.move[0], 0))),
        mirror: all.every(([a, b]) => frames.every((f) => BONES.every((x) => Math.abs((angles(a, f)[x] || 0) + (angles(b, f)[other(x)] || 0)) < 0.1))),
        floor: all.flat().every((m) => lowest(m).every((low, f) => low + curve(m.tracks.ry, f) <= FLOOR_Y + 0.02)), fits: Object.keys(l.fits), round: rounds.every((f) => all.flat().every((m) => BONES.every((b) => near(angles(m, f)[b] || 0, angles(m, WALK.out)[b] || 0))) && Object.values(l.faceTracks).every((k) => Math.abs(curve(k, f) - curve(k, WALK.out)) < 0.05)),
        stands: Array.from({ length: WALK.round }, (_, u) => WALK.out + u).every((f) => { const sd = f < WALK.out + WALK.round / 2 ? 'R' : 'L'; return near(foot(l, f + 1, sd) - foot(l, f, sd), WALK.way[''] / WALK.round); }),
        kept: [!!kept.ownFace, kept.effects.length, Object.keys(kept.fits)] }; });
    // 편집 of one: only what the answer changes, its face, order and joints' offsets kept; twice as long, all of it stretched
    out.laid = await page.evaluate(() => { const b = MOTIONS.auto_celebrate, told = channelsOf(b), n = b.frames * 2;
      const m = madeMotion({ base: 'auto_celebrate', label: '', frames: n, face: told.face, over: told.over, tracks: { head: [[0, 0], [n / 2, 9], [n, 0]] } });
      const a = trackState(b, 30), c = trackState(m, 60);
      return [trackState(m, n / 2).angles.head, Math.abs(a.angles.upperL - c.angles.upperL) < 0.5, Math.abs(a.root.move[1] - c.root.move[1]) < 0.5, m.studioFace === b.studioFace, m.raised.length === b.raised.length]; });
    await page.evaluate(() => { play('auto_celebrate'); $('btnMadeEdit').click(); });
    out.ownBefore = await page.evaluate(() => ({ title: $('makeTitle').textContent, save: [$('btnMadeSave').textContent, $('btnMadeSave').disabled, $('btnMadeSaveNew').hidden], picked }));
    await page.evaluate(() => { $('makeState').textContent = ''; $('makeRequest').value = '팔을 덜'; $('btnMake').click(); });
    await said('시안을 재생');
    await page.evaluate(() => { window.askedWith = made.base; document.querySelector('#makeHistory .ver').click(); });
    out.ownOrigin = await page.evaluate(() => [picked, $('btnMadeSave').disabled]);
    await page.evaluate(() => { document.querySelectorAll('#makeHistory .ver')[1].click(); $('makeState').textContent = ''; $('btnMadeSave').click(); });
    await said('저장했습니다');
    out.ownSaved = await page.evaluate(() => { const r = Object.values(kept2).find((x) => x.base); return [r.base, r.label, Object.keys(r.tracks).sort(), !!MOTIONS.auto_celebrate, picked === r.name, cards()]; });
    // 연출안: read, a choice picked, a comment answered by 다시 다듬기 (what has none stays as left), an item out, made as it stands
    await page.evaluate(() => { $('btnNewMotion').click(); $('makeState').textContent = ''; $('makeRequest').value = '<i>인사</i>'; $('btnPlan').click(); });
    await said('연출안을 확인');
    const card = () => page.evaluate(() => ({ items: [...$('planCard').querySelectorAll('.plan-row')].map((e) => [e.querySelector('.t').textContent, e.classList.contains('removed'),
        [...e.querySelectorAll('.plan-badge')].map((b) => b.textContent).join()]),
      picked: $('planCard').querySelector('.plan-chips button[aria-pressed="true"]')?.textContent, off: ['refine', 'make'].map((d) => $('planCard').querySelector(`[data-do="${d}"]`).disabled), tags: $('planCard').querySelectorAll('i').length,
      read: $('planCard').textContent.includes('가짜 연결'), details: $('planCard').querySelectorAll('li').length, box: $('makeRequest').value }));
    out.plan = await card();
    out.planMore = await page.evaluate(() => { document.querySelector('#planCard [data-do="more"]')?.click(); return $('planCard').querySelectorAll('li').length > 0; });
    await page.evaluate(() => { const at = (i, s) => document.querySelector(`#planCard .plan-row[data-i="${i}"] ${s}`); at(1, '.plan-chips button[data-k="1"]').click(); at(2, '[data-do="comment"]').click();
      const t = at(2, 'textarea'); t.value = '더 높이'; t.dispatchEvent(new Event('input')); $('makeState').textContent = ''; $('planCard').querySelector('[data-do="refine"]').click(); });
    await said('연출안을 확인');
    out.refined = await card();
    out.arms = await page.evaluate(() => document.querySelector('#planCard .plan-row[data-i="2"] .s').childNodes[0].textContent);
    await page.evaluate(() => document.querySelector('#planCard .plan-row[data-i="1"] [data-do="remove"]').click());
    await page.reload();
    await page.waitForFunction(() => works.length && $('btnWorks').offsetHeight, { timeout: 30000 });
    await openWork();
    out.keptPlan = await card();
    await page.evaluate(() => { $('makeState').textContent = ''; $('planCard').querySelector('[data-do="make"]').click(); });
    await said('시안을 재생');
    out.planMade = await page.evaluate(() => [picked, made.versions.length, !!$('planCard'), !!made.versions[0].plan, !!document.querySelector('#makeThread .plan.past.folded'),
      !!document.querySelector('#makeThread .ver-card.on [data-do="replan"]'), !!$('makeHistory').querySelector('.ver').textContent.includes('연출안')]);
    // 연출안 고치기: the card back as it was made from, at the end of the record; closed again
    out.replan = await page.evaluate(() => { document.querySelector('#makeThread [data-do="replan"]').click(); const back = [...$('planCard').querySelectorAll('.plan-row.removed')].length;
      $('planCard').querySelector('[data-do="close"]').click(); return [back, !!$('planCard')]; });
    // 베이스 picked there: the same screen on that motion, the request kept (a new work; the one before stays in 작업 내역)
    out.base = await page.evaluate(() => { window.confirm = () => true; $('makeRequest').value = '<i>인사</i>'; $('makeRequest').dispatchEvent(new Event('input')); $('makeBase').value = 'auto_celebrate'; $('makeBase').dispatchEvent(new Event('change'));
      return [$('makeTitle').textContent, $('makeRequest').value, picked, !!$('planCard'), $('makeBase').value, works.length]; });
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
        if (type === 'dragover') { const d = $('refDrop').getBoundingClientRect(), c = $('makeComposer').getBoundingClientRect();
          window.over = [e.defaultPrevented, document.body.classList.contains('ref-over'), ['top', 'bottom', 'left', 'right'].every((k) => Math.abs(d[k] - c[k]) <= 2)]; } }  // (over the input, its border within a pixel or two as it is drawn)
    });
    await page.waitForFunction(() => /a.mp4/.test($('refSays').textContent), { timeout: 30000 });
    out.refs = await page.evaluate(async () => { const size = async (x) => { const i = new Image(); i.src = `data:${x.mediaType};base64,${x.data}`; await i.decode(); return [i.width, i.height]; };
      const red = async (x, w, h) => { const i = new Image(); i.src = `data:${x.mediaType};base64,${x.data}`; await i.decode(); const c = Object.assign(document.createElement('canvas'), { width: i.width, height: i.height }), g = c.getContext('2d'); g.drawImage(i, 0, 0);
        return [0, 1, 2].map((k) => { const d = g.getImageData(k * 512, 24, 512, 512).data; let sum = 0, n = 0; for (let p = 0; p < d.length; p += 4) if (d[p] > 200 && d[p + 1] < 80) { sum += (p / 4) % 512; n++; } return n ? sum / n : -1; }); };
      const xs = await red(made.refs[1]);
      return { over, names: made.refs.map((x) => x.name), sizes: await Promise.all(made.refs.map(size)), moves: xs[0] >= 0 && xs[0] < xs[1] && xs[1] < xs[2], text: made.refs[1].text, says: $('refSays').textContent.split('\n').length, tags: $('refChips').querySelectorAll('b').length, off: document.body.classList.contains('ref-over'),
      box: $('makeRequest').value, blue: [...$('makeRequestShow').querySelectorAll('.mention')].map((e) => [e.textContent, getComputedStyle(e).color === getComputedStyle($('btnMake')).backgroundColor]),
      shown: $('makeRequestShow').textContent.trim() === $('makeRequest').value.trim(), clear: getComputedStyle($('makeRequest')).color }; });
    // (dropped on an empty box: the mention first; the box written in again shows it)
    out.dropEmpty = await page.evaluate(async () => { const t = $('makeRequest'), was = t.value; t.value = ''; const dt = new DataTransfer();
      dt.items.add(new File(['{"v":"5","w":10,"h":10,"ip":0,"op":10,"fr":10,"layers":[]}'], '빈 장면.json', { type: 'application/json' }));
      made.refs.splice(3); const said = $('refSays').textContent; document.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true }));
      await new Promise((ok) => { const w = () => (!attaching && made.refs.length > 3 ? ok() : setTimeout(w, 50)); w(); }); await new Promise((ok) => setTimeout(ok, 50)); $('refSays').textContent = said;
      const got = [t.value, $('makeRequestShow').querySelectorAll('.mention').length]; made.refs.splice(3); t.value = was; return got; });
    // (the 파일 button and a paste mention theirs the same way)
    out.pickPaste = await page.evaluate(async () => { const t = $('makeRequest'), was = t.value, said = $('refSays').textContent, done = () => new Promise((ok) => { const w = () => (!attaching ? ok() : setTimeout(w, 50)); setTimeout(w, 50); });
      const file = (n) => { const dt = new DataTransfer(); dt.items.add(new File(['{"v":"5","w":10,"h":10,"ip":0,"op":10,"fr":10,"layers":[]}'], n, { type: 'application/json' })); return dt; };
      made.refs.splice(3); t.value = ''; $('refFile').files = file('고른.json').files; $('refFile').dispatchEvent(new Event('change')); await done(); const picked = t.value;
      made.refs.splice(3); t.value = '붙여'; t.dispatchEvent(new ClipboardEvent('paste', { clipboardData: file('붙인.json'), bubbles: true, cancelable: true })); await done(); const pasted = t.value;
      made.refs.splice(3); t.value = was; $('refSays').textContent = said; return [picked, pasted]; });
    await page.evaluate(() => { $('makeRequest').value = '손 흔들기 @이미지9'; $('btnMake').click(); });
    out.gone = await page.evaluate(() => [$('makeState').textContent, !!going]);
    await page.evaluate(() => { const t = $('makeRequest'); t.value = '이렇게'; t.setSelectionRange(3, 3); $('refChips').querySelector('button').click();
      const real = window.fetch; window.fetch = async (u, o) => { if (/create/.test(u)) await new Promise((ok) => setTimeout(ok, 700)); return real(u, o); }; window.made0 = made.versions.length; $('btnMake').click(); });
    out.going = await page.evaluate(() => [$('makeRequest').value, document.querySelector('#makeThread .ver-card.pending b')?.textContent, /초$/.test(document.querySelector('#makeThread .going-secs').textContent),
      $('makeHistory').querySelector('.ver.pending span')?.textContent, $('btnStop').hidden, $('btnMake').hidden, $('btnPlan').disabled, /시안 1 만드는 중 · \d+초/.test($('makeState').textContent)]);
    out.goingList = await page.evaluate(() => { $('btnMakeBack').click(); $('btnWorks').click(); const row = document.querySelector('#worksList .work');
      const got = [!!$('maker').offsetHeight, !!$('btnWorks').querySelector('.spin'), row.querySelector('.ws').textContent.includes('시안 1 만드는 중'), row.querySelector('.trash').disabled];
      document.body.click(); return [...got, $('worksList').hidden]; });
    await said('시안이 완성');
    await page.reload();
    await page.waitForFunction(() => works.length && $('btnWorks').offsetHeight, { timeout: 30000 });
    // (a second from the first, then one more from the first again: each says which it goes on from, the way to the one picked marked)
    for (let i = 0; i < 2; i++) { await page.evaluate(() => { if (!makerOpen()) { $('btnWorks').click(); document.querySelector('#worksList .work').click(); } made.at = 0; showMade(); $('makeState').textContent = ''; $('makeRequest').value = '덜'; $('btnMake').click(); }); await said('시안을 재생'); }
    out.anew = await page.evaluate(() => { const work = made, keep = keepWork, m = made.versions[0].motion; keepWork = () => {};
      made = newWork({ versions: [1, 2, 3].map((n) => ({ n, from: n - 1 || null, request: 'r', motion: m, fixes: [] })), at: 2 }); showMade();
      const seg = () => [...$('makeFrom').querySelectorAll('button')].map((b) => [b.textContent, b.ariaPressed]), press = (d) => $('makeFrom').querySelector(`[data-do="${d}"]`).click(), out = [seg()];
      press('fresh'); out.push(seg(), fromNow(), $('makeThread').textContent, $('makeHistory').querySelectorAll('.ver').length); press('on'); out.push(made.at, $('makeHistory').querySelectorAll('.ln.cv').length);
      made = work; showMade(); keepWork = keep; return out; });
    out.linked = await page.evaluate(() => ({ done: !document.querySelector('.ver-card.pending'), about: made.versions[0].motion.about, refs: made.refs.length, from: $('makeFrom').textContent,
      thread: document.querySelectorAll('#makeThread .ask').length, bends: [$('makeHistory').querySelectorAll('.ln.cv').length, $('makeHistory').querySelectorAll('.ln.cv.way').length],
      rows: [...document.querySelectorAll('#makeHistory .trow')].map((r) => [r.querySelector('.ver span').textContent, r.style.paddingLeft, r.querySelector('.dot').classList.contains('way')]) }));
    // a link: what the studio says is there, attached; one it cannot read said
    out.link = await page.evaluate(async () => { const real = window.fetch; window.fetch = async (u, o) => (/link/.test(u) ? new Response(JSON.stringify({ kind: 'page', title: '<i>걷기</i>', text: '느리게' })) : real(u, o));
      $('refUrl').value = 'https://example.com/a'; await $('btnRefUrl').onclick(); window.fetch = real; const x = made.refs.at(-1), got = [x.name, x.title, x.text, $('refUrl').value, $('refChips').querySelectorAll('i').length];
      $('refUrl').value = 'http://127.0.0.1/a'; await $('btnRefUrl').onclick(); return [...got, $('refSays').textContent, $('refUrl').value]; });
    // 중지: let go at once, the work as it was before it (the words back in the box), the answer thrown away when it comes
    await page.evaluate(() => { $('makeState').textContent = ''; window.n0 = made.versions.length; const real = window.fetch;
      window.fetch = async (u, o) => { if (/create/.test(u)) await new Promise((ok) => setTimeout(ok, 1200)); return real(u, o); };
      $('makeRequest').value = '더 크게'; $('btnMake').click(); $('btnStop').click(); });
    out.stopped = await page.evaluate(() => [!!document.querySelector('.ver-card.pending'), $('makeRequest').value, document.querySelector('.stopped-note')?.textContent, $('btnStop').hidden, $('btnMake').disabled, !!going]);
    await new Promise((ok) => setTimeout(ok, 2500));
    out.stoppedLater = await page.evaluate(() => [made.versions.length - n0, !!document.querySelector('.ver-card.pending')]);
    // 삭제: one others go on from stays as its words; it goes with the last of them
    out.deleted = await page.evaluate(() => { const asked = []; window.confirm = (s) => { asked.push(s); return true; }; const del = (n) => [...$('makeHistory').querySelectorAll('.del')].find((b) => b.getAttribute('aria-label') === `시안 ${n} 삭제`).click();
      del(1); const first = [$('makeHistory').querySelectorAll('.trow').length, $('makeHistory').querySelectorAll('.ver.gone').length, !$('makeHistory').querySelector('[aria-label="시안 1 삭제"]')];
      del(2); del(3); return [first, $('makeHistory').querySelectorAll('.trow').length, asked, works.length]; });
    // 작업 내역: a work thrown away with its red bin, asked first
    out.binWork = await page.evaluate(() => { const asked = []; window.confirm = (s) => { asked.push(s); return true; }; $('btnMakeBack').click(); $('btnWorks').click();
      const rows = $('worksList').querySelectorAll('.work').length; document.querySelector('#worksList .trash').click();
      return [rows, asked[0], works.length, Object.keys(localStorage).filter((k) => k.startsWith('pose-rig-lab.motion-work.')).length, $('btnWorks').textContent]; });
    // the one work kept before there were many: a work of its own once the page is opened
    await page.evaluate(() => localStorage.setItem(OLD_DRAFT_KEY, JSON.stringify({ label: '', request: '옛 요청', refs: [], at: 0, versions: [{ motion: { label: '옛 모션', about: '', cannot: '', frames: 60, face: '', over: '', tracks: { head: [[0, 0], [30, 5], [60, 0]] } }, fixes: [], request: '옛 요청' }] })));
    await page.reload();
    await page.waitForFunction(() => works.length, { timeout: 30000 });
    out.old = await page.evaluate(() => [works.length, works[0].title, works[0].drafts, localStorage.getItem(OLD_DRAFT_KEY)]);
    // (review) a 연출안 going on from a version thrown away keeps it as its words: the version made from it numbered anew, the record and the tree whole
    await page.evaluate(() => { $('btnWorks').click(); document.querySelector('#worksList .work').click(); window.confirm = () => true; $('makeState').textContent = ''; $('makeRequest').value = '크게'; $('btnPlan').click(); });
    await said('연출안을 확인');
    await page.evaluate(() => { document.querySelector('#makeHistory [aria-label="시안 1 삭제"]').click(); $('makeState').textContent = ''; $('planCard').querySelector('[data-do="make"]').click(); });
    await said('시안을 재생');
    out.cardFrom = await page.evaluate(() => [made.versions.map((v) => [v.n, v.from, !!v.gone]), document.querySelectorAll('#makeThread .ask').length, $('makeHistory').querySelectorAll('.trow').length]);
    // (review) a failure while another work is open: said there, and on the record of its own work when it is opened again
    await page.evaluate(() => { const real = window.fetch; window.fetch = async (u, o) => { if (/create/.test(u)) { await new Promise((ok) => setTimeout(ok, 600)); return new Response(JSON.stringify({ error: '시험 실패' }), { status: 500 }); } return real(u, o); };
      window.failWork = made.id; $('makeRequest').value = '실패해'; $('btnMake').click(); $('btnMakeBack').click(); $('btnNewMotion').click(); });
    await page.waitForFunction(() => !going, { timeout: 30000 });
    out.failElsewhere = await page.evaluate(() => { const list = $('listSays').textContent; $('btnMakeBack').click(); $('btnWorks').click(); document.querySelector(`#worksList .work[data-id="${failWork}"]`).click();
      return [/시험 실패/.test(list) || /시험 실패/.test($('makeState').textContent), document.querySelector('#makeThread .ver-card.failed')?.textContent.includes('시험 실패'), $('makeRequest').value]; });
    // (review) the page opened anew while a 연출안 is being made: the card and the words back as they were before it
    await page.evaluate(() => { $('makeState').textContent = ''; $('makeRequest').value = '다시'; $('btnPlan').click(); });
    await said('연출안을 확인');
    await page.evaluate(() => { const real = window.fetch; window.fetch = async (u, o) => { if (/create/.test(u)) await new Promise((ok) => setTimeout(ok, 5000)); return real(u, o); };
      $('makeRequest').value = '남은 글'; $('planCard').querySelector('[data-do="make"]').click(); });
    await page.reload();
    await page.waitForFunction(() => works.length && $('btnWorks').offsetHeight, { timeout: 30000 });
    await page.evaluate(() => { $('btnWorks').click(); document.querySelector(`#worksList .work[data-id="${localStorage.getItem('x') || works[0].id}"]`).click(); });
    out.reloadedMaking = await page.evaluate(() => [!!$('planCard'), $('makeRequest').value]);
    // 작업 내역 opened and closed again by its own button; its chevron the one of the page's select
    out.worksToggle = await page.evaluate(() => { $('btnMakeBack').click(); const shown = () => getComputedStyle($('worksList')).display !== 'none';
      const closed = shown(); $('btnWorks').click(); const open = shown(); $('btnWorks').click();
      return [closed, open, shown(), getComputedStyle($('btnWorks')).backgroundImage.includes('dropdown.svg')]; });
    // (its count pressed, not the words beside it: the button is drawn anew under the press)
    out.worksCount = await page.evaluate(() => { $('btnWorks').querySelector('.count').click(); const open = !$('worksList').hidden; if (open) $('btnWorks').click(); return open; });
    // the first ask of a new motion failing with the list on show: its words and what was attached are kept, to be opened again
    out.failFirst = await page.evaluate(async () => { const real = window.fetch; window.fetch = async (u, o) => (/create/.test(u) ? new Response(JSON.stringify({ error: '시험 실패' }), { status: 500 }) : real(u, o));
      $('btnNewMotion').click(); const id = made.id; $('makeRequest').value = '처음 요청'; $('btnMake').click(); $('btnMakeBack').click();
      while (going) await new Promise((ok) => setTimeout(ok, 50)); window.fetch = real;
      $('btnWorks').click(); const row = document.querySelector(`#worksList .work[data-id="${id}"]`), says = row?.querySelector('.ws').textContent; row?.click();
      const got = [!!row, says?.split(' · ')[0], made?.id === id && $('makeRequest').value]; if (made) dropMade(); closeMaker(); return got; });
    // stopped and asked again at once: the first ask's end leaves what the second is to be put back to
    out.stopAgain = await page.evaluate(async () => { const real = window.fetch; let n = 0; window.fetch = async (u, o) => { if (/create/.test(u)) { const k = n++; await new Promise((ok) => setTimeout(ok, k ? 1500 : 300)); return new Response(JSON.stringify({ error: 'x' }), { status: 500 }); } return real(u, o); };
      $('btnNewMotion').click(); $('makeRequest').value = '하나'; $('btnMake').click(); $('btnStop').click(); $('makeRequest').value = '둘'; $('btnMake').click();
      await new Promise((ok) => setTimeout(ok, 800)); const got = JSON.parse(workTexts.get(made.id) || null)?.before?.request;
      while (going) await new Promise((ok) => setTimeout(ok, 50)); window.fetch = real; dropMade(); closeMaker(); return got; });
    // 연출안 고치기 of a version made with something attached (sent with it, so in the box no more): refined by a comment, the rest as it was left
    await page.evaluate(() => { $('btnNewMotion').click(); made.refs.push({ name: '이미지1', title: 'a.png', text: '그림' }); $('makeState').textContent = ''; $('makeRequest').value = '이렇게 @이미지1'; $('btnPlan').click(); });
    await said('연출안을 확인');
    await page.evaluate(() => { $('makeState').textContent = ''; $('planCard').querySelector('[data-do="make"]').click(); });
    await said('시안을 재생');
    out.replanRefs = await page.evaluate(async () => { document.querySelector('#makeThread [data-do="replan"]').click(); const idle = $('planCard').querySelector('[data-do="refine"]').disabled;
      document.querySelector('#planCard .plan-row[data-i="1"] .plan-chips button[data-k="1"]').click(); document.querySelector('#planCard .plan-row[data-i="2"] [data-do="comment"]').click();
      const t = document.querySelector('#planCard .plan-row[data-i="2"] textarea'); t.value = '더 높이'; t.dispatchEvent(new Event('input')); $('planCard').querySelector('[data-do="refine"]').click(); const asked = !!going;
      while (going) await new Promise((ok) => setTimeout(ok, 50));
      window.wholeWork = JSON.parse(JSON.stringify(made));
      return [idle, asked, $('planCard')?.querySelector('.plan-chips button[aria-pressed="true"]')?.textContent, made.card?.plan.items[2].revised === true]; });
    out.wholeWork = await page.evaluate(() => wholeWork);
    console.log(JSON.stringify(out));
  } finally { await browser.close(); }
  process.exit(0);  // (all said and the browser closed, node stayed on at times till the test gave it up)
})().catch((e) => { console.error(e); process.exit(1); });
