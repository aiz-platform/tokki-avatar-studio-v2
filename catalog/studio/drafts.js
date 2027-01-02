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
  const DRAFT_SLOTS = { top: "상의", bottom: "하의", setup: "셋업", shoes: "신발", socks: "양말", hair: "헤어", headwear: "헤드웨어", headitem: "헤드템",
                        faceitem: "페이스템", facedeco: "페이스데코", beard: "수염", bditem: "백아이템", bddeco: "아이템" };
  const DRAFT_OUTFITS = ["top", "bottom"];  // cut into pieces, which can be mended
  const DRAFT_FEET = ["shoes", "socks"];  // drawn from the front: taken as they are, no pieces to mend
  const DRAFT_NEAR = { top: "52 122 96 96", bottom: "58 166 84 84", setup: "44 130 112 112", shoes: "72 194 56 56", socks: "72 194 56 56",
                       bditem: "20 60 160 180", bddeco: "20 60 160 180" };  // where each is on the canvas (else round the head)
  const LAYER_NAMES = { top: "상의", bottom: "하의", shoes: "신발", socks: "양말", front_hair: "앞머리", core_hair: "모자 썼을 때 앞머리", back_hair: "뒷머리", front_bddeco: "앞", back_bddeco: "뒤", front_bditem: "앞", back_bditem: "뒤" };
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
    // (all are drawn by words too: 말로 만들기; a whole outfit by words alone)
    const words = BY_WORDS[slot] ? [cell("upload", `<div class="none">✎</div><div class="name">말로 만들기</div>`, `원하는 ${BY_WORDS[slot].name} 모양을 글로 쓰고 참고 그림을 붙이면 Claude가 시안 3개를 그립니다`, () => openHairMaker(slot))] : [];
    return [...words, ...(slot === "setup" ? [] : [first]), ...drafts.filter((d) => d.slot === slot).map((d) => {
        const done = d.adopted ? "반영함" : d.match.length && CAN_ADOPT ? "반영할 수 있음" : d.confirmed ? "반영 대기" : "";
        const state = done || { making: "점검 중", failed: "실패", stopped: "점검 안 함" }[d.state];
        // (the drawing cut to where a top or a bottom is, as the catalog's thumbnails are)
        const drawn = slot === "setup" ? d.layers.toReversed() : [...d.layers.filter((l) => l.key.startsWith("back_")), ...d.layers.filter((l) => !/^(back_|core_hair$)/.test(l.key))];  // (back to front; core_hair: under a hat alone)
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
    if (!SERVER || !DRAFT_SLOTS[slot] || slot === "setup" || DRAFT_FEET.includes(slot) || !/^[A-Za-z]+\d{3}$/.test(id)) return null;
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
    for (const id of ["draft-frame", "draft-state", "draft-layers", "draft-effect", "draft-hat", "draft-done", ...HAIR_WORDS]) $(id).hidden = true;  // (the one open before)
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
    const apart = !!d.base || (d.slot === "setup" && !d.catalog);  // (a whole outfit has no base, and its top, bottom and shoes a drawing each)
    if (apart) $("btn-draft-upload").hidden = true;
    $("draft-layers").hidden = !apart;
    const all = document.createElement("a");  // (what the admin is given, in one file)
    all.className = "button"; all.textContent = "SVG 모두 내려받기"; all.href = `api/outfit-drafts/svgs?key=${open.key}&v=${d.v}`; all.download = "";
    $("draft-layers").replaceChildren(...(apart ? d.layers : []).map((l) => {
      const row = document.createElement("span"), get = document.createElement("a"), name = d.layers.length > 1 ? LAYER_NAMES[l.key] || l.key : "";
      get.className = "button"; get.textContent = "SVG 내려받기"; get.href = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(l.svg)}`; get.download = `${d.name}${name ? ` ${name}` : ""}.svg`;
      row.append(...(name ? [Object.assign(document.createElement("b"), { textContent: name })] : []), get);
      if (!locked && d.base) row.append(button("다시 올리기", null, () => uploadAgain(l.key)));
      return row;
    }), ...(apart && d.layers.length > 1 ? [all] : []));
    const moved = d.state === "ready" && d.effect;
    $("draft-effect").hidden = !moved;
    if (moved) {
      $("draft-effect").querySelector("b").textContent = moved.same ? "움직임은 베이스와 같습니다" : `베이스와 달라진 움직임 ${moved.says.length}가지`;
      $("draft-effect").querySelector("ul").replaceChildren(...[...moved.says, ...moved.notes].map((t) => Object.assign(document.createElement("li"), { textContent: t })));
    }
    showHair(d, locked);
    $("btn-draft-trash").hidden = d.catalog || (locked && !d.adopted);
    $("btn-draft-trash").disabled = d.state === "making";
    $("btn-draft-mend").hidden = locked || d.catalog || !BY_WORDS[d.slot] || d.state !== "ready" || !d.mend;
    $("btn-draft-mend").textContent = `볼 곳 ${d.mend}개 AI로 고치기`;
    $("btn-draft-mend").title = "AI가 볼 곳을 고쳐 새 버전을 그리고 다시 점검합니다. 나아졌을 때만 새 버전이 남고, 지금 버전은 그대로 둡니다. 1~5분 걸립니다";
    $("btn-draft-confirm").disabled = d.state !== "ready" || d.old || d.count > 0;
    $("btn-draft-confirm").title = d.state !== "ready" ? "점검이 끝난 뒤에 확정할 수 있습니다" : d.old ? "「다시 점검」을 누른 뒤에 확정할 수 있습니다" : d.count ? `볼 곳 ${d.count}개를 고치거나 괜찮다고 표시하면 확정할 수 있습니다` : "이 버전을 최종으로 정합니다";
    $("draft-done").hidden = !locked;
    if (locked) {
      const on = WORN_ON(d.slot), whole = d.slot === "setup", item = CAN_ADOPT && !on && !whole && d.match[0];
      $("draft-done").querySelector(".need-text").textContent = d.adopted ? `버전 ${d.confirmed}을(를) 카탈로그의 ${d.adopted.split("/")[1]}에 반영했습니다. 개발자가 점검하고 엔진 데이터로 내보내면 끝납니다.`
        : on ? `버전 ${d.confirmed}을(를) 확정했습니다. ` + (d.match[0] ? `지금 카탈로그의 ${d.match[0]}이(가) 이 시안과 같은 그림입니다. 아이템 목록에서 ${d.match[0]}을(를) 고르고 「모션 추가」로 움직임을 정하세요.` : `SVG를 내려받아 어드민에 올리세요.`)
        : whole ? `버전 ${d.confirmed}을(를) 확정했습니다. 상의 · 하의 · 신발 SVG를 내려받아 어드민에 올리세요.`
        : item ? `버전 ${d.confirmed}을(를) 확정했습니다. 지금 카탈로그의 ${item}이(가) 이 시안과 같은 그림입니다.`
        : `버전 ${d.confirmed}을(를) 확정했습니다. SVG를 내려받아 어드민에 올리${CAN_ADOPT ? "고, 그 카탈로그를 불러오면 여기서 반영할 수 있습니다." : "세요. 카탈로그에 들어가면 개발자가 반영합니다."}`;
      $("btn-draft-svg").hidden = d.v !== d.confirmed || apart;  // (with a base: above, a layer each)
      $("btn-draft-svg").href = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(d.svg)}`;
      $("btn-draft-svg").download = `${d.name}.svg`;
      $("btn-draft-adopt").hidden = !item; $("btn-draft-adopt").textContent = `${item}에 반영`;
      $("btn-draft-unlock").hidden = !!d.adopted;
    }
    const says = { making: WORN_ON(d.slot) ? "아바타에 입혀 보고 이상한 곳을 찾는 중입니다. 몇 초 걸립니다." : d.converted ? "모든 포즈에서 이상한 곳을 찾는 중입니다. 1분쯤 걸립니다." : "움직이는 조각으로 바꾸는 중입니다.",
                   failed: d.error, stopped: "이 버전은 아직 점검하지 않았습니다. 「다시 점검」을 누르면 문제를 찾습니다.",
                   ready: d.old && !locked ? "점검한 뒤 옷을 그리거나 점검하는 규칙이 바뀌었습니다. 확정하려면 「다시 점검」을 누르세요. 1분쯤 걸립니다." : "" }[d.state];
    $("draft-state").hidden = !says;
    $("draft-state").querySelector(".need-text").textContent = says || "";
    $("btn-draft-again").hidden = d.state === "making";
    if (open.view === "pair" && !d.base) open.view = "poses";
    $("draft-view").replaceChildren(...[["poses", "포즈별로 보기"], ["moves", [...DRAFT_OUTFITS, "setup"].includes(d.slot) ? "움직여 보기 · 고치기" : "움직여 보기"], ...(d.base ? [["pair", d.said?.from ? "고치기 전과 나란히" : "베이스와 나란히"]] : [])].map(([k, text]) =>
      button(text, k === open.view, () => { open.view = k; open.fix = null; showDraft(); })));
    $("draft-versions").hidden = d.versions.length < 2 || !!BY_WORDS[d.slot];  // (a hair's or a hat's are shown drawn: showHair)
    $("draft-versions").replaceChildren(...d.versions.map((v) => button(`버전 ${v}`, v === d.v, () => { open.v = v; showDraft(); })));
    // (a hair: with no hat on, and under one, where another layer of it shows)
    // (what else is worn on the head: over a short hair and over a long one)
    $("draft-hat").hidden = !(d.slot === "hair" && hatOver()) && !(d.slot !== "hair" && WORN_ON(d.slot) && BY_WORDS[d.slot] && !d.catalog && hairWith(true));
    $("draft-hat").replaceChildren(...(d.slot !== "hair" ? [[false, "짧은 머리"], [true, "긴 머리"]] : [[false, "모자 벗고"], [true, "모자 쓰고"]]).map(([on, text]) => button(text, !!open.hat === on, () => { open.hat = on; showDraft(); draftAvatar(); })));
    open.wears = WORN_ON(d.slot) && d.base ? { slot: d.slot, base: d.base, id: `${d.key}@${d.v}` } : null;
    // (the frame anew when what it shows changed: another version or view, its pieces made, its check done)
    const frame = $("draft-frame"), shown = d.converted && d.state !== "failed" ? [d.v, d.confirmed, open.view, open.view === "poses" ? d.state : JSON.stringify(open.fix || "")].join() : "";
    frame.hidden = !shown;
    if (shown && shown !== open.shown) {
      frame.classList.toggle("rigtest-frame", open.view === "moves");
      frame.style.height = "";
      frame.src = `rig_test/index.html?draft=${open.key}&v=${d.v}${open.view === "pair" ? `&view=pair${d.said?.from ? `&from=${d.said.from}` : ""}` : open.view === "poses" ? `&view=draft${open.place ? `&place=${encodeURIComponent(JSON.stringify(open.place))}` : ""}` : open.fix ? `&fix=${encodeURIComponent(JSON.stringify(open.fix))}` : ""}&at=${Date.now()}`;
    }
    open.shown = shown;
    if (d.state === "making") setTimeout(() => { if (token === draftToken && mode === "draft") showDraft(); }, DRAFT_POLL);
  }
  // what is worn on the head, the back or in a hand is seen on the avatar 아이템 has on (main.js tellAvatar), in its slot
  const hairWith = (back) => slots.hair?.items.find((i) => i.layers?.length && i.layers.some((l) => l.layerKey === "back_hair") === back && i.layers.some((l) => l.layerKey === "core_hair"))?.id;
  const hatOver = () => slots.headwear?.items.find((i) => i.tags?.includes("covers:front_hair"))?.id;
  function draftAvatar() {
    const on = draftOpen?.wears;
    if (!on) return;
    let sel = applySelection(selection, on.slot, on.base);
    if (on.slot === "hair") sel = applySelection(sel, "headwear", draftOpen.hat ? hatOver() : null);
    if (on.slot !== "hair" && BY_WORDS[on.slot] && hairWith(!!draftOpen.hat)) sel = applySelection(sel, "hair", hairWith(!!draftOpen.hat));
    if (COLORED.includes(on.slot) && draftOpen.color) sel = applySelection(sel, "hair_palette", draftOpen.color);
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
    if (await askYes("이 버전을 확정할까요?", `${draftOpen.wears ? "「베이스와 나란히」에서 움직임을 확인하셨나요?\n" : "「움직이는 모습」을 재생해 보셨나요?\n"}버전 ${draftOpen.v}을(를) 최종으로 정합니다. 확정하면 고칠 수 없고, 「확정 풀기」를 누르면 다시 고칠 수 있습니다.`, { ok: "확정" }))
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

  // ---- 말로 만들기 · 말로 고치기 (BY_WORDS): POST api/outfit-drafts/draw, a job of the AI's queue (pipeline/words_make.py). A new one is
  // LOOKS versions of a draft to choose from; a change is the next version, made from the one shown. What the AI wrote goes in by textContent
  const HAIR_WORDS = ["hair-looks", "hair-ask", "draft-said", "draft-colors"];
  const BY_WORDS = {  // (what each kind's box says)
    top: { name: "상의", fix: "예: 소매를 더 풍성하게, 색은 하늘색으로", like: "예: 소매가 풍성한 오버핏 후드티. 가슴에 큰 별 하나" },
    bottom: { name: "하의", fix: "예: 통을 더 넓게, 주머니는 빼 줘", like: "예: 통 넓은 카고 바지. 옆에 큰 주머니" },
    setup: { name: "셋업", fix: "예: 신발을 더 크게, 배 쪽은 밝은 색으로", like: "예: 딸기 점프수트. 빨간 몸에 씨가 콕콕, 초록 신발까지 한 벌" },
    shoes: { name: "신발", fix: "예: 밑창을 더 두껍게, 끈은 노란색으로", like: "예: 밑창이 두꺼운 어글리 운동화. 흰색에 하늘색 포인트" },
    socks: { name: "양말", fix: "예: 더 길게, 무늬는 크게", like: "예: 달걀프라이 무늬가 크게 들어간 노란 양말" },
    hair: { name: "헤어", whole: "어깨까지 내려오는 긴 머리", fix: "예: 왼쪽 귀 위를 더 풍성하게, 헤어롤은 조금 작게", like: "예: 뽀글뽀글 아줌마 파마. 앞머리에 분홍 헤어롤을 하나 말고 있게" },
    headwear: { name: "모자", whole: "머리 전체를 감싸고 얼굴만 보이는 탈", fix: "예: 챙을 더 넓게, 띠는 빨간색으로", like: "예: 살짝 꺾인 마법사 모자. 보라색에 노란 별 하나" },
    headitem: { name: "머리 장식", fix: "예: 조금 더 크게, 색은 파란색으로", like: "예: 오른쪽 머리에 꽂는 해바라기 핀" },
    faceitem: { name: "안경 · 가면", fix: "예: 테를 더 굵게, 렌즈는 분홍색으로", like: "예: 별 모양 렌즈의 노란 선글라스. 눈은 비쳐 보이게" },
    facedeco: { name: "얼굴 장식", fix: "예: 조금 더 크게, 한쪽 뺨에만", like: "예: 양쪽 뺨에 작은 별 스티커" },
    beard: { name: "수염", fix: "예: 더 풍성하게, 끝은 뾰족하게", like: "예: 끝이 위로 말린 콧수염. 입은 보이게" },
    bditem: { name: "등 장식", fix: "예: 양옆으로 더 넓게, 색은 하늘색으로", like: "예: 등에 비스듬히 멘 커다란 연필" },
    bddeco: { name: "손에 드는 물건", whole: "두 팔로 안는 큰 물건", fix: "예: 더 크게, 손잡이는 갈색으로", like: "예: 손에 든 딸기 아이스크림콘" },
  };
  const COLORED = ["hair", "beard"];  // drawn in the hair's colour (the studio paints a beard so too: parts_v2_avatar.item_layers)
  const HAIR_IMAGES = 3;
  let hairRefs = [];      // the reference pictures of the next ask: [{mediaType, data: base64}]
  let hairJob = null;     // the ask going: {id, key: the draft it changes, or null, began}
  const hairUri = (svg) => `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;

  function openHairMaker(slot) {
    draftOpen = { key: null, slot, view: "pair", from: "edit", shown: "" };
    draftToken++;
    setMode("draft");
    for (const id of ["draft-frame", "draft-state", "draft-layers", "draft-effect", "draft-hat", "draft-done", "draft-versions", "btn-draft-memos", "btn-draft-trash",
                      "btn-draft-confirm", "btn-draft-mend", "btn-draft-upload", ...HAIR_WORDS]) $(id).hidden = true;
    $("draft-view").replaceChildren();
    $("draft-frame").removeAttribute("src");
    $("draft-title").textContent = `말로 ${BY_WORDS[slot].name} 만들기`; $("draft-about").textContent = "글로 쓰면 Claude가 시안 3개를 그립니다. 보통 1~2분 걸립니다";
    hairAsk(null, slot);
    $("hair-request").focus();
  }
  // the box: for a new one (no key), or to change the version shown
  function hairAsk(key, slot) {
    const on = key || `new ${slot}`, of = BY_WORDS[slot];
    if ($("hair-ask").dataset.key !== on) { hairRefs = []; $("hair-request").value = ""; $("hair-long").checked = false; $("hair-ask").dataset.key = on; }
    $("hair-whole").textContent = of.whole || "";
    $("hair-ask").hidden = false;
    $("hair-name-row").hidden = !!key; $("hair-long-row").hidden = !!key || !of.whole;
    $("hair-request-label").textContent = key ? "말로 고치기: 이 버전에서 바꿀 것만 쓰세요. 나머지는 그대로 둡니다" : `어떤 ${of.name} 모양인가요?`;
    $("hair-request").placeholder = key ? of.fix : of.like;
    $("btn-hair-go").textContent = key ? "고치기" : "시안 3개 그리기";
    if (!aiSettings) loadAiSettings().then(() => hairState()).catch(() => {});  // (not known: the server says why, if it cannot)
    hairState(key && draftOpen.says?.v === draftOpen.v ? draftOpen.says.text : null);  // (what 점검하고 고치기 came to, of that version)
  }
  function hairState(says = null) {
    const why = createBlocked();
    $("btn-hair-go").disabled = $("btn-draft-mend").disabled = !!hairJob || !!why;
    $("btn-hair-stop").hidden = !hairJob?.id;
    $("btn-hair-ref").disabled = hairRefs.length >= HAIR_IMAGES;
    if (says !== null || why) $("hair-status").textContent = says || why;
    else if (!hairJob) $("hair-status").textContent = "";
    $("hair-refs").replaceChildren(...hairRefs.map((r, i) => {
      const b = button("", null, () => { hairRefs.splice(i, 1); hairState(); });
      b.title = "누르면 뺍니다"; b.setAttribute("aria-label", `참고 그림 ${i + 1} 빼기`);
      b.append(Object.assign(document.createElement("img"), { src: `data:${r.mediaType};base64,${r.data}`, alt: "" }));
      return b;
    }));
  }
  // what a hair's 시안 has besides: its versions drawn, the box, what Claude said of it, the colours to try
  function showHair(d, locked) {
    for (const id of HAIR_WORDS) $(id).hidden = true;
    if (!BY_WORDS[d.slot] || d.catalog) return;
    $("hair-looks").hidden = false;
    // (what is worn on the body: on a plain one, a back item behind it)
    const plain = `<path d="M90 140h20l9 8 6 50h-10l-2 24H87l-2-24H75l6-50z" fill="#9AA0A3"/><circle cx="80" cy="200" r="5" fill="#F29C8B"/><circle cx="120" cy="200" r="5" fill="#F29C8B"/>`;
    const skull = `<ellipse cx="98.4" cy="99.5" rx="45" ry="44.4" fill="#F5B3A4"/><circle cx="140" cy="110" r="11" fill="#F5B3A4"/>`;
    const face = `${skull}<circle cx="81" cy="103" r="4"/><circle cx="98" cy="103" r="4"/><circle cx="86.5" cy="111.6" r="5.5" fill="#F17F66"/><path d="M91 119h15v2H91z" fill="#D50000"/>`;
    $("hair-looks").replaceChildren(...d.looks.map((l) => {
      const b = button("", l.v === d.v, () => { draftOpen.v = l.v; showDraft(); });
      const item = l.svg.replace(/^[^]*?(?=<svg)/, "");
      const near = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${{ top: DRAFT_NEAR.top, bottom: "50 138 100 100", setup: DRAFT_NEAR.setup, bditem: "10 55 180 180", bddeco: "10 75 170 170" }[d.slot] || "20 5 160 160"}">${
        { top: plain + face + item, bottom: plain + face + item, setup: plain + l.under.map((u) => u.replace(/^[^]*?(?=<svg)/, "")).join("") + item + face, facedeco: skull + item + face.slice(skull.length), bditem: item + plain + face, bddeco: plain + item + face }[d.slot] || l.back.replace(/^[^]*?(?=<svg)/, "") + face + item}</svg>`;
      b.append(Object.assign(document.createElement("img"), { src: hairUri(near), alt: "" }), `버전 ${l.v}`);
      b.setAttribute("aria-pressed", String(l.v === d.v)); b.title = l.about || `버전 ${l.v}`;
      return b;
    }));
    const said = d.said || {}, lines = [said.about, ...(said.cannot || []).map((c) => `그리지 못한 것: ${c.what}${c.instead ? ` → ${c.instead}` : ""}`), ...(said.fixes || [])].filter(Boolean);
    $("draft-said").hidden = !said.request;
    const ul = document.createElement("ul");
    ul.append(...lines.map((t) => Object.assign(document.createElement("li"), { textContent: t })));
    $("draft-said").replaceChildren(Object.assign(document.createElement("b"), { textContent: `${said.from ? `버전 ${said.from}에서 ` : ""}부탁한 말: ${said.request || ""}` }), ul);
    if (!locked) hairAsk(d.key, d.slot);
    const colors = slots.hair_palette?.items || [], on = draftOpen.color || selectedItemId("hair_palette", selection);
    $("draft-colors").hidden = !COLORED.includes(d.slot) || draftOpen.view !== "pair" || !colors.length;
    $("draft-colors").replaceChildren(...colors.map((c) => {
      const b = button("", c.id === on, () => { draftOpen.color = c.id; showHair(d, locked); draftAvatar(); });
      b.style.background = swatchHex(c, "hair_palette"); b.title = b.ariaLabel = `머리색 ${c.id.slice(-3)}`; b.setAttribute("aria-pressed", String(c.id === on));
      return b;
    }));
  }
  const readRef = (file) => new Promise((ok, no) => {
    const r = new FileReader();
    r.onload = () => ok({ mediaType: file.type, data: String(r.result).split(",")[1] || "" }); r.onerror = () => no(new Error("파일을 읽을 수 없습니다"));
    r.readAsDataURL(file);
  });
  async function addRefs(files) {
    for (const f of files) {
      if (hairRefs.length >= HAIR_IMAGES) { toast(`참고 그림은 ${HAIR_IMAGES}장까지 붙일 수 있습니다`); break; }
      if (!/^image\/(png|jpeg|webp|gif)$/.test(f.type)) { toast("참고 그림은 PNG, JPEG, WebP, GIF만 쓸 수 있습니다"); continue; }
      if (f.size > 5 * 1024 * 1024) { toast("참고 그림은 5 MB까지 쓸 수 있습니다"); continue; }
      try { hairRefs.push(await readRef(f)); } catch (e) { toast(e.message); }
    }
    hairState();
  }
  $("btn-hair-ref").onclick = () => { $("hair-file").value = ""; $("hair-file").click(); };
  $("hair-file").onchange = () => addRefs($("hair-file").files);
  $("hair-request").onpaste = (e) => { const files = [...(e.clipboardData?.files || [])]; if (files.length) { e.preventDefault(); addRefs(files); } };
  $("btn-hair-stop").onclick = () => { if (hairJob?.id) fetchJson("api/motion-v2/cancel", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ job: hairJob.id }) }).catch((e) => toast(e.message)); };
  $("hair-ask").onsubmit = async (e) => {
    e.preventDefault();
    const request = $("hair-request").value.trim(), key = draftOpen.key, slot = draftOpen.slot, on = $("hair-ask").dataset.key;
    if (hairJob) return;
    if (!request) { toast(key ? "바꿀 것을 써 주세요" : "무엇을 만들지 써 주세요"); return; }
    await hairRun("api/outfit-drafts/draw", { request, images: hairRefs, ...(key ? { key, v: draftOpen.v } : { name: $("hair-name").value.trim() || request.split(/[.\n]/)[0].trim().slice(0, 40), slot, whole: $("hair-long").checked }) }, key, ({ key: made, versions, usage, mode: how }, secs) => {
      if ($("hair-ask").dataset.key === on) { $("hair-request").value = ""; $("hair-name").value = ""; hairRefs = []; }
      toast(`${key ? `버전 ${versions[0]}을(를) 만들었습니다` : `시안 ${versions.length}개를 그렸습니다`} (${secs}초) · ${usageText(usage, how)}`);
      if (mode === "draft" && draftOpen?.key === key && $("hair-ask").dataset.key === on) openDraft(made, versions[0], WORN_ON(slot || made.replace(/\d+$/, "")) ? "pair" : "poses"); else readDrafts();
    });
  };
  // 점검하고 고치기: what the checks found mended by Claude and checked again (run_words_mend)
  $("btn-draft-mend").onclick = () => {
    const { key, v } = draftOpen;
    if (!hairJob) hairRun("api/outfit-drafts/mend", { key, v }, key, (got, secs) => {
      const says = got.v === got.was ? `${got.tried}번 고쳐 봤지만 나아지지 않아 버전 ${got.was}을(를) 그대로 두었습니다. 「말로 고치기」에 바꿀 것을 직접 써 보세요`
        : `볼 곳 ${got.had}개 → ${got.count}개. 버전 ${got.v}을(를) 만들었습니다. 그림의 ${Math.max(1, Math.round(got.changed * 100))}%가 바뀌었으니 버전 ${got.was}과(와) 비교해 보세요`;
      if (mode === "draft" && draftOpen?.key === key) { if (got.v !== got.was) openDraft(key, got.v, "poses"); draftOpen.says = { v: got.v, text: says }; hairState(says); } else readDrafts();
      toast(`${says} (${secs}초) · ${usageText(got.usage, got.mode)}`);
    });
  };
  // a job of the AI's asked for and waited for: done(its result, how many seconds)
  async function hairRun(path, body, key, done) {
    const began = performance.now(), secs = () => ((performance.now() - began) / 1000).toFixed(0);
    hairJob = { key };
    hairState("보내는 중…");
    try {
      hairJob = { ...(await fetchJson(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })), key };
      let job;
      for (;;) {
        job = await fetchJson(`api/jobs/${hairJob.id}`);
        if (["done", "failed", "stopped"].includes(job.state)) break;
        hairState(`${job.message}… ${secs()}초`);
        await new Promise((r) => setTimeout(r, 1000));
      }
      hairJob = null;
      if (job.state === "stopped") { hairState("멈췄습니다"); readDrafts(); return; }
      if (job.state === "failed") throw new Error(job.message);
      hairState("");
      done(job.result, secs());
    } catch (err) {
      hairJob = null;
      hairState(err.message);
    }
  }
