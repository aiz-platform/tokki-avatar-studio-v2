// Avatar Studio (시안: a designer's item uploaded as SVG or begun from one of the catalog's, looked at moving before the admin has it).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // ---------------------------------------------------------------- 시안 (아이템's lists, and mode "draft")
  // 「+ SVG 올리기」 (상의 · 하의 · 신발 · 양말) and the drafts come first in the lists (avatar.js renderGrid); 「이걸로 새로 만들기」 on the
  // bar under them begins one as a copy of the item picked, its 베이스 (newFrom). One pressed opens here: the
  // 리깅 테스트 page with it in (GET rig_test/index.html?draft=), its poses or its motions. The server makes it parts v2
  // and checks it as a job (pipeline/outfit_drafts.py); its state is asked every DRAFT_POLL ms meanwhile. Names and the
  // server's words are escaped. The app has all of it but 반영 (it writes the repository's files)
  const CAN_ADOPT = !window.AVATAR_APP;
  const DRAFT_POLL = 2000;
  const DRAFT_SLOTS = { top: "상의", bottom: "하의", shoes: "신발", socks: "양말", hair: "헤어", headwear: "헤드웨어", headitem: "헤드템",
                        faceitem: "페이스템", facedeco: "페이스데코", beard: "수염", bditem: "백아이템", bddeco: "아이템" };
  const DRAFT_OUTFITS = ["top", "bottom"];  // cut into pieces, which can be mended
  const DRAFT_FEET = ["shoes", "socks"];  // drawn from the front: taken as they are, no pieces to mend
  const DRAFT_NEAR = { top: "52 122 96 96", bottom: "58 166 84 84", shoes: "72 194 56 56", socks: "72 194 56 56",
                       bditem: "20 60 160 180", bddeco: "20 60 160 180" };  // where each is on the canvas (else round the head)
  const LAYER_NAMES = { front_hair: "앞머리", core_hair: "모자 썼을 때 앞머리", back_hair: "뒷머리", front_bddeco: "앞", back_bddeco: "뒤", front_bditem: "앞", back_bditem: "뒤" };
  const POSE_SLOTS = { top: "상의", bottom: "하의", shoes: "신발", socks: "양말", setup: "셋업", spitem: "스페셜" };  // the catalog's outfits looked at in every pose as a 시안 is
  let drafts = [];
  let itemMemos = {};         // {"top/top001": how many memos}, the catalog's outfits
  let draftOpen = null;       // the draft shown: {key, v, view: "poses" | "moves" | "pair", hat: a hair looked at under a hat, shown: what the frame was loaded for}
  let draftUpload = null;     // what the file picked is for: {slot} (a new draft) or {key, layer} (its next version)
  let draftToken = 0;

  function readDrafts() {
    if (!SERVER) return;
    const get = (path, was) => fetch(path).then((r) => (r.ok ? r.json() : was));
    Promise.all([get("api/outfit-drafts", drafts), get("api/outfit-drafts/items", itemMemos)]).then((got) => {
      if (JSON.stringify(got) === JSON.stringify([drafts, itemMemos])) return;
      [drafts, itemMemos] = got; if (mode === "edit") renderEdit();  // (the tab open by now)
    }).catch(() => {});
  }
  function draftCells(slot) {
    if (!SERVER || !DRAFT_SLOTS[slot]) return [];
    const cell = (cls, inner, title, onclick) => {
      const c = document.createElement("button");
      c.type = "button"; c.className = `cell ${cls}`; c.innerHTML = inner; c.title = title; c.onclick = onclick;
      return c;
    };
    const first = WORN_ON(slot) ? cell("upload", `<div class="none">+</div><div class="name">새로 만들기</div>`, "목록에서 고른 아이템을 베이스로 새 시안을 만듭니다", () => {
      const on = selectedItemId(slot, selection);
      if (on) newFrom(slot, on); else toast("베이스로 쓸 아이템을 목록에서 먼저 골라 주세요");
    }) : cell("upload", `<div class="none">+</div><div class="name">SVG 올리기</div>`,
                 `${DRAFT_FEET.includes(slot) ? "정면으로, 두 발을 떨어뜨려" : "「기본 대기」 자세로"} 그린 ${DRAFT_SLOTS[slot]} SVG(200 × 280)를 올리면 모든 포즈에서 보여 줍니다`, () => pickDraft({ slot }));
    return [first, ...drafts.filter((d) => d.slot === slot).map((d) => {
        const done = d.adopted ? "반영함" : d.match.length && CAN_ADOPT ? "반영할 수 있음" : d.confirmed ? "반영 대기" : "";
        const state = done || { making: "점검 중", failed: "실패", stopped: "점검 전" }[d.state];
        // (the drawing cut to where a top or a bottom is, as the catalog's thumbnails are)
        const drawn = [...d.layers.filter((l) => l.key.startsWith("back_")), ...d.layers.filter((l) => !/^(back_|core_hair$)/.test(l.key))];  // (back to front; core_hair: under a hat alone)
        const near = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${DRAFT_NEAR[slot] || "45 30 110 125"}">${drawn.map((l) => l.svg.replace(/^[^]*?(?=<svg)/, "")).join("")}</svg>`;
        return cell("", `<img class="thumb" src="data:image/svg+xml;charset=utf-8,${encodeURIComponent(near)}" alt=""><div class="name">${esc(d.name)}</div>` +
          cellFacts([["시안"], ...(state ? [[state]] : d.count ? [[`볼 곳 ${d.count}`, "", "look"]] : []), ...(d.memos ? [[`메모 ${d.memos}`, "", "memo"]] : [])]),
          `${d.name} · 버전 ${d.v}`, () => openDraft(d.key));
      })];
  }

  const WORN_ON = (slot) => !(slot in POSE_SLOTS);  // (on the head, the back, in a hand: seen on the avatar of 아이템)
  // 「이걸로 새로 만들기」: a draft that is a copy of the catalog's item; its drawing is then taken, changed and uploaded again
  async function newFrom(slot, base) {
    const name = await askText(`${itemLabel(base)}에서 새로 만들 ${DRAFT_SLOTS[slot]}의 이름`, `${itemLabel(base)} 변형`, { maxLength: 40 });
    if (name === null) return;
    try {
      const job = await fetchJson("api/outfit-drafts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ slot, name, base }) });
      openDraft(job.key, job.v);
    } catch (e) { toast(`만들지 못했습니다: ${e.message}`); }
  }
  // (the bar's button under the list for the item picked, null where none can be made from it)
  const newFromButton = (slot, id) => {
    if (!SERVER || !DRAFT_SLOTS[slot] || DRAFT_FEET.includes(slot) || !/^[A-Za-z]+\d{3}$/.test(id)) return null;
    const b = button("이걸로 새로 만들기", null, () => newFrom(slot, id));
    b.title = "이 아이템의 그림과 움직임에서 시작하는 새 시안을 만듭니다. 이 아이템은 바뀌지 않습니다";
    return b;
  };

  // a file picked, then sent: a new draft is named first (its file's name to start with)
  function pickDraft(what) { draftUpload = what; $("draft-file").value = ""; $("draft-file").click(); }
  $("draft-file").onchange = async () => {
    const file = $("draft-file").files[0], what = draftUpload;
    if (!file || !what) return;
    try {
      const svg = await file.text();
      if (what.slot) {
        const name = await askText(`${DRAFT_SLOTS[what.slot]} 시안의 이름`, file.name.replace(/\.svg$/i, "").normalize("NFC"), { maxLength: 40 });
        if (name === null) return;
        what.name = name;
        // (a skirt's outline alone does not tell it from shorts: it was cut in two legs)
        if (what.slot === "bottom") what.skirt = await askYes("치마인가요?", "치마는 두 다리로 나누지 않고 한 장으로 움직입니다. 바지면 「바지」를 누르세요.", { ok: "치마", cancel: "바지" });
      }
      const job = await fetchJson("api/outfit-drafts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...what, svg }) });
      openDraft(job.key, job.v);
    } catch (e) { toast(`올리지 못했습니다: ${e.message}`); }
  };

  function openDraft(key, v = null, view = draftOpen?.view || "poses", place = null) {  // (place: what the 점검 tab found, opened large)
    draftOpen = { key, v, view, place, from: mode === "check" ? "check" : "edit", shown: "" };
    setMode("draft");
    $("draft-title").textContent = ""; $("draft-about").textContent = "불러오는 중…";
    for (const id of ["draft-frame", "draft-state", "draft-layers", "draft-effect", "draft-hat", "draft-done"]) $(id).hidden = true;  // (the one open before)
    showDraft();
  }
  async function showDraft() {
    const token = ++draftToken, open = draftOpen;
    let d;
    try { d = await fetchJson(`api/outfit-drafts/${open.key}${open.v ? `?v=${open.v}` : ""}`); }
    catch (e) { if (token === draftToken) $("draft-about").textContent = `불러오지 못했습니다: ${e.message}`; return; }
    if (token !== draftToken || mode !== "draft") return;
    open.v = d.v;
    $("draft-title").textContent = d.name;
    open.fixed = d.fixed;
    $("draft-about").textContent = d.catalog ? `카탈로그의 ${POSE_SLOTS[d.slot]}` : `${DRAFT_SLOTS[d.slot]} 시안${d.base ? ` · 베이스 ${itemLabel(d.base)}` : ""} · 버전 ${d.v} · ${d.created}${d.fixed ? ` · 고친 조각 ${d.fixed}개` : ""}`;
    $("btn-draft-memos").hidden = !d.memos;
    $("btn-draft-memos").textContent = `메모 ${d.memos}개 내보내기`;
    $("btn-draft-memos").href = `api/outfit-drafts/memos?key=${open.key}`;
    // 확정: nothing left to look at. Then only its SVG to take, and 반영 once the catalog has the same drawing
    const locked = !!d.confirmed;
    ["btn-draft-upload", "btn-draft-confirm"].forEach((id) => { $(id).hidden = locked || d.catalog; });
    // with a base: its drawings to take and to put back, a layer each, and what moves otherwise than in the base
    if (d.base) $("btn-draft-upload").hidden = true;
    $("draft-layers").hidden = !d.base;
    $("draft-layers").replaceChildren(...(d.base ? d.layers : []).map((l) => {
      const row = document.createElement("span"), get = document.createElement("a"), name = d.layers.length > 1 ? LAYER_NAMES[l.key] || l.key : "";
      get.className = "button"; get.textContent = "SVG 내려받기"; get.href = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(l.svg)}`; get.download = `${d.name}${name ? ` ${name}` : ""}.svg`;
      row.append(...(name ? [Object.assign(document.createElement("b"), { textContent: name })] : []), get);
      if (!locked) row.append(button("다시 올리기", null, () => uploadAgain(l.key)));
      return row;
    }));
    const moved = d.state === "ready" && d.effect;
    $("draft-effect").hidden = !moved;
    if (moved) {
      $("draft-effect").querySelector("b").textContent = moved.same ? "움직임은 베이스와 같습니다" : `베이스와 달라진 움직임 ${moved.says.length}가지`;
      $("draft-effect").querySelector("ul").replaceChildren(...[...moved.says, ...moved.notes].map((t) => Object.assign(document.createElement("li"), { textContent: t })));
    }
    $("btn-draft-trash").hidden = d.catalog || (locked && !d.adopted);
    $("btn-draft-trash").disabled = d.state === "making";
    $("btn-draft-confirm").disabled = d.state !== "ready" || d.count > 0;
    $("btn-draft-confirm").title = d.state !== "ready" ? "점검이 끝난 뒤에 확정할 수 있습니다" : d.count ? `볼 곳 ${d.count}개를 고치거나 괜찮다고 표시하면 확정할 수 있습니다` : "이 버전을 최종으로 정합니다";
    $("draft-done").hidden = !locked;
    if (locked) {
      const on = WORN_ON(d.slot), item = CAN_ADOPT && !on && d.match[0];
      $("draft-done").querySelector(".need-text").textContent = d.adopted ? `버전 ${d.confirmed}을(를) 카탈로그의 ${d.adopted.split("/")[1]}에 반영했습니다. 개발자가 점검하고 엔진 데이터로 내보내면 끝납니다.`
        : on ? `버전 ${d.confirmed}을(를) 확정했습니다. ` + (d.match[0] ? `지금 카탈로그의 ${d.match[0]}이(가) 이 시안과 같은 그림입니다. 아이템 목록에서 ${d.match[0]}을(를) 고르고 「모션 추가」로 움직임을 정하세요.` : `SVG를 내려받아 어드민에 올리세요.`)
        : item ? `버전 ${d.confirmed}을(를) 확정했습니다. 지금 카탈로그의 ${item}이(가) 이 시안과 같은 그림입니다.`
        : `버전 ${d.confirmed}을(를) 확정했습니다. SVG를 내려받아 어드민에 올리${CAN_ADOPT ? "고, 그 카탈로그를 불러오면 여기서 반영할 수 있습니다." : "세요. 카탈로그에 들어가면 개발자가 반영합니다."}`;
      $("btn-draft-svg").hidden = d.v !== d.confirmed || !!d.base;  // (with a base: above, a layer each)
      $("btn-draft-svg").href = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(d.svg)}`;
      $("btn-draft-svg").download = `${d.name}.svg`;
      $("btn-draft-adopt").hidden = !item; $("btn-draft-adopt").textContent = `${item}에 반영`;
      $("btn-draft-unlock").hidden = !!d.adopted;
    }
    const says = { making: WORN_ON(d.slot) ? "베이스와 움직임을 비교하는 중입니다." : d.converted ? "모든 포즈에서 이상한 곳을 찾는 중입니다. 1분쯤 걸립니다." : "움직이는 조각으로 바꾸는 중입니다.",
                   failed: d.error, stopped: "점검이 중간에 멈췄습니다." }[d.state];
    $("draft-state").hidden = !says;
    $("draft-state").querySelector(".need-text").textContent = says || "";
    $("btn-draft-again").hidden = d.state === "making";
    if (open.view === "pair" && !d.base) open.view = "poses";
    $("draft-view").replaceChildren(...[["poses", "포즈별로 보기"], ["moves", [...DRAFT_OUTFITS, "setup"].includes(d.slot) ? "움직여 보기 · 고치기" : "움직여 보기"], ...(d.base ? [["pair", "베이스와 나란히"]] : [])].map(([k, text]) =>
      button(text, k === open.view, () => { open.view = k; open.fix = null; showDraft(); })));
    $("draft-versions").hidden = d.versions.length < 2;
    $("draft-versions").replaceChildren(...d.versions.map((v) => button(`버전 ${v}`, v === d.v, () => { open.v = v; showDraft(); })));
    // (a hair: with no hat on, and under one, where another layer of it shows)
    $("draft-hat").hidden = d.slot !== "hair" || !hatOver();
    $("draft-hat").replaceChildren(...[[false, "모자 벗고"], [true, "모자 쓰고"]].map(([on, text]) => button(text, !!open.hat === on, () => { open.hat = on; showDraft(); draftAvatar(); })));
    open.wears = WORN_ON(d.slot) && d.base ? { slot: d.slot, base: d.base, id: `${d.key}@${d.v}` } : null;
    // (the frame anew when what it shows changed: another version or view, its pieces made, its check done)
    const frame = $("draft-frame"), shown = d.converted && d.state !== "failed" ? [d.v, d.confirmed, open.view, open.view === "poses" ? d.state : JSON.stringify(open.fix || "")].join() : "";
    frame.hidden = !shown;
    if (shown && shown !== open.shown) {
      frame.classList.toggle("rigtest-frame", open.view === "moves");
      frame.style.height = "";
      frame.src = `rig_test/index.html?draft=${open.key}&v=${d.v}${open.view === "pair" ? "&view=pair" : open.view === "poses" ? `&view=draft${open.place ? `&place=${encodeURIComponent(JSON.stringify(open.place))}` : ""}` : open.fix ? `&fix=${encodeURIComponent(JSON.stringify(open.fix))}` : ""}&at=${Date.now()}`;
    }
    open.shown = shown;
    if (d.state === "making") setTimeout(() => { if (token === draftToken && mode === "draft") showDraft(); }, DRAFT_POLL);
  }
  // what is worn on the head, the back or in a hand is seen on the avatar 아이템 has on (main.js tellAvatar), in its slot
  const hatOver = () => slots.headwear?.items.find((i) => i.tags?.includes("covers:front_hair"))?.id;
  function draftAvatar() {
    const on = draftOpen?.wears;
    if (!on) return;
    let sel = applySelection(selection, on.slot, on.base);
    if (on.slot === "hair") sel = applySelection(sel, "headwear", draftOpen.hat ? hatOver() : null);
    sel = effectiveSelection(sel);
    tellAvatar($("draft-frame"), { ...sel, [on.slot]: on.id });
  }
  window.addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.source !== $("draft-frame").contentWindow || !draftOpen) return;
    if (e.data?.type === "rig-test:ready") draftAvatar();
    if (e.data?.type === "draft:fix") { Object.assign(draftOpen, { view: "moves", fix: e.data.fix }); showDraft(); }
    else if (e.data?.type === "joint-lab:height" && e.data.height > 0 && draftOpen.view !== "moves") $("draft-frame").style.height = `${Math.ceil(e.data.height)}px`;
    else if (e.data?.type === "draft:noted") { countMemos(); if (mode === "draft") showDraft(); }
  });
  $("btn-draft-back").onclick = () => setMode(draftOpen?.from || "edit");
  async function uploadAgain(layer) {
    if (draftOpen.fixed && !(await askYes("SVG를 다시 올릴까요?", `버전 ${draftOpen.v}에서 고친 조각 ${draftOpen.fixed}개는 새 버전으로 옮겨지지 않습니다.\n버전 ${draftOpen.v}은(는) 그대로 남습니다.`, { ok: "SVG 고르기" }))) return;
    pickDraft({ key: draftOpen.key, ...(layer ? { layer } : {}) });
  }
  $("btn-draft-upload").onclick = () => uploadAgain();
  $("btn-draft-again").onclick = async () => {
    try {
      await fetchJson("api/outfit-drafts/again", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ key: draftOpen.key, v: draftOpen.v }) });
      showDraft();
    } catch (e) { toast(`다시 점검하지 못했습니다: ${e.message}`); }
  };
  // (what: a POST of the draft's; the page shown anew after it)
  const draftPost = async (path, body, failed) => {
    try {
      const got = await fetchJson(`api/outfit-drafts/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ key: draftOpen.key, ...body }) });
      showDraft();
      return got;
    } catch (e) { toast(`${failed}: ${e.message}`); return null; }
  };
  $("btn-draft-confirm").onclick = async () => {
    if (await askYes("이 버전을 확정할까요?", `${draftOpen.wears ? "「베이스와 나란히」에서 움직임을 확인하셨나요?\n" : ""}버전 ${draftOpen.v}을(를) 최종으로 정합니다. 확정하면 고칠 수 없고, 「확정 풀기」를 누르면 다시 고칠 수 있습니다.`, { ok: "확정" }))
      draftPost("confirm", { v: draftOpen.v, on: true }, "확정하지 못했습니다");
  };
  $("btn-draft-unlock").onclick = () => draftPost("confirm", { v: draftOpen.v, on: false }, "확정을 풀지 못했습니다");
  $("btn-draft-adopt").onclick = async () => {
    if (!(await askYes(`${$("btn-draft-adopt").textContent}할까요?`, "시안의 조각과 고친 내용을 카탈로그 옷의 v2 조각으로 옮깁니다. 스튜디오의 조각 파일이 바뀌고, 반영한 뒤에는 확정을 풀 수 없습니다.", { ok: "반영" }))) return;
    $("btn-draft-adopt").disabled = true;
    const got = await draftPost("adopt", {}, "반영하지 못했습니다");
    $("btn-draft-adopt").disabled = false;
    if (got) toast(`${got.item.split("/")[1]}에 반영했습니다`);
  };
  $("btn-draft-trash").onclick = async () => {
    if (!(await askYes("이 시안을 지울까요?", "모든 버전이 목록에서 사라집니다. 파일은 outfit_drafts/.trash 폴더에 남습니다.", { ok: "지우기" }))) return;
    try {
      drafts = await fetchJson("api/outfit-drafts/trash", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ key: draftOpen.key }) });
      setMode("edit");
    } catch (e) { toast(`지우지 못했습니다: ${e.message}`); }
  };
