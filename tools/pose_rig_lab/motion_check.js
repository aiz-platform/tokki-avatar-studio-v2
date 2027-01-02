// ---- 모션 점검: each motion read for what must be mended (fix), what a person should look at (look), and what the check
// sees but is right (ok, with why). Page code, so the studio, the Mac app (no Node there) and check_all.py (motion_check.py)
// all give the same findings. The limits were set by the motions as they were before their mends and as accepted
// (docs/parts-v2.md 「모션 점검」); change one only with both at hand.
const MC = {
  FAST: 50, NEAR: 35,   // degrees a joint turns in one frame: mended ones 63-142, accepted ones up to 46
  REST: 2,              // lab: a joint this far from 대기 at the first or the last frame
  POP: 3, SWAP: 2.5,    // lab: what changes at once with the order of the parts, past what the joints moved (mended 8.2)
  HAND: 8, HIDDEN: 6,   // lab, lab²: a hand held still behind the body, seen this much within HAND of its middle
  TILT: 4.7, LIFT: 3,   // degrees a planted foot tilts; lab a foot is off the floor by when it is lifted
  ANKLE: [1, 6],        // lab: a shoe begins this much higher or lower on its leg than in most frames (mended 2); more is the other foot passing
  SHAPE: 2.5, ALIKE: 4,  // lab: an outfit's drawing changing at once (mended 2.5-11.5; under it nothing is seen); degrees between poses taken for one
  KEPT: 6,              // lab: ... and let be (mcShapeKept) only narrower than this, but for MC_KNEES
  CLASP: 5.3,           // lab: two hands held in front nearer than this look one lump: mended ones 1.7-5.1, accepted ones 5.5 (박수)
  TOGETHER: 12,         // frames in a row of it, shaking or still: the squats' hands meet for 9, mended ones stayed 34 and more
  HELD: 8,              // frames in a row a hand is where a hat hides it: less is one passing by
  SEEN: 40,             // 0-1020: a pixel's change seen (a hand coming in over a cloth near its colour)
  FX: 10,               // lab²: an effect never seen this much of at once is as good as not there: those of the motions accepted show 35 and more
  SCALE: 2,
};
// looked at by the user and kept as they are: [motion, kind] -> why
const MC_KEPT = { disco: { fast: "박자에 맞춰 탁 찌르는 동작이라 그대로 두기로 함" }, auto_sway: { foot: "발랄한 느낌이 좋아 그대로 두기로 함" }, auto_celebrate: { fast: "만세로 팔을 번쩍 드는 동작이라 그대로 두기로 함" }, auto_awkward: { hat: "손이 머리 뒤로 가는 동작" } };
const MC_KINDS = { speed: "관절이 튐", rest: "시작·끝 자세", swap: "앞뒤가 튐", hand: "숨은 손이 보임", foot: "발이 들뜸", ankle: "발목 길이가 바뀜", shape: "모양이 튐", clasp: "두 손이 겹침", hat: "손이 모자 뒤로 감", fxmany: "효과를 앱에서 못 그림", fxhid: "효과가 안 보임" };
const MC_JOINT = { upperL: "왼쪽 위팔이", upperR: "오른쪽 위팔이", foreL: "왼쪽 팔꿈치가", foreR: "오른쪽 팔꿈치가", thighL: "왼쪽 허벅지가", thighR: "오른쪽 허벅지가", calfL: "왼쪽 무릎이", calfR: "오른쪽 무릎이", torso: "몸통이", pelvis: "골반이", head: "머리가" };
const mcCanvas = document.createElement("canvas");
mcCanvas.width = 200 * MC.SCALE; mcCanvas.height = 280 * MC.SCALE;
async function mcPixels(inner) {
  const im = new Image(), x = mcCanvas.getContext("2d", { willReadFrequently: true });
  im.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${mcCanvas.width}" height="${mcCanvas.height}" viewBox="0 0 200 280">${inner}</svg>`);
  await im.decode();
  x.clearRect(0, 0, mcCanvas.width, mcCanvas.height); x.drawImage(im, 0, 0);
  return x.getImageData(0, 0, mcCanvas.width, mcCanvas.height).data;
}
// the figure without its head (hair, face and hat are not the body's), its feet from the front (one turned to the side changes at once)
const mcBody = (st) => {
  const was = bodyOnly;
  bodyOnly = true;
  try { return rigSvg({ ...st, foot: undefined, order: st.order.filter((id) => id !== "-" && BONE_OF[id] !== "head") }); } finally { bodyOnly = was; }
};
// a drawing with what lies under `of` (a selector) painted magenta, the bare skin of it taken out (`bare`): to find it in the pixels
function mcPainted(svg, of, bare) {
  const box = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  box.innerHTML = svg;
  for (const e of box.querySelectorAll(of)) for (const p of [e, ...e.querySelectorAll("*")]) if (!p.closest("defs")) {
    if (bare && p.getAttribute("fill") === "#F39F8D") p.setAttribute("fill", "none");
    else for (const a of ["fill", "stroke"]) if (/^#/.test(p.getAttribute(a) || "")) p.setAttribute(a, "#ff00ff");
  }
  return box.innerHTML;
}
const mcIds = (ids) => ids.map((id) => `[id="${id}"],[id^="${id}-"]`).join();  // (ownIds: a drawing's ids its own)
// the largest square of the picture that changed: {side, at} in lab (a line that moved is long but thin); with `c`, only
// where that differs from b too
function mcSquare(a, b, c) {
  const w = mcCanvas.width, h = mcCanvas.height, row = new Uint16Array(w + 1), A = new Uint32Array(a.buffer), B = new Uint32Array(b.buffer);
  let best = 0, at = [100, 140];
  for (let y = 0; y < h; y++) for (let x = 0, diag = 0; x < w; x++) {
    const k = y * w + x, i = k * 4, up = row[x + 1];
    if (A[k] === B[k]) { row[x + 1] = 0; diag = up; continue; }
    const diff = (p) => Math.abs(p[i] - b[i]) + Math.abs(p[i + 1] - b[i + 1]) + Math.abs(p[i + 2] - b[i + 2]) + Math.abs(p[i + 3] - b[i + 3]) > MC.SEEN;
    row[x + 1] = diff(a) && (!c || diff(c)) ? 1 + Math.min(diag, up, row[x]) : 0;
    if (row[x + 1] > best) { best = row[x + 1]; at = [(x + 1 - best / 2) / MC.SCALE, (y + 1 - best / 2) / MC.SCALE]; }
    diag = up;
  }
  return { side: best / MC.SCALE, at };
}
const mcHand = (W, sd) => apply(W["fore" + sd], armAxis(SKIN_FORE[sd], [RIG.pivots["fore" + sd][0] - RIG.pivots["upper" + sd][0], 0]).hand);
// points of the body that move as its joints do
function mcPoints(W) {
  const out = [];
  for (const sd of ["L", "R"]) {
    const ankle = RIG.pivots["calf" + sd][0];
    for (const b of ["upper", "fore", "thigh", "calf"]) out.push(apply(W[b + sd], RIG.pivots[b + sd]));
    out.push(mcHand(W, sd), apply(W["calf" + sd], [ankle - 8, FLOOR_Y]), apply(W["calf" + sd], [ankle + 8, FLOOR_Y]));
  }
  for (const q of [[80, 140], [120, 140], [80, 185], [120, 185]]) out.push(apply(W.torso, q), apply(W.pelvis, q));
  return out;
}
const mcFar = (a, b) => Math.max(...a.map((p, i) => Math.hypot(p[0] - b[i][0], p[1] - b[i][1])));
const mcOrder = (st) => (st.order || []).join() + (st.front?.a > 0.001 ? "+" + st.front.a.toFixed(3) : "");
const mcRaised = (st) => (st.raised?.a ?? 0).toFixed(3);
const mcDraws = (st) => worlds(ruled(st), $("useOffsets").checked);
// where the hats and the hair reach, the head at rest: [y, from x, to x] every 6 lab, the widest of all of them (hat_check.py
// draws them from the catalog in use and names one that reaches further). Under 150 only long hair hangs
const MC_HATS = [[12, 86, 158], [18, 53, 162], [24, 43, 169], [30, 35, 169], [36, 34, 168], [42, 34, 168], [48, 30, 168], [54, 30, 175], [60, 30, 176], [66, 29, 176], [72, 27, 175], [78, 26, 172],
  [84, 26, 173], [90, 26, 173], [96, 26, 173], [102, 26, 173], [108, 26, 172], [114, 27, 172], [120, 28, 172], [126, 27, 172], [132, 27, 172], [138, 28, 171], [144, 30, 168], [150, 30, 168]];
const mcInHat = ([x, y]) => { const r = MC_HATS.find(([at]) => Math.abs(y - at) <= 3); return !!r && x > r[1] && x < r[2]; };
// the hands, whatever is worn: the two held on one spot in front; one held where a wide hat hides it, its arm not drawn over the head
function mcHands(key, states, Ws) {
  const m = MOTIONS[key], hands = Ws.map((W) => ["L", "R"].map((sd) => mcHand(W, sd))), out = [], toHead = mcDraws(down).head;
  const over = (st, b) => [st.raised, st.front].some((c) => c?.a >= 0.5 && c.bones.includes(b));
  const at = (st, b) => st.order.findIndex((id) => BONE_OF[id] === b);
  // the longest run of frames `is` holds in -> [how many, the middle one]
  const longest = (is) => { let n = 0, best = [0]; for (let f = 1; f < hands.length; f++) { n = is(f) ? n + 1 : 0; if (n > best[0]) best = [n, f - (n >> 1)]; } return best; };
  const apart = (f) => [hands[f][0][0] - hands[f][1][0], hands[f][0][1] - hands[f][1][1]];
  const [n, f] = longest((f) => Math.hypot(...apart(f)) < MC.CLASP && (over(states[f], "foreL") || over(states[f], "foreR") || at(states[f], "foreL") > at(states[f], "torso")));
  if (n >= MC.TOGETHER) { const d = Math.hypot(...apart(f)); out.push(["clasp", "fix", f, d, `모은 두 손이 ${d.toFixed(1)}밖에 떨어지지 않아 한 덩어리로 보입니다: 한 손을 조금 높게 두세요`, hands[f][0]]); }
  let hid = [0];
  ["L", "R"].forEach((sd, i) => {
    const [n, f] = longest((f) => !over(states[f], "fore" + sd) && mcInHat(apply(mul(toHead, inv(Ws[f].head)), hands[f][i])));
    if (n > hid[0]) hid = [n, f, sd, hands[f][i]];
  });
  if (hid[0] >= MC.HELD) {
    const kept = MC_KEPT[key]?.hat || (m.behind?.includes(hid[2]) && "일부러 머리 뒤로 보내는 손");
    out.push(["hat", kept ? "ok" : "look", hid[1], hid[0], `${hid[2] === "L" ? "왼손" : "오른손"}이 머리 뒤에 있어 큰 모자를 쓰면 ${hid[0]}프레임 동안 가려집니다${kept ? `: ${kept}` : ""}`, hid[3]]);
  }
  return out;
}
// what does not hang on the outfit worn (once a motion): speed, rest, foot, clasp, hat, fxmany
function mcMoves(key) {
  const m = MOTIONS[key], end = Math.floor(motionEnd(m)), out = [], add = (kind, level, f, value, message, at) => out.push({ kind, level, frame: f, value: +value.toFixed(1), message, ...(at && { at: at.map((v) => +v.toFixed(1)) }) });
  const states = Array.from({ length: end + 1 }, (_, f) => ruled(motionAt(m, f))), Ws = states.map((st) => worlds(st, $("useOffsets").checked));
  let top = [0];
  for (let f = 1; f <= end; f++) for (const b of BONES) {
    const by = Math.abs(normAng((states[f].angles[b] || 0) - (states[f - 1].angles[b] || 0)));
    if (by > top[0]) top = [by, f, b];
  }
  if (top[0] > MC.NEAR) {
    const kept = MC_KEPT[key]?.fast;
    add("speed", top[0] > MC.FAST ? "fix" : kept ? "ok" : "look", top[1], top[0], `${MC_JOINT[top[2]] || top[2]} 한 프레임에 ${top[0].toFixed(0)}° 돕니다${top[0] <= MC.FAST && kept ? `: ${kept}` : ""}`);
  }
  const rest = mcPoints(mcDraws(down));
  for (const [f, what] of [[0, "첫"], [end, "마지막"]]) {
    const by = mcFar(rest, mcPoints(Ws[f]));
    if (by > MC.REST) add("rest", "fix", f, by, `${what} 프레임이 대기 자세와 ${by.toFixed(1)}만큼 다릅니다: 다른 모션과 이어질 때 튑니다`);
  }
  for (const found of mcHands(key, states, Ws)) add(...found);
  // (said at 「출시에 넣기」 too, when the motion is long made)
  if (fxAhead(m)) try { fxLayers(m); } catch (e) { add("fxmany", "fix", end >> 1, 0, e.message); }
  // both feet on the floor from end to end: a foot tilting is a slip (one that steps, jumps or is the designer's pose is not)
  const feet = Ws.map((W) => ["L", "R"].map((sd) => [-8, 8].map((dx) => apply(W["calf" + sd], [RIG.pivots["calf" + sd][0] + dx, FLOOR_Y]))));
  const lifted = feet.some((two) => two.some((p) => Math.max(p[0][1], p[1][1]) < FLOOR_Y - MC.LIFT));
  let tilt = [0];
  feet.forEach((two, f) => two.forEach(([a, b]) => { const t = Math.abs(Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI); if (t > tilt[0]) tilt = [t, f]; }));
  if (tilt[0] > MC.TILT) {
    const why = MC_KEPT[key]?.foot ? MC_KEPT[key].foot : lifted ? "발을 떼는 동작" : m.group === "pose" ? "디자이너가 그린 운동 · 춤 자세" : null;
    add("foot", why ? "ok" : "look", tilt[1], tilt[0], `발바닥이 바닥에서 ${tilt[0].toFixed(0)}° 기웁니다${why ? `: ${why}` : ""}`);
  }
  return out;
}
// what hangs on the outfit worn: the parts' order changing, the hands behind the body. Only the frames they are at are drawn
async function mcLayers(key) {
  const m = MOTIONS[key], end = Math.floor(motionEnd(m)), out = [];
  let pop = null;
  // (an arm coming over the head apart from the rest: a knee lifted in the same frames was taken with it for one change)
  for (const [told, of, held] of [[mcOrder, (q) => ({ order: q.order, front: q.front }), (q) => q.front], [mcRaised, (q) => ({ raised: q.raised }), (q) => q.raised]]) for (let f = 1, was = motionAt(m, 0); f <= end; f++) {
    let st = motionAt(m, f);
    if (told(st) !== told(was)) {
      // a change at once, or a fade of some frames: looked at in one frame of it, the one nearest half see-through (a
      // body drawn is what takes the time), in the order before it and the one after: what the order alone changes
      const half = (q) => Math.abs((held(q)?.a ?? 0) - 0.5);
      const from = f;
      let at = f, mid = st;
      for (let next; f < end && told(next = motionAt(m, f + 1)) !== told(st); f++) { st = next; if (half(st) < half(mid)) { mid = st; at = f + 1; } }
      const { side, at: where } = mcSquare(await mcPixels(mcBody({ ...mid, ...of(was) })), await mcPixels(mcBody({ ...mid, ...of(st) })),
        // (at once: and as the frame before really was. The page draws a waist by the legs' order and their lift together: the old order alone is a picture never shown)
        f === from && await mcPixels(mcBody(was)));
      if (side > MC.SWAP && (!pop || side > pop.value)) pop = { kind: "swap", level: side >= MC.POP ? "fix" : "look", frame: at, value: +side.toFixed(1), at: where.map((v) => +v.toFixed(1)), message: `몸의 앞뒤가 바뀌면서 폭 ${side.toFixed(1)}의 조각이 비쳐 보이거나 갑자기 나타납니다` };
    }
    was = st;
  }
  if (pop) out.push(pop);
  const behind = (st) => { const i = (b) => st.order.findIndex((id) => BONE_OF[id] === b); return i("foreL") < i("torso") && !(st.front?.a > 0.001); };
  let seen = null;
  for (let f = 4; f <= end - 4; f += 4) {
    const st = motionAt(m, f), W = mcDraws(st), hands = ["L", "R"].map((sd) => mcHand(W, sd)), next = mcDraws(motionAt(m, f + 1));
    // (held still, both by the body's middle: on their way there they are seen, as they should be)
    if (!m.orders || !behind(st) || hands.some((h, i) => Math.abs(h[0] - 100) > 16 || Math.hypot(h[0] - mcHand(next, "LR"[i])[0], h[1] - mcHand(next, "LR"[i])[1]) > 0.5)) continue;
    const px = await mcPixels(mcPainted(mcBody(st), mcIds(Object.values(SKIN_FORE))));
    let n = 0;
    for (const [hx, hy] of hands) for (let y = Math.round((hy - MC.HAND) * MC.SCALE); y < (hy + MC.HAND) * MC.SCALE; y++) for (let x = Math.round((hx - MC.HAND) * MC.SCALE); x < (hx + MC.HAND) * MC.SCALE; x++) {
      const i = (y * mcCanvas.width + x) * 4;
      if (px[i] > 230 && px[i + 1] < 40 && px[i + 2] > 230) n++;
    }
    n /= MC.SCALE ** 2;
    if (n > MC.HIDDEN && (!seen || n > seen.value)) seen = { kind: "hand", level: "fix", frame: f, value: +n.toFixed(1), at: hands[0].map((v) => +v.toFixed(1)), message: "뒤로 숨긴 손이 옷 옆이나 아래로 보입니다" };
  }
  if (seen) out.push(seen);
  return out;
}
// the effects hardly seen in the outfit worn, off the stage or behind the body: the figure drawn with all of them against without the
// one, in frames ever nearer each other until it is seen once. The body is drawn once a frame, the effects put in it (drawEffectPics)
async function mcEffects(key) {
  const m = MOTIONS[key], end = Math.floor(motionEnd(m)), list = motionAt(m, 0).effects?.list || [], without = list.map((e) => list.filter((o) => o !== e));
  const left = new Map(list.map((e, i) => [i, [0, end >> 1]])), tried = new Set();  // (an effect not seen yet -> the most of it, its frame)
  for (let gap = end / 2; gap >= 1 && left.size; gap /= 2) for (let t = gap; t < end && left.size; t += gap) {
    const f = Math.round(t);
    if (tried.has(f)) continue;
    tried.add(f);
    const st = motionAt(m, f), s = ruled(st), W = worlds(s, $("useOffsets").checked), parts = rigSvg({ ...st, effects: { mark: true } }).split(FX_MARK);
    const drawn = (of) => parts.map((part, i) => part + (i < parts.length - 1 ? effectsSvg({ ...s, effects: { ...st.effects, list: of } }, W, Object.keys(PLACES)[i]) : "")).join("");
    const all = drawn(list);
    let px = null;
    for (const i of [...left.keys()]) {
      const less = drawn(without[i]);
      if (less === all) continue;
      const a = px ||= await mcPixels(all), b = await mcPixels(less);
      let n = 0;
      for (let k = 0; k < a.length; k += 4) if (Math.abs(a[k] - b[k]) + Math.abs(a[k + 1] - b[k + 1]) + Math.abs(a[k + 2] - b[k + 2]) + Math.abs(a[k + 3] - b[k + 3]) > MC.SEEN) n++;
      n /= MC.SCALE ** 2;
      if (n >= MC.FX) left.delete(i); else if (n > left.get(i)[0]) left.set(i, [n, f]);
    }
  }
  if (!left.size) return [];
  const [n, f] = [...left.values()].sort((a, b) => b[0] - a[0])[0], nameOf = (e) => e.label || e.name;  // (the parts of one thing have one name)
  const names = [...new Set([...left.keys()].map((i) => nameOf(list[i])))].map((name) => { const all = list.filter((e) => nameOf(e) === name).length, hid = [...left.keys()].filter((i) => nameOf(list[i]) === name).length; return `「${name}」${hid < all ? ` ${all}개 중 ${hid}개` : ""}`; });
  return [{ kind: "fxhid", level: "look", frame: f, value: +(MC.FX - n).toFixed(1), message: `${names.join(" · ")} 효과가 거의 보이지 않습니다: 너무 작거나 흐린지, 화면 밖이나 몸 · 옷 뒤에 있는지 보세요` }];
}
// where each shoe begins on its own leg, held still by it: the shoe over the leg in some frames and under it in others, the
// ankle grew and shrank. Once for all the motions: the legs' poses they share are drawn once ({motion: finding})
async function mcAnkles(keys) {
  const foot = $("outfitShoes").value === "none" ? SOCKS_V2?.[$("outfitSocks").value] : SHOES_V2?.[$("outfitShoes").value];
  if (special()) return {};
  const legs = (st) => st.order.filter((id) => /^(thigh|calf|pelvis|torso)/.test(BONE_OF[id] || "")), poses = new Map();
  for (const key of keys) for (let f = 0; f <= motionEnd(MOTIONS[key]); f++) {
    const st = motionAt(MOTIONS[key], f), order = legs(st);
    const id = [order, ...["L", "R"].flatMap((sd) => ["thigh" + sd, "calf" + sd].flatMap((b) => [Math.round(st.angles[b] / 5), ...(st.offsets?.[b] || [0, 0]).map((v) => Math.round(v / 3))]))].join("|");
    if (!poses.has(id)) poses.set(id, { st: { ...st, order, foot: undefined }, at: {}, tops: {} });
    poses.get(id).at[key] ??= f;
  }
  const was = bodyOnly, skirt = bottomV2()?.bottom.skirt, k = 2.5 * MC.SCALE;
  const feet = foot ? ($("outfitShoes").value === "none" ? "[data-sock]" : "[data-shoe]") : mcIds(Object.keys(SHOE_SIDE));
  for (const p of poses.values()) {
    const W = mcDraws(p.st);
    let s;
    try {
      bodyOnly = true;
      s = mcPainted(rigSvg(p.st), feet, true);
    } finally { bodyOnly = was; }
    const px = await mcPixels(["L", "R"].map((sd, i) => `<svg x="${i * 100}" width="100" height="105" viewBox="${RIG.pivots["calf" + sd][0] - 20} 200 40 42"><g transform="matrix(${inv(W["calf" + sd]).map(f6).join(" ")})">${s}</g></svg>`).join(""));
    ["L", "R"].forEach((sd, i) => {
      const x = (i * 100 + 50) * MC.SCALE, at = (y) => (y * mcCanvas.width + x) * 4;
      for (let y = 8; y < 42 * k; y++) {
        const q = at(y), o = at(y - 8);
        if (!(px[q] > 200 && px[q + 1] < 60 && px[q + 2] > 200)) continue;
        // (under a skirt: only a bare leg's, its hem comes and goes over the shoe)
        if (!skirt || Math.abs(px[o] - 243) + Math.abs(px[o + 1] - 159) + Math.abs(px[o + 2] - 141) < 30) p.tops[sd] = y / k;
        break;
      }
    });
  }
  const out = {};
  for (const sd of ["L", "R"]) {
    const tops = [...poses.values()].filter((p) => p.tops[sd] !== undefined).map((p) => p.tops[sd]).sort((a, b) => a - b), usual = tops[tops.length >> 1];
    for (const p of poses.values()) {
      const by = Math.abs(p.tops[sd] - usual);
      if (by >= MC.ANKLE[0] && by <= MC.ANKLE[1]) for (const [key, f] of Object.entries(p.at)) if (!out[key] || by > out[key].value) {
        out[key] = { kind: "ankle", level: "fix", frame: f, value: +by.toFixed(1), at: apply(mcDraws(p.st)["calf" + sd], [RIG.pivots["calf" + sd][0], 200 + usual]).map((v) => +v.toFixed(1)), message: `${sd === "L" ? "왼쪽" : "오른쪽"} 발목이 신발 위에서 ${by.toFixed(1)}만큼 길어지거나 짧아집니다` };
      }
    }
  }
  return out;
}
// what a knee lifted in long trousers and a striped sock's bands at the knee do, looked at and kept (2026-12-27): why, or null
const MC_KNEES = ["setup006", "setup044", "setup057"];  // their knee comes out over the jacket's hem, as it should (2027-01-01): however wide
function mcShapeKept(a, b, at, side) {
  const skin = bottomV2()?.skin, W = [a, b].map(mcDraws);
  for (const sd of ["L", "R"]) {
    if (!skin?.sideOut || skin.sideOut[sd].at(-1)[0] <= skin.sideKnee[sd]) continue;
    const [up, turned] = [(w) => liftOfAt(w, skin, sd) > KNEE_LIFT, (w) => hipTurn(w, sd) >= LIFT_TURN].map((is) => is(W[0]) !== is(W[1]));
    if (up && !turned && (side < MC.KEPT || MC_KNEES.includes($("outfitSetup").value))) return "긴바지를 입고 다리를 빠르게 드는 순간이라 그대로 두기로 함";
  }
  return side < MC.KEPT && /^socks\/(setup052|socks004)$/.test($("outfitSocks").value) && at[1] > 190 ? "줄무늬 양말의 무릎은 그대로 두기로 함" : null;
}
// an outfit's drawing built another way from one instant to the next (a rule of the page's coming on), though the parts'
// order is the same: {motion: finding}. Found by what the drawing is made of (its tags and colours), not by its picture:
// each frame is only written, and drawn just where that changes. Half a minute an outfit, up to three: not in the page's
// button nor the quick check
async function mcShapes(keys, onStep = () => {}) {
  const ids = new Map(), known = new Map(), seen = new Set(), tried = new Set(), out = {};
  const built = (st) => {
    const k = mcOrder(st) + JSON.stringify([st.angles, st.offsets, st.root]);
    if (!known.has(k)) {
      const s = [...mcBody(st).matchAll(/<(\/?[a-zA-Z]+)|(?:fill|stroke)="([^"]*)"/g)].map((m) => m[1] || (m[2].startsWith("url") ? "u" : m[2])).join();
      if (!ids.has(s)) ids.set(s, ids.size);
      known.set(k, ids.get(s));
    }
    return known.get(k);
  };
  const near = (st) => { const s = ruled(st); return mcOrder(s) + BONES.map((b) => Math.round((s.angles[b] || 0) / MC.ALIKE)).join() +
    Object.entries(s.offsets || {}).filter(([b]) => b !== "head").map(([b, o]) => b + o.map((v) => Math.round(v / (MC.ALIKE / 2)))).join(); };
  // (with its head: the neck's own edge is under it)
  const whole = (st) => { const was = bodyOnly; bodyOnly = true; try { return mcPixels(rigSvg(st)); } finally { bodyOnly = was; } };
  for (const [i, key] of keys.entries()) {
    onStep(i, keys.length);
    await new Promise((r) => setTimeout(r, 0));
    const at = (t) => ({ ...motionAt(MOTIONS[key], t), clock: 0 });  // (an item that moves by itself, spitem004's noodles, held still: not the motion's doing)
    for (let f = 1; f <= motionEnd(MOTIONS[key]); f++) {
      const two = [near(at(f - 1)), near(at(f))].sort().join(">");
      if (seen.has(two)) continue;
      seen.add(two);
      const end = built(at(f));
      // (every change within the frame: each looked at between 1/128 of a frame before it and after)
      for (let from = f - 1, is = built(at(from)), n = 0; is !== end && n < 8; n++) {
        let a = from, b = f;
        for (let k = 0; k < 7; k++) { const h = (a + b) / 2; if (built(at(h)) === is) a = h; else b = h; }
        const then = built(at(b)), pair = [is, then].sort().join(">");
        from = b; is = then;
        if (tried.has(pair)) continue;  // (shortcut: one rule coming on is drawn where first met, not in each pose; draw all of them if one is missed)
        tried.add(pair);
        const { side, at: where } = mcSquare(await whole(at(a)), await whole(at(b)));
        if (side < MC.SHAPE) continue;
        const kept = mcShapeKept(at(a), at(b), where, side), was = out[key];
        if (was && (kept ? was.level !== "ok" || was.value >= side : was.level !== "ok" && was.value >= side)) continue;
        out[key] = { kind: "shape", level: kept ? "ok" : side >= MC.POP ? "fix" : "look", frame: f, value: +side.toFixed(1), at: where.map((v) => +v.toFixed(1)),
          message: `옷의 모양이 한 프레임에 폭 ${side.toFixed(1)}만큼 바뀝니다${kept ? `: ${kept}` : ""}` };
      }
    }
  }
  return out;
}
// (동작 이어 보기 is the poses shown one after another, not a motion to be used: left out)
const mcKeys = () => Object.keys(MOTIONS).filter((k) => !MOTIONS[k].keys);
// every motion in the outfit worn: [{motion, label, kind, level, frame, value, message, at?}], the worst first
async function motionCheck(keys = mcKeys(), onStep = () => {}, moves = true, feet = true, shape = false) {
  const out = [], ankles = feet ? await mcAnkles(keys) : {}, shapes = shape ? await mcShapes(keys, onStep) : {};
  for (const [i, key] of keys.entries()) {
    onStep(i, keys.length);
    await new Promise((r) => setTimeout(r, 0));
    const layers = await mcLayers(key), changed = shapes[key] && !layers.some((l) => l.kind === "swap" && Math.abs(l.frame - shapes[key].frame) <= 1) ? [shapes[key]] : [];
    for (const f of [...(moves ? mcMoves(key) : []), ...layers, ...(ankles[key] ? [ankles[key]] : []), ...changed, ...await mcEffects(key)]) out.push({ motion: key, label: MOTIONS[key].label, ...f });
  }
  const rank = { fix: 0, look: 1, ok: 2 };
  return out.sort((a, b) => rank[a.level] - rank[b.level]);
}
// a frame of every pose of the legs and the waist the motions pass through (within `tol` degrees), "label@frame" as
// combo_poses.js takes them: what the garments that meet are looked at in, not all of the motions' frames
function motionPoses(tol = 5) {
  const at = (st) => { const s = ruled(st), t = s.angles.torso || 0; return ["pelvis", "thighL", "calfL", "thighR", "calfR"].map((b) => (s.angles[b] || 0) - t); };
  const near = (a, b) => a.every((v, i) => Math.abs(normAng(v - b[i])) <= tol), seen = Object.values(POSES).map(at), out = [];
  for (const m of mcKeys().map((k) => MOTIONS[k])) for (let f = 0; f <= motionEnd(m); f++) {
    const v = at(motionAt(m, f));
    if (!seen.some((s) => near(s, v))) { seen.push(v); out.push(`${m.label}@${f}`); }
  }
  return out;
}
// the frame before and the frame a finding is at, side by side: a PNG, base64
async function motionShot(key, frame) {
  const c = document.createElement("canvas"), k = 3, x = c.getContext("2d");
  c.width = 400 * k; c.height = 280 * k; x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height);
  for (const [i, f] of [Math.max(0, frame - 1), frame].entries()) {
    const im = new Image();
    im.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${200 * k}" height="${280 * k}" viewBox="0 0 200 280">${rigSvg(motionAt(MOTIONS[key], f))}</svg>`);
    await im.decode(); x.drawImage(im, i * 200 * k, 0);
  }
  return c.toDataURL("image/png").split(",")[1];
}
// the card over the motions (모션 menu): the outfit worn, every motion; a finding opens its motion at its frame, goes to
// the developer as a memo, or is said fine as it is (pipeline/memos.py kept: only for what it says here, in this outfit)
const mcWorn = () => { const whole = $("outfitSetup").value; return (whole ? [`${/^spitem/.test(whole) ? "spitem" : "setup"}/${whole}`] : ["outfitV2", "outfitV2Bottom", "outfitShoes", "outfitSocks"].map((id) => $(id).value)).filter((v) => /^[a-z]+\/[a-z]+\d{3}$/.test(v)); };
const mcSame = (f, k, worn) => k.motion === f.motion && k.frame === f.frame && k.kind === f.kind && k.says === f.message && (["speed", "rest", "clasp", "hat", "fxmany"].includes(k.kind) || k.worn.join() === [...worn].sort().join());
let mcShown = null;  // the last check's {found, worn, kept, says}
function motionCheckShow() {
  const { found, worn, kept, says } = mcShown, box = $("motionCheckList"), fine = (f) => f.level !== "ok" && kept.some((k) => mcSame(f, k, worn));
  const of = (l) => found.filter((f) => (fine(f) ? "kept" : f.level) === l), n = Object.fromEntries(["fix", "look", "ok", "kept"].map((l) => [l, of(l).length]));
  const row = (f) => { const at = `data-i="${found.indexOf(f)}"`;
    return `<div class="mc-line"><button type="button" class="mc-row" ${at} data-m="${escText(f.motion)}" data-f="${f.frame}"><b>${escText(f.label)}</b> <span class="mc-kind">${MC_KINDS[f.kind]}</span> ${(f.frame / 30).toFixed(1)}초 · ${escText(f.message)}</button>` +
      (f.level === "ok" ? "" : `<button type="button" class="mc-memo" ${at}>메모로 남기기</button><button type="button" class="mc-keep" ${at}>${fine(f) ? "다시 볼 것으로" : "이대로 괜찮음"}</button>`) + "</div>"; };
  $("motionCheckState").textContent = `${says}: 꼭 고칠 것 ${n.fix} · 눈으로 볼 것 ${n.look}. 옷을 바꾸면 다시 누르세요.`;
  const open = [...box.querySelectorAll("details")].filter((d) => d.open).map((d) => d.dataset.of), folded = (l, name) => n[l] ? `<details data-of="${l}"${open.includes(l) ? " open" : ""}><summary>${name.replace("#", n[l])}</summary>${of(l).map(row).join("")}</details>` : "";
  box.innerHTML = [["fix", "꼭 고칠 것"], ["look", "눈으로 볼 것"]].filter(([l]) => n[l]).map(([l, name]) => `<h4 class="mc-${l}">${name} ${n[l]}</h4>${of(l).map(row).join("")}`).join("") +
    folded("kept", "괜찮다고 한 것 #") + folded("ok", "문제 아님 # (이유)");
  const each = (cls, act) => box.querySelectorAll(cls).forEach((b) => b.onclick = () => act(found[+b.dataset.i]));
  each(".mc-row", (f) => showMotionAt(f.motion, f.frame));
  each(".mc-memo", (f) => { showMotionAt(f.motion, f.frame); memoWrite(`[${MC_KINDS[f.kind]}] ${f.message}`, worn); });
  each(".mc-keep", async (f) => {
    try {
      const on = !fine(f), same = on ? [{ motion: f.motion, frame: f.frame, kind: f.kind, says: f.message, worn }] : kept.filter((k) => mcSame(f, k, worn));
      for (const k of same) mcShown.kept = await memoPost("/api/memos/keep", { ...k, on });
      motionCheckShow();
    } catch (e) { $("motionCheckState").textContent = `저장하지 못했습니다: ${e.message}`; }
  });
}
async function memoPost(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }), got = await r.json();
  if (!r.ok) throw new Error(got.error);
  return got;
}
$("btnMotionCheck").onclick = async () => {
  const btn = $("btnMotionCheck"), box = $("motionCheckList"), t = performance.now();
  btn.disabled = true; box.innerHTML = "";
  const worn = mcWorn();
  try {
    const found = await motionCheck(undefined, (i, n) => { $("motionCheckState").textContent = `${n}개 중 ${i + 1}번째 모션을 보는 중`; });
    const kept = await fetch("/api/memos/kept").then((r) => r.ok ? r.json() : []).catch(() => []);  // (the page opened as a file: none)
    mcShown = { found, worn, kept, says: `모션 ${mcKeys().length}개를 ${((performance.now() - t) / 1000).toFixed(0)}초에 봤습니다` };
    motionCheckShow();
  } catch (e) { $("motionCheckState").textContent = "점검하지 못했습니다: " + e.message; } finally { btn.disabled = false; }
};
// 메모: a word to the developer on the frame the motion is stopped at (the studio's 메모 ▾ lists them: work.js)
function showMotionAt(key, at, memo) {
  if (!MOTIONS[key]) return;  // (a memo of a motion this studio has not)
  closeMaker();
  play(key); pause(); frame = Math.min(at, motionEnd(cur)); renderFrame();
  if (memo != null) memoOpen(memo);
}
// a memo opened from the studio's list (work.js): what was worn put on, then its frame (none kept, the sample or the inner wear: what is on stays)
window.addEventListener("message", (e) => {
  if (e.source !== parent || e.origin !== location.origin || e.data?.type !== "rig-test:memo") return;
  const { motion, frame: at, memo, worn, says } = e.data, of = (slot) => worn.find((w) => w.startsWith(`${slot}/`)) || "";
  const whole = (of("setup") || of("spitem")).split("/")[1] || "";
  if (worn.length) {
    $("outfitSetup").value = whole;
    wear(whole ? setupWorn(whole) : { top: of("top"), bottom: of("bottom"), shoes: of("shoes"), socks: of("socks") });
    $("avatarNote").hidden = true; wornChanged();
  }
  showMotionAt(motion, at, memo);
  if (says && MOTIONS[motion]) memoWrite(says, worn.length ? worn : undefined);  // (the 점검 tab's 메모로 남기기)
});
let memoAt = null, memoKept = "", memoFirst = "";  // (the memo as kept, and the words the window opened with)
const memoReady = () => { $("motionMemoSave").disabled = $("motionMemoText").value.trim() === memoKept; };
function memoOpen(text = "", worn, kept = text) {
  pause(); frame = Math.round(frame); renderFrame();
  memoAt = { motion: picked, label: cur.label, frame, worn };
  memoKept = kept; memoFirst = text;
  $("motionMemoAt").textContent = `${cur.label} · ${(frame / 30).toFixed(1)}초에 멈춘 자리`;
  $("motionMemoText").value = text; $("motionMemoSays").textContent = ""; memoReady();
  // (the window is over the preview: the frame it is about, in it)
  URL.revokeObjectURL($("motionMemoShot").src);
  $("motionMemoShot").src = URL.createObjectURL(new Blob([`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 280" width="300" height="420">${rigSvg(state)}</svg>`], { type: "image/svg+xml" }));
  if (!$("motionMemo").open) $("motionMemo").showModal();
  $("motionMemoText").focus();
}
// (what is written there already stays, `says` after it)
async function memoWrite(says = "", worn) {
  memoOpen(says, worn, "");
  const { motion, frame: f } = memoAt;
  try {
    const mine = (await (await fetch("/api/memos")).json()).find((m) => m.id === `motion/${motion}/${f}`);
    if (mine && memoAt?.motion === motion && memoAt.frame === f && $("motionMemoText").value === says) {
      $("motionMemoText").value = memoFirst = mine.memo.includes(says) ? mine.memo : `${mine.memo}\n${says}`;
      memoKept = mine.memo; memoReady();
    }
  } catch { /* (written anew) */ }
}
function memoClose() {
  if ($("motionMemoText").value !== memoFirst && !confirm("등록하지 않은 메모가 있습니다. 닫을까요?")) return;
  $("motionMemo").close();
}
$("motionMemoText").oninput = memoReady;
$("motionMemoClose").onclick = memoClose;
$("motionMemo").addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); if (!e.isComposing) memoClose(); } });
$("btnMotionMemo").onclick = () => memoWrite();
$("motionMemoSave").onclick = async () => {
  const memo = $("motionMemoText").value.trim();
  $("motionMemoSave").disabled = true;
  try {
    await memoPost("/api/memos", { ...memoAt, worn: memoAt.worn ?? mcWorn(), memo });
    parent.countMemos?.();  // (the studio's 메모 button)
    $("motionMemo").close();
    barToast(memo ? "메모를 등록했습니다. 상단 「메모 ▾」에서 볼 수 있습니다" : "메모를 지웠습니다");
  } catch (e) { $("motionMemoSays").textContent = `등록하지 못했습니다: ${e.message}`; memoReady(); }
};
