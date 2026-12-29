// Avatar Studio (what the tabs share: the server asked, the rigged store and an item's layers from it, the items that
// move in the editor, the player under the preview). Neither parts system's own: a studio of
// 파츠 v2 alone runs it without the v1 screens (boot.js V1_SCRIPTS).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // ---------------------------------------------------------------- the server and the rigged store (tools/studio_server.py)
  // catalog/rigged holds per motion the bone tracks (_tracks/<motion>.json, pivot-free), per item
  // a static fragment and, per motion, only the layers that motion changes (pipeline/catalog_rig.py).
  // composeMotion mirrors fragments.compose_layers + catalog_rig.compose.
  const FACE_PREFIXES = ["faceexpression001-", "faceexpression002-", "faceexpression003-", "faceexpression004-"];  // faces the rig's effects are fitted to (인상 1-4)
  let manifest = null;
  let rigJob = null, rigPaused = false;  // the job followed (jobs.js); the player held
  const jsonCache = new Map();
  // How long things take, told to the server (POST api/timing -> build/studio_timing.jsonl, next to the server's own
  // times: tools/timing_report.py): each API request till its answer is read, a motion stacked from its fragments,
  // an animation put up (lottie), a job from its start to the manifest read again.
  function reportTiming(what, ms, info = {}) {
    if (!SERVER) return;
    fetch("api/timing", { method: "POST", headers: { "Content-Type": "application/json" },
                          body: JSON.stringify({ what, ms: Math.round(ms), ...info }) })
      .then((res) => res.text()).catch(() => {});  // (its answer read: a request left open keeps the page loading)
  }
  async function fetchJson(url, opts) {
    const started = performance.now();
    const res = await fetch(url, opts);
    const answered = performance.now();
    const data = await res.json().catch(() => ({}));
    if (!url.startsWith("api/jobs/"))  // (a job's progress, asked over and over)
      reportTiming(`fetch ${url}`, performance.now() - started, { wait: Math.round(answered - started),
                                                                  read: Math.round(performance.now() - answered) });
    if (!res.ok) throw Object.assign(new Error(data.error || res.statusText), { status: res.status });
    return data;
  }
  if (window.lottie) {
    const load = lottie.loadAnimation.bind(lottie);
    lottie.loadAnimation = (opts) => {
      const started = performance.now(), anim = load(opts), data = opts.animationData;
      anim.addEventListener("DOMLoaded", () => reportTiming("lottie", performance.now() - started,
        { layers: data?.layers?.length || 0, frames: data ? data.op - data.ip : 0, tab: mode }));
      return anim;
    };
  }
  async function refreshManifest() {
    manifest = await fetchJson("api/manifest");
    jsonCache.clear();
  }
  function selectedItems(sel) {  // catalog_model.Catalog.selected_items
    const out = [["base", "-"]];
    for (const [key, slot] of Object.entries(slots)) {
      if (slot.kind !== "asset" || key === "emoji") continue;
      const id = selectedItemId(key, sel);
      if (id && findItem(key, id)) out.push([key, id]);
    }
    return out;
  }
  // accessories with a secondary motion (manifest "accessories": item -> kinds, from the studio server)
  const ACCESSORY_KINDS = { flap: "날개 파닥임", ear: "귀 까딱임", spin: "회전", flash: "번쩍임", flicker: "일렁임", swing: "흔들기", sparkle: "반짝이",
                           whirl: "돌리기", tap: "탁탁 치기", ripple: "물결",
                           bubble: "비눗방울", slash: "휘두르기", glint: "반사광",
                           power: "전투력 숫자", twinkle: "반짝임", rain: "빗줄기", drip: "빗방울",
                           sway: "살랑", float: "둥실", jelly: "말랑", wiggle: "까딱", fan: "부채 살랑", buzz: "윙윙", steam: "김",
                           tailsway: "꼬리 살랑", pulse: "파동", shake: "위아래 흔들기", billow: "펄럭임",
                           slosh: "출렁임", flame: "불꽃 분사", antenna: "안테나 조정", signal_L: "전파 수신",
                           signal_R: "전파 수신", screen: "화면 롤링 띠", sniff: "킁킁" };
  function accessoryMotionText(item) {
    const kinds = manifest?.accessories?.[item];
    if (!kinds?.length) return "";
    // (an item's own kind, made in the 악세사리 · 바디템 tabs: u_<item>_<n>)
    return [...new Set(kinds.map((k) => (/^u_[A-Za-z]+\d+_\d+$/.test(k) ? "직접 만든 움직임" :
                                         ACCESSORY_KINDS[k.replace(/_(L|R|\d+)$/, "")] || k)))].join(", ");
  }
  // the store key of an item: a face's colorings share one rig (manifest "sharedRigs", catalog_rig.shared_rigs)
  const rigKey = (slot, item) => manifest?.sharedRigs?.[`${slot}/${item}`] || `${slot}/${item}`;
  const itemReady = (slot, item) => new Set(manifest?.items?.[rigKey(slot, item)]?.ready || []);  // up-to-date motions
  const itemName = (slot, item) => (slot === "base" ? "기본 몸·얼굴" : `${slotLabel(slot)} · ${itemLabel(item)}`);
  function loadJson(path, stamp) {  // a store file; stamp: when it was made (so a remade file is fetched again)
    const key = `${path}?t=${encodeURIComponent(stamp || "")}`;
    if (!jsonCache.has(key)) {
      jsonCache.set(key, fetch(`rigged/${key}`).then((r) => (r.ok ? r.json() : null)).catch(() => null));
    }
    return jsonCache.get(key);
  }
  function recolorGroups(items, colorMap) {  // groups tagged "#c:<id>" by the pipeline
    for (const it of items || []) {
      if (it.ty !== "gr") continue;
      const id = (it.nm || "").split("#c:")[1];
      const hex = id && colorMap[id];
      if (hex) {
        const rgb = hexRgba(hex).slice(0, 3);
        for (const f of it.it) {
          if (f.ty !== "fl") continue;
          if (!f.c.a) f.c.k = [...rgb, 1];
          else {  // a tint: shift every key by the same difference
            const base = f.c.k[0].s.slice(0, 3);
            f.c.k.forEach((kf) => { kf.s = kf.s.slice(0, 3).map((v, i) => Math.min(1, Math.max(0, v + rgb[i] - base[i]))).concat(1); });
          }
        }
      }
      recolorGroups(it.it, colorMap);
    }
  }
  function withPivot(prop, px, py) {
    if (!prop.a) return { a: 0, k: [px + prop.k[0], py + prop.k[1], 0] };
    return { a: 1, k: prop.k.map((kf) => ({ ...kf, s: [px + kf.s[0], py + kf.s[1], 0] })) };
  }
  function boneLayer(name, def, ind, parentInd, tracks) {  // fragments.bone_layer
    const [px, py] = def.pivot, t = tracks.bones[name];
    const layer = { ddd: 0, ind, ty: 3, nm: `bone:${name}`, sr: 1,
      ks: { o: { a: 0, k: 100 }, r: t ? t.r : { a: 0, k: 0 }, p: t ? withPivot(t.t, px, py) : { a: 0, k: [px, py, 0] },
            a: { a: 0, k: [px, py, 0] }, s: t ? t.s : { a: 0, k: [100, 100, 100] } },
      ao: 0, ip: 0, op: tracks.op, st: 0, bm: 0 };
    if (parentInd != null) layer.parent = parentInd;
    return layer;
  }
  // one item's bone layers and part layers from its fragments (fragments.compose_layers): the
  // layers keep(meta) takes, in drawing order, numbered from ind
  function itemLayers(frags, tracks, colorMap, ind, keep) {
    const layers = new Map(), meta = new Map(), defs = {};
    for (const frag of frags) {
      if (!frag) continue;
      Object.assign(defs, frag.bones);
      frag.meta.layers.forEach((m) => meta.set(m.nm, m));
      frag.layers.forEach((l) => layers.set(l.nm, l));
    }
    const boneInd = {};
    for (const name of Object.keys(defs)) boneInd[name] = ind++;
    const bones = Object.entries(defs).map(([name, def]) =>
      boneLayer(name, def, boneInd[name], def.parent ? boneInd[def.parent] : null, tracks));
    const parts = [];
    for (const nm of [...layers.keys()].sort((a, b) => meta.get(a).order - meta.get(b).order)) {
      const m = meta.get(nm);
      if (!keep(m)) continue;
      const layer = structuredClone(layers.get(nm));
      layer.ind = ind++;
      layer.parent = boneInd[layer.parentBone];
      if (tracks.boneOpacity?.[layer.parentBone]) layer.ks.o = structuredClone(tracks.boneOpacity[layer.parentBone]);
      delete layer.parentBone;
      layer.ip = 0;
      layer.op = tracks.op;
      recolorGroups(layer.shapes, colorMap);
      parts.push({ band: m.band, layer });
    }
    return { bones, parts, next: ind };
  }
  function lottieOf(parts, bones, tracks, name) {
    parts.sort((a, b) => b.band - a.band || a.order - b.order);  // Lottie: first layer on top
    const [w, h] = manifest.canvas || [545, 763];
    return parts.length ? { v: "5.7.0", fr: tracks.fr, ip: 0, op: tracks.op, w, h, ddd: 0, nm: name,
                            assets: [], layers: [...parts.map((p) => p.layer), ...bones] } : null;
  }
  const motionLabel = (name) => (manifest?.motions?.[name]?.label || [])[1] || name;

  // ---------------------------------------------------------------- the editor's moving items
  // An item that moves on its own (the 움직임 mark) plays in the editor's preview: its rigged layers
  // in place of its drawings, the body at rest and only its own parts moving (the accessory tracks;
  // a tail that sways: its idle fragment, where the sway is baked). Not rigged yet: the server rigs it.
  const PREVIEW_MOTION = "idle";
  const partRigged = new Set();  // "slot/item" the preview asked the server to rig (once each)
  let partToken = 0;
  window.studioMovingParts = [];  // "slot/item/layerKey" playing (tests/viewer_part_motion.js)
  // the item's layers of one layerKey as a Lottie; undefined: not rigged for it yet
  async function partLottie(slot, item, layerKey, colorMap) {
    const key = rigKey(slot, item), e = manifest.items?.[key];
    if (!e || !(e.ready || []).includes(PREVIEW_MOTION) || !manifest.accessoryHash) return undefined;
    const done = e.motions[PREVIEW_MOTION];
    const baked = (manifest.accessories?.[item] || []).includes("tailsway") && done.own;
    const [acc, st, mo] = await Promise.all([
      loadJson("_tracks/_accessory.json", manifest.accessoryHash),
      loadJson(`${key}/static.json`, e.static),
      baked ? loadJson(`${key}/${PREVIEW_MOTION}.json`, done.at) : null]);
    if (!acc || !st || (baked && !mo)) return undefined;
    const tracks = { fr: acc.fr, op: manifest.motions?.[PREVIEW_MOTION]?.frames || acc.op,
                     bones: acc.bones, boneOpacity: acc.boneOpacity || {} };
    const { bones, parts } = itemLayers([st, mo], tracks, colorMap, 1, (m) => m.layerKey === layerKey);
    parts.forEach((p, i) => { p.order = i; });
    return lottieOf(parts, bones, tracks, `${item}:${layerKey}`);
  }
  // after drawAvatar: the moving items' layers (frame.children follow r.parts) become players
  async function showPartMotions(r) {
    const token = ++partToken;
    window.studioMovingParts = [];
    if (!SERVER || !manifest) return;
    const frame = $("frame"), moving = [], need = new Set();
    for (const [i, p] of r.parts.entries()) {
      if (!(manifest.accessories?.[p.itemId] || []).length) continue;
      const data = await partLottie(p.slotKey, p.itemId, p.layerKey, r.colorMap);
      if (token !== partToken) return;  // the preview was drawn again meanwhile
      if (data === undefined) { need.add(`${p.slotKey}/${p.itemId}`); continue; }
      if (!data) continue;
      const div = frame.children[i];
      frame._anims = frame._anims.filter((a) => (a.wrapper === div ? (a.destroy(), false) : true));
      div.replaceChildren();
      const a = lottie.loadAnimation({ container: div, renderer: "svg", loop: true, autoplay: motion, animationData: data });
      if (!motion) a.goToAndStop(0, true);
      frame._anims.push(a);
      moving.push(`${p.slotKey}/${p.itemId}/${p.layerKey}`);
    }
    window.studioMovingParts = moving;
    rigForPreview([...need].filter((k) => !partRigged.has(k)));
  }
  async function rigForPreview(keys) {
    if (!keys.length) return;
    keys.forEach((k) => partRigged.add(k));  // asked once: a failed item stays still, not asked again
    toast("움직이는 아이템을 준비하고 있습니다…");
    try {
      const job = await fetchJson("api/jobs", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items: keys.map((k) => k.split("/")), motions: [PREVIEW_MOTION], label: "편집 미리보기" }),
      });
      let state = job.state;
      while (state !== "done" && state !== "failed") {
        await new Promise((res) => setTimeout(res, 700));
        state = (await fetchJson(`api/jobs/${job.id}`)).state;
      }
      await refreshManifest();
      noteBox("edit-fail", "");
    } catch (e) { noteBox("edit-fail", "미리보기 모션을 준비하지 못했습니다: " + e.message); return; }
    if (mode !== "motion") renderPreview();
  }

  // ---------------------------------------------------------------- the player under the preview
  const currentPlayer = () => ($("frame")._anims || [])[$("frame")._active || 0];
  $("btn-play").onclick = () => {
    const a = currentPlayer();
    // (the 리깅 tab's held pose is the engine's canvas, nothing to play: ▶ plays the pose in and out, as 재생 does)
    if (!a && mode === "rig") { rigSend("play"); return; }
    if (!a) return;
    rigPaused = !rigPaused;
    if (rigPaused) a.pause();
    else { if (a.currentFrame >= a.totalFrames - 1) a.goToAndPlay(0, true); else a.play(); }
    $("btn-play").textContent = rigPaused ? "▶" : "❚❚";
    if (mode === "acting" && rigPaused && actingRunning) { actingStop(); renderActingNeed(); }  // paused here: 중지 too
  };
  $("scrub").oninput = () => {
    const a = currentPlayer();
    if (!a) return;
    rigPaused = true; a.goToAndStop(Number($("scrub").value), true);
    $("btn-play").textContent = "▶";
  };
  // the player's end: how long the whole play is (where in it, the bar shows)
  function playerLength(op, fr) { $("frame-label").textContent = `${fr ? (op / fr).toFixed(1) : "0.0"}초`; }
  $("speed").onchange = () => {
    ($("frame")._anims || []).forEach((a) => a.setSpeed(Number($("speed").value)));
    $("speed-options").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.speed === $("speed").value)));
  };
  // the gear opens the settings under the player (the speed, the loop), and closes them again
  $("btn-player-more").onclick = (e) => {
    const open = $("player-more").hidden;
    $("player-more").hidden = !open;
    e.currentTarget.setAttribute("aria-expanded", String(open));
  };
  $("speed-options").querySelectorAll("button").forEach((b) => b.onclick = () => {
    $("speed").value = b.dataset.speed;
    $("speed").onchange();
  });
  $("loop").onchange = () => { const a = currentPlayer(); if (a) a.loop = $("loop").checked; };
