// Avatar Studio (모션 of 파츠 v1: composing a motion from the rigged store, its cards, making them; what the other tabs use too: store.js).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // ---------------------------------------------------------------- 모션: composing
  const STATUS_TEXT = { ok: "생성됨", partial: "일부 모션만", missing: "없음", error: "오류" };
  let rigMotion = "idle", rigFilter = "all", rigEditing = false;  // rigEditing: 내보내기 or 릴리즈 표시 (cards picked with checkboxes)
  let rigManaging = false;  // 릴리즈 표시: the picked cards are marked 테스트 / 릴리즈
  let rigToken = 0;

  {
    const compose = composeMotion;
    composeMotion = async (sel, name) => {
      const started = performance.now();
      try { return await compose(sel, name); } finally { reportTiming(`compose ${name}`, performance.now() - started); }
    };
  }
  function itemStatus(slot, item) {
    const e = manifest?.items?.[rigKey(slot, item)];
    if (!e) return "missing";
    if (e.error) return "error";
    const now = manifest.motionsNow || Object.keys(manifest.motions || {});
    const have = itemReady(slot, item);
    if (!now.some((m) => have.has(m))) return "missing";
    if (!now.every((m) => have.has(m))) return "partial";
    return "ok";
  }
  function statusChip(slot, item) {  // an item as the 모션 tab shows it: a capsule, its dot the item's state
    const st = manifest ? itemStatus(slot, item) : "missing";
    return `<span class="st-${st}" title="${esc(STATUS_TEXT[st])}">${esc(itemName(slot, item))}</span>`;
  }
  // a tab's items under its box, as the 모션 tab shows them
  const statusChips = (items) => items.map(([s, i]) => statusChip(s, i)).join("");
  function eyeCoverOpacity(span, frames, fade) {  // fragments.eye_cover_opacity
    if (!span) return null;
    const [on, off] = span, low = fade.opacity, n = fade.frames;
    if (on <= 0 && off >= frames) return { a: 0, k: low };
    const keys = [];
    for (const [t, v] of [[0, 100], [Math.max(0, on - n), 100], [on, low], [off, low],
                          [Math.min(frames, off + n), 100], [frames, 100]]) {
      if (keys.length && keys[keys.length - 1][0] === t) keys[keys.length - 1] = [t, v];
      else keys.push([t, v]);
    }
    return { a: 1, k: keys.map(([t, v], i) => (i < keys.length - 1
      ? { t, s: [v], o: { x: [0], y: [0] }, i: { x: [1], y: [1] } } : { t, s: [v] })) };
  }
  // motion types (pipeline/motion_types.py): a special item moves by its type's version of the
  // motions, which differs from a person's only in bone tracks (_tracks/<motion>@<type>.json)
  const DEDICATED_VERSIONS = new Set(["wave", "surprised", "scared", "angry", "hop", "celebrate"]);
  function motionTypeOf(sel) {  // motion_types.type_of_selection: {type, item, assigned}
    const item = selectedItemId("spitem", sel);
    const mt = manifest?.motionTypes || {};
    if (!item || !findItem("spitem", item)) {  // an animal suit worn as the outfit ("suit": its arms stay put)
      const suit = selectedItemId("setup", sel);
      if (suit && (mt.suits || []).includes(suit)) return { type: "suit", item: suit, assigned: true };
      // an outfit drawn with too many points to move with the legs ("legfix": the legs stay still)
      const heavy = (mt.legFixed || []).map((k) => k.split("/")).find(([s, i]) => selectedItemId(s, sel) === i);
      return heavy ? { type: "legfix", item: heavy[1], assigned: true } : { type: "human", item: null, assigned: false };
    }
    const t = mt.assigned?.[item];
    return t && t !== "human" && mt.types?.[t] ? { type: t, item, assigned: true }
      : { type: mt.default || "tub", item, assigned: false };
  }
  async function composeMotion(sel, motionName) {
    const r = resolveAvatar(sel);
    const visible = new Map();  // "slot/item" -> visible layerKeys
    for (const p of r.parts) {
      const k = `${p.slotKey}/${p.itemId}`;
      if (!visible.has(k)) visible.set(k, new Set());
      visible.get(k).add(p.layerKey);
    }
    const items = selectedItems(sel);
    const info = manifest?.motions?.[motionName];
    const mtype = motionTypeOf(sel).type;
    const trackFile = mtype === "human" ? `_tracks/${motionName}` : `_tracks/${motionName}@${mtype}`;
    const stamp = mtype === "human" ? info?.motionHash : info?.variants?.[mtype];
    let tracks = info ? await loadJson(`${trackFile}.json`, stamp) : null;
    if (!tracks) return { data: null, missing: [trackFile], background: r.background };
    // accessories' secondary motions (_tracks/_accessory.json): for acc_* bones the motion does not move
    const acc = manifest.accessoryHash ? await loadJson("_tracks/_accessory.json", manifest.accessoryHash) : null;
    if (acc) {
      const boneOpacity = Object.fromEntries(Object.entries(acc.boneOpacity || {}).filter(([b]) => !(b in tracks.bones)));
      tracks = { ...tracks, bones: { ...acc.bones, ...tracks.bones }, boneOpacity };
    }
    const loaded = await Promise.all(items.map(async ([slot, item]) => {
      const key = rigKey(slot, item), e = manifest.items?.[key];
      if (!e || !(e.ready || []).includes(motionName)) return null;
      const done = e.motions[motionName];
      // the item's own version for the motion type, when the store has one (the body under an animal suit, its arms
      // still: catalog_rig.type_fragment)
      const typed = done.types && mtype in done.types;
      const own = typed ? done.types[mtype] : done.own, file = typed ? `${motionName}@${mtype}` : motionName;
      const [st, mo] = await Promise.all([
        loadJson(`${key}/static.json`, e.static),
        own ? loadJson(`${key}/${file}.json`, done.at) : null]);
      return st && (!own || mo) ? { st, mo, coversEyes: !!e.coversEyes } : null;
    }));
    const face = selectedItemId("faceexpression", sel);
    // while the face says something the face items give way: one over the eyes nearly gone, the others dimmed
    const fade = eyeCoverOpacity(info.faceSpan, tracks.op, manifest.eyeCoverFade || { opacity: 10, frames: 6 });
    const itemFade = eyeCoverOpacity(info.faceSpan, tracks.op, manifest.faceItemFade || { opacity: 30, frames: 6 });
    let nextInd = 1;
    const parts = [], bones = [], missing = [];
    items.forEach(([slot, item], n) => {
      const it = loaded[n];
      if (!it) { missing.push(`${slot}/${item}`); return; }
      const shown = visible.get(`${slot}/${item}`) || new Set();
      const effects = slot !== "faceexpression" || item === face;
      const out = itemLayers([it.st, it.mo], tracks, r.colorMap, nextInd,
                             (m) => (m.layerKey === "effect" ? effects : shown.has(m.layerKey)));  // visibleWhen / rules
      nextInd = out.next;
      bones.push(...out.bones);
      for (const p of out.parts) {
        if (fade && it.coversEyes) p.layer.ks.o = structuredClone(fade);
        else if (itemFade && slot === "faceitem") p.layer.ks.o = structuredClone(itemFade);
        parts.push({ band: p.band, order: parts.length, layer: p.layer });
      }
    });
    return { data: lottieOf(parts, bones, tracks, motionName), missing, background: r.background };
  }
  window.studioCompose = async (sel, name) => {  // tests/viewer_compose.js (the 모션 tab may not have loaded yet)
    if (!manifest) await refreshManifest();
    return composeMotion(sel, name);
  };

  // the avatar the motions are for: the combination on the left (the editor's)
  const avatarLabel = () => { const set = sets.find((x) => x.id === loadedSetId); return set ? set.name : "현재 아바타"; };
  const motionKind = (name) => (manifest?.motions?.[name]?.label || [])[0] || "";

  // the special item's motion type: buttons in the filter row, only while one is worn
  function renderMotionType(sel) {
    const { type, item, assigned } = motionTypeOf(sel);
    const nav = $("motion-type");
    nav.hidden = !item;
    if (!item) return nav.replaceChildren();
    const types = manifest.motionTypes?.types || {};
    const label = document.createElement("span");
    label.className = "label";
    label.textContent = "모션 타입";
    if (type === "suit") {  // an outfit's own type (catalog/fixes.json armsFixed): shown, not picked here
      nav.title = `${item} · 팔을 움직이면 소매가 어긋나는 옷(동물 옷·기모노)이라 팔은 움직이지 않고, 팔 동작은 몸으로 대신합니다`;
      const chip = button(types[type] || type, true, () => {});
      chip.dataset.type = type; chip.disabled = true;
      return nav.replaceChildren(label, chip);
    }
    if (type === "legfix") {  // found by the item's points (regions.HEAVY_POINTS): shown, not picked here
      nav.title = `${item} · 꼭짓점이 너무 많은 옷이라 다리는 움직이지 않습니다(모션 용량이 수십 배로 커집니다)`;
      const chip = button(types[type] || type, true, () => {});
      chip.dataset.type = type; chip.disabled = true;
      return nav.replaceChildren(label, chip);
    }
    nav.title = `${item}` + (assigned ? "" : ` · 미지정: ${types[type] || type}(으)로 동작`) +
      " · 몸이 다른 스페셜 아이템은 이 타입의 모션으로 움직입니다";
    nav.replaceChildren(label, ...Object.entries(types).filter(([t]) => !["human", "suit", "legfix"].includes(t)).map(([t, text]) => {
      const b = button(text, t === type, () => pickMotionType(item, t));
      b.dataset.type = t;
      return b;
    }));
  }
  async function pickMotionType(item, t) {
    try {
      await fetchJson(`api/motion-types/${encodeURIComponent(item)}`, {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ type: t }) });
      await refreshManifest();
      window.studioMotionTypeSaved = (window.studioMotionTypeSaved || 0) + 1;  // tests/viewer_motion_type.js
      toast(`${item}의 모션 타입을 저장했습니다`);
    } catch (err) { toast("모션 타입을 저장하지 못했습니다: " + err.message); }
    renderMotion();
  }
  async function renderMotion() {
    $("motion-offline").hidden = SERVER;
    $("motion-main").hidden = !SERVER;
    const frame = $("frame");
    if (!SERVER) { drawAvatar(frame, selection, { animate: motion, emoji: showEmoji }); return; }
    if (!manifest) {
      try { await refreshManifest(); }
      catch (e) { $("motion-summary").hidden = false; $("motion-summary").textContent = "서버에서 생성 상태를 받지 못했습니다: " + e.message; return; }
    }
    $("current").innerHTML = `모션 · <b>${esc(avatarLabel())}</b>`;
    if (!manifest.motions?.[rigMotion]) rigMotion = "idle";  // (the picked motion is gone, deleted elsewhere)
    if (!trashAsked) { trashAsked = true; refreshTrash(); }
    const sel = selection;
    const face = selectedItemId("faceexpression", sel) || "";
    const faceOk = FACE_PREFIXES.some((p) => face.startsWith(p));
    $("motion-warn").hidden = faceOk;
    $("motion-warn").innerHTML = faceOk ? "" :
      `이 아바타의 얼굴(<code>${esc(face || "없음")}</code>)은 아직 모션을 지원하지 않습니다. 지금은 인상 1~4 얼굴만 됩니다. <b>아이템</b> 탭에서 얼굴을 바꿔 주세요.`;
    renderMotionType(sel);
    const items = selectedItems(sel).map(([s, i]) => ({ slot: s, item: i, status: itemStatus(s, i) }));
    const count = (st) => items.filter((x) => x.status === st).length;
    // the items not made (none, some motions only, failed) as chips; nothing when all are made (a line of all ok said
    // nothing). How many is #motion-need's
    const unmade = items.filter((x) => x.status !== "ok");
    $("motion-items").innerHTML = unmade.map((x) => statusChip(x.slot, x.item)).join("");
    $("motion-items").hidden = !unmade.length;
    // a motion plays when every item of the set has its fragment
    const ready = (name) => faceOk && items.every((x) => {
      return itemReady(x.slot, x.item).has(name);
    });
    const busy = rigJob && (rigJob.state === "queued" || rigJob.state === "running");
    $("motion-summary").hidden = true;  // (only for a manifest the server could not give)
    rigCtx = { sel, items, faceOk, busy, ready };
    updatePickButtons();
    const notReady = Object.keys(manifest.motions || {}).filter((n) => !ready(n)).length;
    const todo = items.filter((x) => x.status !== "ok").length;
    // the box says what is missing and why; the count line under it only when there is no box
    $("motion-need").hidden = !faceOk || !notReady;
    const errors = count("error") ? ` (오류 ${count("error")}개 포함)` : "";
    $("motion-need-text").textContent = manifest.previousFormat
        ? `저장 형식이 바뀌어 아이템 ${todo}개를 다시 생성해야 합니다${errors}. 그 전에는 모션 ${notReady}개를 재생할 수 없습니다.`
        : `생성이 필요한 아이템이 ${todo}개${errors} 있어 모션 ${notReady}개를 재생할 수 없습니다. 생성하면 모두 재생됩니다.`;
    needBusy("motion-need", "끝나면 모션이 나타납니다.");  // a job going: its progress there (shown for it, if it was not)
    $("btn-gen-inline").hidden = !!busy;
    $("btn-reset-inline").hidden = !!busy;
    $("btn-reset-inline").disabled = items.every((x) => x.status === "missing");  // nothing made yet
    renderMotionFilter();
    markPicked();
    renderMotionActions();
    await renderMotionCards(sel, ready);
    await playRig(sel, ready(rigMotion));
  }

  function renderMotionFilter() {
    const kinds = [["all", "전체"], ["동작", "동작"], ["감정", "감정"]];
    $("motion-filter").replaceChildren(...kinds.map(([k, text]) => button(text, rigFilter === k, () => {
      rigFilter = k; renderMotion();
    })));
  }

  // a motion's card, the 아바타 tab's and the 릴리즈 tab's (package.js): its thumbnail frame, 「생성 필요」 when this avatar has
  // not got its pieces, the pick checkbox (checked: picked; onCheck(on) as it changes), the 릴리즈 표시 badge, its name and length.
  // info: that line (the 릴리즈 tab's; the 아바타 tab says it on the preview: renderMotionInfo). -> {name, card, frame, playable, pick}
  const motionLine = (name) => { const m = manifest.motions[name]; return `${name} · ${(m.frames / m.fps).toFixed(1)}초 · ${m.parts || "v1"}`; };  // (parts: catalog_rig.PARTS; a manifest rigged before it, v1)
  function motionCard(name, { playable, checked, onCheck, info: line = true }) {
    const info = manifest.motions[name];
    const card = document.createElement("div");
    card.className = "card" + (playable ? "" : " pending") + (checked ? " checked" : "");
    card.dataset.motion = name;
    const wrap = document.createElement("div");
    wrap.className = "thumbwrap";
    const frame = document.createElement("div");
    frame.className = "frame mini";
    wrap.appendChild(frame);
    if (!playable) wrap.insertAdjacentHTML("beforeend", `<span class="need">생성 필요</span>`);
    // 릴리즈 표시's mark (catalog_rig.store_info "stage"): 릴리즈 goes into the engine package and the 릴리즈 tab, 테스트 does not
    const stage = info.stage === "release" ? "release" : "test";
    wrap.insertAdjacentHTML("beforeend", stage === "release"
      ? `<span class="stage release" title="릴리즈: 서비스에 쓰입니다(「출시」 메뉴, 엔진 패키지)">릴리즈</span>`
      : `<span class="stage test" title="테스트: 서비스에 쓰이지 않습니다. 「릴리즈 표시」에서 바꿉니다">테스트</span>`);
    const pick = document.createElement("label");
    pick.className = "pick";
    pick.title = "선택";
    pick.innerHTML = `<input type="checkbox" aria-label="${esc(motionLabel(name))} 선택"${checked ? " checked" : ""}>`;
    pick.onclick = (e) => e.stopPropagation();
    pick.querySelector("input").onchange = (e) => {
      card.classList.toggle("checked", e.target.checked);
      onCheck(e.target.checked);
    };
    wrap.appendChild(pick);
    card.appendChild(wrap);
    card.insertAdjacentHTML("beforeend", `<div class="name">${esc(motionLabel(name))}</div>` + (line ? `<div class="dur">${esc(motionLine(name))}</div>` : ""));
    if (!playable) card.title = "생성하면 재생할 수 있습니다";
    const toggle = () => { const input = pick.querySelector("input"); input.checked = !input.checked; input.onchange({ target: input }); };
    return { name, card, frame, playable, toggle };
  }
  // the cards' thumbnails on this avatar: the still combination for the ones not made, then one after another a still of
  // the made ones (live(): false once the cards are drawn again, and the rest is left)
  async function drawMotionThumbs(built, sel, live) {
    for (const b of built.filter((x) => !x.playable)) drawAvatar(b.frame, sel, { emoji: false });
    for (const b of built.filter((x) => x.playable)) {  // one after another: fetch + compose + a still thumbnail
      const { data, background } = await composeMotion(sel, b.name);
      if (!live()) return;
      b.frame.style.background = background || "#fff";
      if (!data) continue;
      const holder = document.createElement("div");
      holder.className = "layer";
      b.frame.appendChild(holder);
      const anim = lottie.loadAnimation({ container: holder, renderer: "svg", loop: true, autoplay: false, animationData: data });
      anim.goToAndStop(Math.floor(data.op / 2), true);  // a still thumbnail
      b.frame._anims = [anim];
    }
  }

  async function renderMotionCards(sel, ready) {
    const token = ++rigToken;
    const cards = $("motion-cards");
    cards.classList.toggle("editing", rigEditing);
    cards.querySelectorAll(".frame").forEach(destroyAvatar);
    const names = Object.keys(manifest.motions || {}).filter((n) => rigFilter === "all" || motionKind(n) === rigFilter);
    const built = names.map((name) => {
      const b = motionCard(name, { playable: ready(name), checked: rigChecked.has(name), info: false, onCheck: (on) => {
        on ? rigChecked.add(name) : rigChecked.delete(name);
        updatePickButtons();
      } });
      if (isPicked(name)) b.card.classList.add("selected");
      b.card.onclick = () => {
        if (rigEditing) { b.toggle(); return; }
        if (isPicked(name)) { rigActionsClosed = true; renderMotionActions(); markPicked(); return; }  // (picked again: let go, the preview as it is)
        rigMotion = name; rigActionsClosed = false;  // (a card picked brings the bar back after its ✕)
        renderMotion();  // (one not generated yet too: the bar under the cards makes it, the preview rests)
      };
      return b;
    });
    // the '+' card, first whatever the filter: the maker of a new motion (create.js)
    const add = document.createElement("div");
    add.className = "card new-motion";
    add.title = "말로 부탁해 새 모션을 만듭니다";
    add.innerHTML = `<div class="thumbwrap"><div class="plus" aria-hidden="true">+</div></div>` +
      `<div class="name">새 모션 만들기</div>`;
    add.onclick = () => openCreate();
    cards.replaceChildren(add, ...built.map((b) => b.card));
    await drawMotionThumbs(built, sel, () => token === rigToken);
  }

  // the motion on the preview (its name, length and parts, and the special item's version when it plays one of its own), in the
  // preview's bottom left corner; none out of the tab
  function renderMotionInfo(sel) {
    const info = mode === "motion" && manifest?.motions?.[rigMotion], mt = info && motionTypeOf(sel).type;
    $("motion-info").hidden = !info;
    if (!info) return;
    // (legfix: only the motions that turn a leg differ from the person's)
    const differs = mt === "legfix" ? info.variants?.[mt] !== info.motionHash : DEDICATED_VERSIONS.has(rigMotion);
    $("motion-info").textContent = $("motion-info").title = motionLine(rigMotion) + (mt !== "human" && differs ? ` · ${manifest.motionTypes?.types?.[mt] || mt} 버전` : "");
  }
  // the picked card's mark goes with its bar: no mark while the bar is closed (✕, the card picked again, the '+' card)
  const isPicked = (name) => !rigActionsClosed && name === rigMotion;
  function markPicked() {
    $("motion-cards").querySelectorAll(".card").forEach((card) => card.classList.toggle("selected", isPicked(card.dataset.motion)));
  }
  let playerToken = 0;
  // what the motion costs a player (a phone): the Lottie's layers, its size, its frames, the points drawn and the paths
  // whose shape is keyed. A dot turns orange, then red, past PERF_LIMITS (to tune: the middle motion is 0.2 MB, 33
  // layers; a knit skirt of 15,000 points flaring with the legs was 18 MB)
  const PERF_LIMITS = { bytes: [1e6, 3e6], layers: [80, 150], points: [3000, 10000], keys: [1500, 5000] };
  function motionPerf(data) {
    let points = 0, moving = 0, keys = 0;
    const walk = (o) => {
      if (Array.isArray(o)) return o.forEach(walk);
      if (!o || typeof o !== "object") return;
      if (o.ty === "sh" && o.ks) {
        if (o.ks.a === 1) { moving++; keys += o.ks.k.length; points += o.ks.k[0]?.s?.[0]?.v?.length || 0; }
        else points += o.ks.k?.v?.length || 0;
      }
      Object.values(o).forEach(walk);
    };
    walk(data.layers);
    return { bytes: new Blob([JSON.stringify(data)]).size, layers: data.layers.length,
             bones: data.layers.filter((l) => l.ty === 3).length, frames: data.op, fps: data.fr, points, moving, keys };
  }
  function renderMotionPerf(data) {
    if (!data) return $("motion-perf").replaceChildren();
    const p = motionPerf(data), level = (k) => (p[k] >= PERF_LIMITS[k][1] ? "st-error" : p[k] >= PERF_LIMITS[k][0] ? "st-partial" : "st-ok");
    const size = p.bytes >= 1e6 ? `${(p.bytes / 1e6).toFixed(1)}MB` : `${Math.round(p.bytes / 1e3)}KB`;
    const mt = motionTypeOf(rigCtx.sel || selection).type;
    const chips = [
      [level("bytes"), `용량 ${size}`, "합쳐진 Lottie JSON의 크기(압축 전)"],
      [level("layers"), `레이어 ${p.layers}`, `그림 ${p.layers - p.bones}개 + 뼈 ${p.bones}개`],
      ["st-ok", `프레임 ${p.frames} · ${(p.frames / p.fps).toFixed(1)}초`, `${p.fps}fps`],
      [level("points"), `꼭짓점 ${p.points.toLocaleString()}`, "매 프레임 그리는 패스의 꼭짓점 수"],
      [level("keys"), `움직이는 패스 ${p.moving} · 키 ${p.keys.toLocaleString()}`, "모양이 프레임마다 바뀌는 패스와 그 키프레임 수(용량의 대부분)"],
      ...(mt !== "human" ? [["st-missing", manifest.motionTypes?.types?.[mt] || mt, "이 조합의 모션 타입"]] : [])];
    $("motion-perf").innerHTML = chips.map(([cls, text, title]) => `<span class="${cls}" title="${esc(title)}">${esc(text)}</span>`).join("");
  }
  // whether the job going makes the picked motion of the set: a generate job (not a 초기화) of that motion (or of all)
  // over an item of the set that does not have it yet (a job that names no items: taken to)
  function rigMaking() {
    if (!jobBusy() || rigJob.action !== "generate" || !rigCtx.faceOk) return false;
    if (rigJob.motions && !rigJob.motions.includes(rigMotion)) return false;
    const keys = new Set((rigJob.items || []).map(([s, i]) => rigKey(s, i)));
    return !keys.size || rigCtx.items.some((x) => !itemReady(x.slot, x.item).has(rigMotion) && keys.has(rigKey(x.slot, x.item)));
  }
  async function playRig(sel, playable) {
    renderMotionPerf(null);
    renderMotionInfo(sel);
    frameBusy(false);
    const token = ++playerToken;
    const frame = $("frame");
    frame._active = 0;
    if (!playable) {  // not generated yet: the still combination, the ring over it while a job makes it (pollJob draws
      drawAvatar(frame, sel, { animate: false, emoji: false });  // the tab again when it is done: then it plays)
      frameBusy(rigMaking());
      $("scrub").max = 0; playerLength(0);
      return;
    }
    const { data, missing, background } = await composeMotion(sel, rigMotion);
    if (token !== playerToken) return;
    destroyAvatar(frame);
    frame.style.background = background || "#fff";
    if (!data) { frame.innerHTML = `<p class="empty" style="padding:16px">생성된 모션이 없습니다</p>`; return; }
    if (missing.length) toast(`조각이 없는 아이템 ${missing.length}개는 빠졌습니다`);
    renderMotionPerf(data);
    const holder = document.createElement("div");
    holder.className = "layer";
    frame.appendChild(holder);
    const anim = lottie.loadAnimation({ container: holder, renderer: "svg", loop: $("loop").checked,
                                        autoplay: !rigPaused, animationData: data });
    anim.setSpeed(Number($("speed").value));
    if (rigPaused) anim.goToAndStop(0, true);
    frame._anims = [anim];
    $("scrub").max = String(data.op - 1);
    const show = () => {
      const f = Math.floor(anim.currentFrame);
      $("scrub").value = String(f);
      playerLength(data.op, data.fr);
    };
    anim.addEventListener("enterFrame", show);
    anim.addEventListener("complete", () => { rigPaused = true; $("btn-play").textContent = "▶"; });
    show();
    $("btn-play").textContent = rigPaused ? "▶" : "❚❚";
  }
  // The row's 내보내기 · 릴리즈 표시 · 휴지통 (setMotionTool): one open at a time, its button pressed (its words do not change),
  // a box under the row with its title, what it does and 닫기. 내보내기: the cards picked with checkboxes, the box doing it
  // to the picked ones (생성, Lottie · GIF · 데이터 내보내기, 초기화). 릴리즈 표시 picks them the same way, its box marking them
  // 테스트 or 릴리즈 (markMotions). 휴지통: the motions deleted (renderTrash).
  const PICK_ONLY = ["btn-gen-picked", "btn-export-picked", "btn-export-picked-gif", "btn-export-picked-data",
                     "btn-del-picked"];
  const MANAGE_ONLY = ["btn-mark-test", "btn-mark-release"];
  const TOOL_NOTES = {
    export: "카드를 골라 생성하거나 파일로 내보냅니다(output/<날짜_번호>). 초기화는 생성한 조각만 지웁니다",
    tag: "릴리즈: 서비스(엔진 패키지 · 「출시」 메뉴)에 들어갑니다 · 테스트: 서비스에 들어가지 않습니다",
  };
  function setPicking(on, manage = false) {
    rigEditing = on;
    rigManaging = on && manage;
    if (on && trashOpen()) { $("btn-trash").setAttribute("aria-pressed", "false"); renderTrash(); }  // (one box at a time)
    $("btn-pick-motions").setAttribute("aria-pressed", String(on && !manage));
    $("btn-manage-motions").setAttribute("aria-pressed", String(rigManaging));
    $("motion-edit-title").textContent = rigManaging ? "릴리즈 표시" : "내보내기";
    $("motion-edit-note").textContent = TOOL_NOTES[rigManaging ? "tag" : "export"];
    PICK_ONLY.forEach((id) => { $(id).hidden = rigManaging; });
    MANAGE_ONLY.forEach((id) => { $(id).hidden = !rigManaging; });
    $("motion-edit-bar").hidden = !rigEditing;
    $("motion-cards").classList.toggle("editing", rigEditing);
    renderMotionActions();  // (the bar gives way while motions are picked)
    if (!rigEditing) {  // leaving edit mode clears the picks
      rigChecked.clear();
      $("motion-cards").querySelectorAll(".card").forEach((c) => {
        c.classList.remove("checked");
        const input = c.querySelector(".pick input");
        if (input) input.checked = false;
      });
    }
    updatePickButtons();
  }
  $("btn-pick-motions").onclick = () => setPicking(!(rigEditing && !rigManaging));
  $("btn-manage-motions").onclick = () => setPicking(!rigManaging, true);
  $("btn-motion-edit-close").onclick = () => setPicking(false);

  // ---------------------------------------------------------------- the picked motion's bar, and the 휴지통
  // The bar under the cards (편집 / 삭제 / 생성 of the picked motion, any card, also one not generated yet). Hidden while
  // 선택 picks motions (the cards mean something else then), or for a name the manifest lacks.
  // Its ✕ closes it till a card is picked again
  let rigActionsClosed = false;
  function renderMotionActions() {
    const bar = $("motion-actions"), name = rigMotion;
    bar.hidden = !manifest?.motions?.[name] || rigEditing || rigActionsClosed;
    if (bar.hidden) return;
    const made = !!rigCtx.ready?.(name), mine = isUserMotion(name);
    $("motion-actions-name").textContent = `${motionLabel(name)} (${name})`;
    const trash = $("btn-motion-trash");
    trash.disabled = !mine;  // (the motions of the code are not deleted)
    trash.title = mine ? "휴지통으로 옮깁니다. 휴지통에서 복구할 수 있습니다" : "기본 모션은 지울 수 없습니다";
    const edit = $("btn-motion-edit");
    edit.title = "이 모션을 베이스로 새 모션을 만듭니다";
    const gen = $("btn-motion-gen");
    gen.textContent = made ? "다시 생성" : "생성";
    gen.disabled = !rigCtx.faceOk || !!rigCtx.busy;
    gen.title = !rigCtx.faceOk ? "이 아바타의 얼굴은 아직 모션을 지원하지 않습니다. 아이템 탭에서 인상 1~4 얼굴로 바꿔 주세요"
      : rigCtx.busy ? "다른 작업이 끝난 뒤에 할 수 있습니다"
      : made ? "이 모션의 조각을 아이템마다 다시 만들어 덮어씁니다" : "이 모션의 조각을 아이템마다 만듭니다. 만들면 재생됩니다";
  }
  $("btn-motion-actions-close").onclick = () => { rigActionsClosed = true; renderMotionActions(); markPicked(); };
  // the '+' card (create.js openCreate) lets the pick go: the picked motion idle again (as when the tab opens), its bar closed
  function releaseMotionPick() { rigMotion = "idle"; rigActionsClosed = true; }
  $("btn-motion-edit").onclick = () => editMotion(rigMotion);
  $("btn-motion-gen").onclick = () => startJob({ motions: [rigMotion], force: true });
  $("btn-motion-trash").onclick = () => trashMotion(rigMotion);

  const userMotionsPost = (body) => fetchJson("api/user-motions", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  // 삭제: a designer motion's file to the trash and its rigged fragments removed (a delete job, followed as the jobs are when
  // none is going). The motion leaves the picks: the picked one goes back to idle, the checks lose it.
  async function trashMotion(name) {
    if (!isUserMotion(name)) return;
    const what = `'${motionLabel(name)}'(${name})`;
    if (!confirm(`${what}\n휴지통으로 옮깁니다. 휴지통에서 복구할 수 있고, 아이템마다 만든 조각은 지워집니다`)) return;
    let got;
    try { got = await userMotionsPost({ action: "delete", name }); }
    catch (e) { toast("지우지 못했습니다: " + e.message); return; }
    rigChecked.delete(name);
    if (rigMotion === name) rigMotion = "idle";
    try { await refreshManifest(); } catch { /* keep the old one */ }
    toast(`${what}을 휴지통으로 옮겼습니다` + (got.job ? " · 아이템 조각을 지우는 중" : ""));
    if (got.job && !jobBusy()) { rigJob = got.job; pollJob(got.job.id); }
    refreshTrash();
    if (mode === "motion") renderMotion();
  }

  // 릴리즈 표시: the picked motions marked 테스트 or 릴리즈 (the server's mark_motions); the cards drawn again with their badges.
  // A designer motion that draws a graphic of its own is refused 릴리즈 (the engine cannot draw it yet): the toast says so
  async function markMotions(stage) {
    const names = [...rigChecked];
    if (!names.length) return;
    const word = stage === "release" ? "릴리즈" : "테스트";
    let got;
    try { got = await userMotionsPost({ action: "mark", names, stage }); }
    catch (e) { toast("표시하지 못했습니다: " + e.message); return; }
    try { await refreshManifest(); } catch { /* keep the old one */ }
    const refused = got.refused || [];
    toast(`${got.marked.length}개를 ${word}로 표시했습니다` +
          (refused.length ? ` · ${refused.length}개는 못 함: ${motionLabel(refused[0].name)} — ${refused[0].reason}` : ""));
    if (mode === "motion") renderMotion();
  }
  $("btn-mark-test").onclick = () => markMotions("test");
  $("btn-mark-release").onclick = () => markMotions("release");

  // 휴지통 (n) on the filter row: the count (asked of the server when the tab first draws and after each change), and the
  // list of the deleted designer motions under the row. The server's words go in as text only.
  // trashError: why the last ask failed ("" when it did not). The count stays as it was; the open panel says it could not read
  // the trash (not that it is empty: it may not be) in place of the list, which may be out of date.
  let trashItems = [], trashAsked = false, trashError = "";
  const trashOpen = () => $("btn-trash").getAttribute("aria-pressed") === "true";
  async function refreshTrash() {
    try { trashItems = (await userMotionsPost({ action: "trashed" })).items || []; trashError = ""; }
    catch (e) { trashError = String(e.message || e) || "알 수 없는 오류"; }
    $("btn-trash").textContent = `휴지통 (${trashItems.length})`;
    renderTrash();
  }
  function localStamp(iso) {  // "YYYY-MM-DD HH:MM" in the local time of an ISO time ("" when it is none)
    const d = new Date(iso), p = (n) => String(n).padStart(2, "0");
    return isNaN(d) ? "" : `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }
  function renderTrash() {
    const box = $("motion-trash");
    box.hidden = !trashOpen();
    if (box.hidden) return;
    const text = (tag, cls, value) => Object.assign(document.createElement(tag), { className: cls, textContent: value });
    const head = text("div", "tool-head", "");
    head.append(text("b", "", "휴지통"),
                text("span", "note", "지운 디자이너 모션입니다. 복구하면 모션 목록에 다시 들어오고, 생성하면 재생됩니다"),
                text("span", "spacer", ""),
                button("닫기", null, () => { $("btn-trash").setAttribute("aria-pressed", "false"); renderTrash(); }));
    box.replaceChildren(head);
    box.classList.toggle("bad", !!trashError);
    if (trashError) { box.append(text("p", "empty", `휴지통을 읽지 못했습니다: ${trashError}`)); return; }
    if (!trashItems.length) { box.append(text("p", "empty", "휴지통이 비어 있습니다")); return; }
    const list = document.createElement("ul");
    for (const it of trashItems) {
      const li = document.createElement("li"), what = text("span", "what", "");
      what.append(text("span", "", String(it.label)),
                  text("span", "where", `${it.name} · 지운 때 ${localStamp(it.trashed)}`));
      const restore = button("복구", null, () => restoreMotion(it, li));
      const purge = button("영구 삭제", null, () => purgeMotion(it, li));
      purge.classList.add("danger");
      li.append(what, restore, purge);
      list.append(li);
    }
    box.append(list);
  }
  $("btn-trash").onclick = () => {
    if (!trashOpen() && rigEditing) setPicking(false);  // (one box at a time: 내보내기 or 릴리즈 표시 closes, its picks let go)
    $("btn-trash").setAttribute("aria-pressed", String(!trashOpen()));
    renderTrash();
    if (trashOpen()) refreshTrash();  // (the list as the folder has it now)
  };
  const lockRow = (li) => li.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  async function restoreMotion(it, li) {
    lockRow(li);
    try {
      const got = await userMotionsPost({ action: "restore", id: it.id });
      try { await refreshManifest(); } catch { /* the list shows it next time */ }
      toast(`복구했습니다: ${motionLabel(got.name)} (${got.name}). 생성하면 재생됩니다`);
    } catch (e) { toast("복구하지 못했습니다: " + e.message); }
    await refreshTrash();
    if (mode === "motion") renderMotion();
  }
  async function purgeMotion(it, li) {
    if (!confirm(`'${it.label}'(${it.name})을 영구 삭제할까요? 되돌릴 수 없습니다.`)) return;
    lockRow(li);
    try {
      await userMotionsPost({ action: "purge", id: it.id });
      toast(`'${it.label}'(${it.name})을 영구 삭제했습니다`);
    } catch (e) { toast("영구 삭제하지 못했습니다: " + e.message); }
    await refreshTrash();
  }

  // ---------------------------------------------------------------- making, resetting and giving out the motions picked
  let rigCtx = { sel: {}, items: [], faceOk: false, busy: false };
  const rigChecked = new Set();  // motions picked with the card checkboxes
  let rigExporting = false;  // 내보내기 going (exportMotions)
  let rigDataExporting = false;  // 데이터 내보내기 going (exportData)
  const visibleMotionNames = () => Object.keys(manifest?.motions || {})
    .filter((n) => rigFilter === "all" || motionKind(n) === rigFilter);
  // how many of the set's items have the motion's fragment
  const motionHave = (name) => rigCtx.items.filter((x) => itemReady(x.slot, x.item).has(name)).length;
  function updatePickButtons() {
    const picked = [...rigChecked];
    const names = visibleMotionNames();
    const all = $("pick-all");
    all.disabled = !names.length;
    all.checked = names.length > 0 && names.every((n) => rigChecked.has(n));
    all.indeterminate = !all.checked && names.some((n) => rigChecked.has(n));
    // (what the two marks of 릴리즈 표시 mean is the box's first line: motion.js TOOL_NOTES)
    $("pick-count").textContent = picked.length ? `${picked.length}개 선택` : "카드를 눌러 고릅니다";
    $("btn-gen-picked").textContent = picked.length ? `생성 (${picked.length})` : "생성";
    $("btn-del-picked").textContent = picked.length ? `초기화 (${picked.length})` : "초기화";
    $("btn-gen-picked").disabled = !picked.length || !rigCtx.faceOk || rigCtx.busy;
    $("btn-del-picked").disabled = !picked.length || rigCtx.busy || !picked.some((n) => motionHave(n));
    const exportable = picked.filter((n) => rigCtx.ready?.(n)).length;
    if (!rigExporting) $("btn-export-picked").textContent = exportable ? `Lottie 내보내기 (${exportable})` : "Lottie 내보내기";
    $("btn-export-picked").disabled = !exportable || rigExporting;
    if (!rigExporting) $("btn-export-picked-gif").textContent = exportable ? `GIF로 내보내기 (${exportable})` : "GIF로 내보내기";
    $("btn-export-picked-gif").disabled = !exportable || rigExporting;
    // (데이터 내보내기: the engine's data of the picked motions for this avatar's items, made or not)
    if (!rigDataExporting) $("btn-export-picked-data").textContent = picked.length ? `데이터 내보내기 (${picked.length})` : "데이터 내보내기";
    $("btn-export-picked-data").disabled = !picked.length || rigDataExporting;
    // (릴리즈 표시: any motion can be marked, made or not)
    $("btn-mark-test").textContent = picked.length ? `테스트 (${picked.length})` : "테스트";
    $("btn-mark-release").textContent = picked.length ? `릴리즈 (${picked.length})` : "릴리즈";
    $("btn-mark-test").disabled = $("btn-mark-release").disabled = !picked.length;
  }
  $("pick-all").onchange = (e) => {
    visibleMotionNames().forEach((n) => (e.target.checked ? rigChecked.add(n) : rigChecked.delete(n)));
    $("motion-cards").querySelectorAll(".card").forEach((card) => {
      const input = card.querySelector(".pick input");
      if (input) { input.checked = e.target.checked; card.classList.toggle("checked", e.target.checked); }
    });
    updatePickButtons();
  };
  // the motions reset (their fragments deleted, the motions stay in the list) from a selection's items, or from a list of
  // items (the 채팅: both avatars'), once confirmed
  function deleteMotions(names, { sel = selection, items = null, who = "이 아바타" } = {}) {
    if (!names.length) return;
    const what = names.length === 1 ? `'${motionLabel(names[0])}' 모션을` : `모션 ${names.length}개를`;
    if (!confirm(`${who}의 아이템 ${(items || selectedItems(sel)).length}개에서 ${what} 초기화할까요?\n` +
                 "생성 결과는 아이템 단위로 공유되므로, 같은 아이템(기본 몸·얼굴 포함)을 쓰는 다른 아바타에서도 사라집니다.")) return;
    startJob({ motions: names, action: "delete", sel, items });
  }
  $("btn-gen-picked").onclick = () => startJob({ motions: [...rigChecked], force: true });  // overwrite
  $("btn-del-picked").onclick = () => deleteMotions([...rigChecked]);
  // 내보내기: the picked motions composed as the preview plays them, each saved by the server as a Lottie JSON in
  // output/<YYYY-MM-DD_NN>/<motion>.json (kind "lottie", POST api/export/lottie) or as a GIF in <motion>.gif (kind "gif",
  // POST api/motion-create/export-gif: to share and look at, it cannot be taken in again), one new folder per 내보내기;
  // the ones not generated for this avatar are left out
  async function exportMotions(names, kind = "lottie") {
    const gif = kind === "gif", button = $(gif ? "btn-export-picked-gif" : "btn-export-picked");
    const sel = rigCtx.sel, todo = names.filter((n) => rigCtx.ready?.(n));
    if (!todo.length) return;
    rigExporting = true;
    updatePickButtons();
    const saved = [], skipped = [];  // (skipped: GIFs the server refused, { name, message })
    try {
      for (const name of todo) {
        button.textContent = `${gif ? "GIF 만드는 중" : "내보내는 중"} ${saved.length + 1}/${todo.length}`;
        const { data } = await composeMotion(sel, name);
        if (!data) continue;
        try {
          saved.push(await fetchJson(gif ? "api/motion-create/export-gif" : "api/export/lottie", {
            method: "POST", headers: { "Content-Type": "application/json" },
            // (the first motion saved makes the folder, the rest go into it)
            // (a Lottie carries the avatar it was composed for)
            body: JSON.stringify({ motion: name, lottie: data, ...(gif ? {} : { selection: sel }),
                                   ...(saved.length ? { folder: saved[0].folderName } : {}) }),
          }));
        } catch (e) {
          // (the server refusing this motion's own Lottie as a GIF: a 400 saying "lottie: ..." (over 300 frames...): that
          // motion is left out and the rest go on. Any other failure stops the 내보내기, as a Lottie export's does: a 400
          // is also an export folder that cannot be written or a tool that is missing, which every motion would meet)
          if (!gif || e.status !== 400 || !e.message.startsWith("lottie:")) throw e;
          skipped.push({ name, message: e.message });
        }
      }
      const left = names.length - saved.length - skipped.length;
      // (the ones left out of a GIF 내보내기: the toast says why of the first, and is gone in 2 s; the notice below says how
      // many, and stays till it is closed. When every one was left out there is only the toast)
      if (skipped.length) toast(`GIF로 만들지 못해 건너뛴 모션 ${skipped.length}개: ${motionLabel(skipped[0].name)} — ${skipped[0].message}`);
      const leftOut = [...(left ? [`생성되지 않은 ${left}개는 뺐습니다`] : []),
                        ...(skipped.length ? [`GIF로 만들지 못한 ${skipped.length}개는 건너뛰었습니다`] : [])];
      // (where they went in a notice: pressed, the folder in the Finder)
      if (saved.length) noteSaved(`${gif ? "GIF" : "Lottie"} ${saved.length}개를 저장했습니다${leftOut.length ? ` (${leftOut.join(", ")})` : ""}`,
                                  saved[0].folder);
      else if (!skipped.length) toast("내보낼 수 있는 모션이 없습니다");
    } catch (e) {
      toast("내보내지 못했습니다: " + e.message + (saved.length ? ` (${saved.length}개는 저장됨)` : ""));
    } finally {
      rigExporting = false;
      updatePickButtons();
    }
  }
  $("btn-export-picked").onclick = () => exportMotions([...rigChecked]);
  $("btn-export-picked-gif").onclick = () => exportMotions([...rigChecked], "gif");
  // resolves once the job is over and the tab drawn again; with why, when it could not be started
  async function startJob({ motions = null, force = false, action = "generate", sel = selection, items = null } = {}) {
    try {
      const body = { action, force, label: avatarLabel(),
                     ...(items ? { items } : { selection: effectiveSelection(sel) }) };
      if (motions) body.motions = motions;
      const reset = action === "delete";  // (the only delete job this starts is a 초기화)
      const job = jobOf(await fetchJson("api/jobs", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      }), reset);
      rigJob = job;
      renderProgress(job);
      if (mode === "acting") renderActingNeed(); else if (mode === "chat") renderChatNeed();
      else if (mode === "rig") renderRigNeed(); else renderMotion();
      return pollJob(job.id, reset);
    } catch (e) { toast((action === "delete" ? "초기화를" : "생성을") + " 시작하지 못했습니다: " + e.message); return e.message; }
  }
  $("btn-gen-inline").onclick = () => startJob();
  $("btn-reset-inline").onclick = () => deleteMotions(Object.keys(manifest.motions || {}));  // every motion of the set
