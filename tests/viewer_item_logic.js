// The item editor's logic (catalog/studio/items.js, itemedit.js, history.js) run in node with the rest of the studio
// stood in for: no browser, no server. `node tests/viewer_item_logic.js <scenario>` prints what the scenario saw as JSON.
//   poll-retry    a job poll fails twice, then the make is done: the draft comes in (a poll that fails once does
//                 not lose a make the server goes on with)
//   poll-give-up  every poll fails: the make fails after the retries, and says so
//   continue      「이어서 고치기」: the chip, the base fixed to the draft's, the make that sends fromDraft, ✕
//   continue-fail  the make's POST is refused: the chip and the fixed base stay (✕ clears them)
//   continue-race  another 「이어서 고치기」 pressed while the POST is in flight: the accepted make does not wipe it
//   editor-still  the editor's preview while it is made: the still with the ring each time it is asked
//   item-delete   the bar's 「삭제」 for an item that moves: asked first, then no settings saved for it (an accessory's
//                 rules {}, a hair's parts all off); none for one that does not move (생성)
//   hair-editor   the editor on a hair: the avatar by default, a motion box to preview it in, the whole part as where it
//                 moves, a strength picked saved; an accessory after it: alone, no motion box
//   item-card     악세사리 · 바디템 (items.js): each tab its own slots; an item's saved motion as a plan card (its parts in
//                 sentences, 「지금 있는 움직임」, the one choice 「지금 그대로」), the AI's words escaped, 핵심 marked
//   itemedit-open  생성 / 수정 opens the item editor: its tab kept pressed, the item's card, the item alone on the preview
//                 (its area as the overlay's viewBox), 「아바타에 입혀 보기」 (shut for a face of no motion), 「모션 재생」
//   itemedit-leave  leaving the editor with the card changed asks first (취소 stays), unchanged it does not; ← 목록
//   itemedit-save  저장 sends the plan with the request it was asked with; the card stays, what was taken out gone, the rest
//                 the item's now, nothing to save any more
//   itemedit-versions  이력: each plan asked or refined and each save a version (v1, v2…, newest first under 「저장된
//                 움직임」), going on from the one shown (from); a version pressed opens its plan (asked first when the card
//                 was changed); the request's words escaped
//   itemedit-export  the preview's Lottie exported as a Lottie and a GIF (the notice), both shut with no preview and while
//                 one goes; a failure said
//   works-items    작업 내역 of the items: one work an item (its openings joined), listed while its newest is not a save,
//                 its grid cell 「작업 중」; a row opens the item editor on its newest version with every version in
//                 이력 (one no longer kept left out and said); 「움직임」 opens with them too, the saved settings shown
//   item-acts     the item card's choices with no AI: a choice, ✕, the side, where it moves picked on the preview's boxes,
//                 what stops 저장, 저장 and 되돌리기; each change previewed with the card's plan
//   item-ask      연출안 받기 (the request), 「다시 연출안 생성하기」 asking first, 다시 다듬기 with the card and its request
//   area-scope    「사용자 설정」: the avatar's parts asked, a box drawn on the preview marks the parts it covers, the make
//                 and the plan send them with the area in r; the card's boxes over it and back; another avatar asks
//                 again; off, no area
//   export-draft  the draft shown exported as a Lottie (its preview, kept as the server sent it), the button shut while
//                 it goes and with no draft, and a failure said
//   works-trash   the red bin: asked first, the drafts not saved deleted (a motion work's after its saved one, an
//                 item's after its save), the maker's 이력 let go of them, a refusal said
"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const scenario = process.argv[2];
const els = new Map();
const element = (id) => {
  if (!els.has(id)) {
    els.set(id, {
      id, textContent: "", hidden: false, disabled: false, value: "", innerHTML: "", title: "", max: "",
      style: { setProperty() {} }, classList: { toggle() {}, add() {}, remove() {} }, dataset: {},
      replaceChildren() {}, querySelector: () => element(id + ":q"), querySelectorAll: () => [],
      prepend() {}, after() {}, appendChild() {}, focus() { seen.focused.push(id); }, click() { seen.clicks.push(id); },
      setAttribute(k, v) { (this.attrs || (this.attrs = {}))[k] = String(v); },
      parentElement: null,
      // (what a page hangs on it is kept, to be called: the drop on the middle and the right columns)
      addEventListener(type, fn) { (this.handlers || (this.handlers = {}))[type] = fn; }, contains: () => false,
    });
  }
  return els.get(id);
};
// a <select> that holds only the values it has an option for, as a real one does (a value it has none for reads ""),
// with the options appended and removed like a page's (a plain property would keep any value and hide a blank box)
const selectLike = (el, values, { replaced = false } = {}) => {
  const options = new Map(values.map((v) => [v, v]));
  let current = "";
  Object.defineProperty(el, "value", { get: () => current, set: (v) => { current = options.has(v) ? v : ""; }, configurable: true });
  el.append = (o) => {
    options.set(o.value, o.text);
    o.remove = () => { options.delete(o.value); if (current === o.value) current = ""; };
  };
  el.options = () => [...options];
  if (replaced) {  // (its options put anew by replaceChildren, as a page's are)
    el.replaceChildren = (...os) => {
      options.clear();
      os.forEach((o) => el.append(o));
      if (!options.has(current)) current = "";
    };
  }
  return el;
};
const groupMaker = () => ({ label: "", children: [], append(...os) { this.children.push(...os); } });
const seen = { toasts: [], polls: 0, stills: 0, played: 0, posts: [], reverts: [], plans: [], faces: [],
               imports: [], exports: [], gifs: [], saves: [], previews: 0, confirms: 0, clicks: [], focused: [], frames: [], asks: [],
               yeses: [], notes: [] };
let exportGate = null;    // (holds the export's POST)
let exportFails = false;
const answers = [];  // (what askText answers, in turn; null when none is left: cancelled)
let confirmAnswer = true;  // (what confirm answers)
let yesAnswer = true;  // (what askYes answers: 다시 하기 true, 취소 false)
const HISTORY_T = 1763350200;
// the items' versions (api/item-drafts): none, unless a scenario gives some (an Error is thrown, as a refusal)
let itemHistoryAnswer = { works: [], kept: 50 };
const ITEM_VERSION = (id, created, request, kind = "plan", more = {}) => ({ id, created, request, item: "backitem004", slot: "bditem",
  slotLabel: "백아이템", from: null, kind, ...more });
const historyGone = new Set();
let deleteFails = null;  // (an Error the deletes throw, as a refusal)
// 악세사리 · 바디템: an item's plan as the server gives it (item_plan.clean_plan's form): its saved motion (two wings of
// one element, the code's flap each), and the AI's (the left wing given a choice of its own strong tilt, picked; an ask)
const ITEM_MOVE = (move, more = {}) => ({ move, strength: "normal", repeat: "loop", from: 0, to: 20, count: 1, pivot: "bottom",
                                          reverse: false, ...more });
const ITEM_NOW = (said) => ({ id: "now", label: "지금 그대로", about: "저장된 움직임을 그대로 둡니다", on: true, move: ITEM_MOVE("keep"), said });
const ITEM_PART = (id, title, more = {}) => ({ id, title, summary: `지금의 「날개 파닥임」 움직임 그대로입니다`, details: [],
  source: { kind: "", text: "새 움직임입니다" }, elements: [1], side: "", base: false, key: false,
  options: [ITEM_NOW("지금의 「날개 파닥임」 움직임 그대로입니다")], removed: false, comment: "", revised: false, ...more });
const ITEM_SAVED = () => ({ read: "", asks: [], items: [
  ITEM_PART("p1", "왼쪽 날개", { side: "L", base: true, source: { kind: "flap_L", text: "지금 이 아이템이 쓰는 「날개 파닥임」 움직임입니다" } }),
  ITEM_PART("p2", "오른쪽 날개", { side: "R", base: true, source: { kind: "flap_R", text: "지금 이 아이템이 쓰는 「날개 파닥임」 움직임입니다" } })] });
const ITEM_AI = () => {
  const plan = ITEM_SAVED();
  plan.read = "왼쪽 날개만 크게 움직이는 모션으로 읽었습니다";
  Object.assign(plan.items[0], { key: true, summary: "1초마다 왼쪽 날개가 크게 들렸다 내려옵니다 (0~1초)",
    options: [{ ...ITEM_NOW("지금의 「날개 파닥임」 움직임 그대로입니다"), on: false },
              { id: "big", label: "크게 까딱", about: "날개 끝이 크게 들립니다", on: true,
                move: ITEM_MOVE("tilt", { strength: "strong", to: 30, pivot: "right" }),
                said: "1초마다 오른쪽 끝을 기준으로 크게 까딱입니다 (0~1초)" }] });
  plan.asks = [{ asked: "꼬리 살랑", why: "그림에 꼬리가 없습니다", picked: null,
                 ways: [{ id: "body", label: "몸통 흔들기", about: "날개 전체를 살짝 흔듭니다", adds: false },
                        { id: "skip", label: "빼고 만들기", about: "이 요청은 빼고 나머지를 만듭니다", adds: false }] }];
  return plan;
};
const ITEM_INFO = () => ({ item: "backitem004", slot: "bditem", rules: { flap_L: { ids: ["Union"], side: "L" },
  flap_R: { ids: ["Union"], side: "R" } }, layers: [], mid: 272.5, plan: ITEM_SAVED(),
  elements: [{ n: 1, id: "Union", layer: "back_bditem", box: [100, 100, 440, 300], across: true },
             { n: 2, id: "Star", layer: "back_bditem", box: [200, 150, 250, 200], across: false }], box: [30, 30, 510, 370] });
let itemPlanAnswer = null;  // (what an item plan job's result plan is: ITEM_AI() when none)
let itemPreviewFails = false;  // (api/item-motion/preview refuses: a clash, 400)
let itemPreviewGate = null;  // (a promise api/item-motion/preview's answer waits for: the preview being made)
const itemInfoOverride = {};  // (api/item-motion/item's answer for these items in place of ITEM_INFO's)
const ITEM_SLOT_ITEMS = { headwear: ["headwear029"], headitem: ["headitem001"], faceitem: ["faceitem001"], bddeco: ["item023"],
                          bditem: ["backitem004"], hair: ["hair017", "hair005"] };
// a hair as api/item-motion/item tells it (hair_motion, hair_plan): hair017 bends in front and behind, hair005 is too short
const HAIR_PART = (part, n) => ({ id: `${part}_follow`, title: `${part === "front" ? "앞머리" : "뒷머리"} · 따라 출렁`,
  summary: "고개와 몸을 따라 끝이 출렁입니다", details: [], source: { kind: `${part}_follow`, text: "모든 헤어가 기본으로 하는 움직임입니다" },
  part, kind: "follow", elements: [n], side: "", base: true, key: false,
  options: [{ id: "now", label: "지금 그대로", about: "저장된 움직임을 그대로 둡니다", on: true, move: { strength: "normal" },
              said: "고개와 몸을 따라 끝이 출렁입니다" }], removed: false, comment: "", revised: false });
const HAIR_DEFAULT = { front: { follow: "normal", wind: null }, back: { follow: "normal", wind: null } };
const HAIR_INFO = (id) => ({ item: id, slot: "hair", settings: HAIR_DEFAULT, saved: false, mid: 272.5, layers: [],
  box: [80, 60, 470, 560],
  motions: [{ name: "tease", label: "놀리기" }, { name: "hop", label: "폴짝" }], motion: "tease",
  ...(id === "hair005" ? { places: {}, elements: [], plan: { read: "", items: [], asks: [] } } : {
    places: { front: [1], back: [2] },
    elements: [{ n: 1, id: "Vector", layer: "front_hair", box: [140, 120, 400, 310], across: true },
               { n: 2, id: "Vector_2", layer: "back_hair", box: [120, 250, 420, 506], across: true }],
    plan: { read: "", items: [HAIR_PART("front", 1), HAIR_PART("back", 2)], asks: [] } }) });
const sandbox = {
  console, Promise, Map, Set, JSON, Number, String, Math, Object, Array, Error, RegExp,
  performance: { now: () => Date.now() },
  setTimeout: (fn) => setImmediate(fn),  // (the poll's waits, at once)
  clearTimeout: () => {},  // (a wait put off: each one runs, as setTimeout's do here)
  $: element,
  toast: (t) => seen.toasts.push(t),
  askText: (title, value, opts) => { seen.asks.push({ title, value, opts: opts ?? null }); return Promise.resolve(answers.length ? answers.shift() : null); },
  noteSaved: (text, path) => seen.notes.push({ text, path }),  // (내보내기's notice: avatar.js's, seen in Chrome)
  // (what items.js uses of the other scripts: the slots' items, the list's buttons, the save's generate job)
  slots: Object.fromEntries(Object.entries(ITEM_SLOT_ITEMS).map(([k, ids]) => [k, { items: ids.map((id) => ({ id })) }])),
  THUMBS: {}, accessoryMotionText: () => "",
  button: (text, pressed, onclick) => ({ text, pressed, onclick }),
  visibleTabs: () => Object.keys(ITEM_SLOT_ITEMS).map((k) => ({ slotKey: k, key: k })), leafTabs: (t) => [t],
  renderEdit() { seen.edits = (seen.edits || 0) + 1; }, itemLabel: (id) => `${id}`,
  slotLabel: (k) => ({ headwear: "헤드웨어", headitem: "헤드템", faceitem: "페이스템", bddeco: "아이템", bditem: "백아이템", hair: "헤어" }[k] || k),
  pollJob: () => Promise.resolve(), openSettings() {},
  askYes: (title, text, opts) => { seen.yeses.push({ title, text, opts: opts ?? null }); return Promise.resolve(yesAnswer); },
  reportTiming() {},
  loadAiSettings: () => Promise.resolve(null),
  Option: function (text, value) { this.text = text; this.value = value; },
  // (a copy of avatar.js's esc, not the page's own: the studio's scripts are not loaded here)
  esc: (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])),
  jobLine: (job) => job.message || "",
  refreshManifest: () => Promise.resolve(),
  confirm: (text) => { seen.confirms += 1; seen.confirmTexts = [...(seen.confirmTexts || []), text]; return confirmAnswer; },  // (nothing in the maker asks for a yes: counted)
  motionLabel: (n) => n, motionKind: () => "동작",
  selectedItemId: () => "faceexpression001-01",
  FACE_PREFIXES: ["faceexpression001-"],
  effectiveSelection: (s) => s,
  // (a still drawn: what of, the parts it keeps and the area it is cut to)
  drawAvatar: (frame, sel, opts = {}) => {
    seen.stills += 1;
    seen.stillDraws = [...(seen.stillDraws || []), { sel, box: opts.box || null, only: opts.only || null }];
  },
  frameBusy: (on) => { element("frame-busy").hidden = !on; },  // (avatar.js's: the ring over the preview)
  playerLength() {},
  destroyAvatar() {}, resolveAvatar: () => ({}),
  // (paused when it is not to play by itself, as lottie-web's own is)
  lottie: { loadAnimation: (o) => { seen.played += 1; seen.autoplay = [...(seen.autoplay || []), o.autoplay];
                                    return { setSpeed() {}, addEventListener() {}, currentFrame: 0, isPaused: !o.autoplay }; } },
  document: { createElement: () => element("new"), body: element("body"), querySelectorAll: () => [],
              addEventListener(type, fn) { (seen.docHandlers || (seen.docHandlers = {}))[type] = fn; } },
  // (reads a file as a data URL of three bytes, at once)
  FileReader: function () {
    this.readAsDataURL = (file) => { this.result = `data:${file.type};base64,QUJD`; setImmediate(() => this.onload()); };
  },
};
sandbox.fetchJson = async (url, opts) => {
  if (url === "api/item-drafts/delete") {  // (작업 내역's red bin)
    seen.deletes = [...(seen.deletes || []), [url, JSON.parse(opts.body)]];
    if (deleteFails) throw deleteFails;
    return { deleted: JSON.parse(opts.body).ids.length };
  }
  if (url === "api/item-drafts") {
    seen.itemLists = (seen.itemLists || 0) + 1;
    if (itemHistoryAnswer instanceof Error) throw itemHistoryAnswer;
    return itemHistoryAnswer;
  }
  if (url.startsWith("api/item-drafts/")) {
    const id = url.slice("api/item-drafts/".length);
    seen.itemOpened = [...(seen.itemOpened || []), id];
    if (historyGone.has(id)) throw Object.assign(new Error("버전을 찾지 못했습니다 (최근 50개만 남습니다)"), { status: 404 });
    const plan = ITEM_AI();
    plan.read = `버전 ${id}의 연출안`;
    return { id, item: "backitem004", slot: "bditem", created: HISTORY_T, request: `요청 ${id}`, plan, from: null,
             kind: id === "k3" ? "save" : "plan" };
  }
  if (url === "api/item-motion/item") {
    const asked = JSON.parse(opts.body);
    seen.itemInfos = [...(seen.itemInfos || []), asked];
    if (itemInfoOverride[asked.item]) return itemInfoOverride[asked.item];
    return asked.item.startsWith("hair") ? HAIR_INFO(asked.item) : ITEM_INFO();
  }
  if (url === "api/item-motion/plan") {
    seen.itemPlans = [...(seen.itemPlans || []), JSON.parse(opts.body)];
    return { id: "jip", state: "queued", action: "itemplan" };
  }
  if (url === "api/jobs/jip") {
    const asked = seen.itemPlans[seen.itemPlans.length - 1];
    return { id: "jip", state: "done", message: "연출안 완료", result: { item: asked.item, plan: itemPlanAnswer ? itemPlanAnswer() : ITEM_AI(),
      fixes: ["항목 <b>꼬리</b>: 뺌"], usage: { inputTokens: 1, outputTokens: 1, costUsd: 0.012 }, mode: "fake", request: asked.request,
      draftId: `i${seen.itemPlans.length}` } };
  }
  if (url === "api/item-motion/preview") {
    const body = JSON.parse(opts.body);
    seen.itemPreviews = [...(seen.itemPreviews || []), body];
    if (itemPreviewGate) await itemPreviewGate;
    if (itemPreviewFails) throw Object.assign(new Error("두 부분이 같은 곳을 움직입니다"), { status: 400 });
    return { lottie: { op: 60, fr: 30, w: body.alone ? 533 : 545, h: body.alone ? 260 : 763 }, frames: 60, missing: [], made: [],
             fixes: [], box: body.alone ? [7, 281, 540, 541] : [0, 0, 545, 763] };
  }
  if (url === "api/item-motion/save") {
    seen.itemSaves = [...(seen.itemSaves || []), JSON.parse(opts.body)];
    return { item: "backitem004", rules: {}, fixes: [], job: { id: "jg", state: "queued" }, draftId: `s${seen.itemSaves.length}` };
  }
  if (url === "api/export/lottie") {
    seen.exports.push(JSON.parse(opts.body));
    if (exportGate) await exportGate;
    if (exportFails) throw Object.assign(new Error("디스크가 가득 찼습니다"), { status: 500 });
    return { path: "output/2026-11-12_01/draft_v1.json", folder: "output/2026-11-12_01", folderName: "2026-11-12_01", bytes: 1234 };
  }
  if (url === "api/motion-create/export-gif") {
    seen.gifs.push(JSON.parse(opts.body));
    if (exportGate) await exportGate;
    if (exportFails) throw Object.assign(new Error("Lottie를 그리지 못했습니다"), { status: 400 });
    return { path: "output/2026-11-12_02/draft_v1.gif", folder: "output/2026-11-12_02", folderName: "2026-11-12_02", bytes: 5678, frames: 30 };
  }
  throw new Error("unexpected " + url);
};
Object.assign(sandbox, { ITEM_AI, ITEM_SAVED });  // (the fixtures, for the scenarios' code run in it)
vm.createContext(sandbox);
// (the studio's own top level: what they read of the other scripts)
vm.runInContext('var mode = "motion", selection = {}, SERVER = true, manifest = {motions: {}}, rigPaused = false, aiSettings = null, rigJob = null, tabKey = null, leafKey = null;', sandbox);
for (const name of ["ask.js", "history.js", "items.js", "itemedit.js"]) {  // (in the page's order: each uses what those before declare)
  vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "catalog", "studio", name), "utf8"), sandbox, { filename: name });
}
const settle = async () => { for (let i = 0; i < 5; i++) await new Promise((r) => setImmediate(r)); };
// the item editor opened as 「움직임」 on an item does: setMode stood in for
const openEditor = async (item = "backitem004") => {
  sandbox.setMode = (m) => vm.runInContext(`mode = ${JSON.stringify(m)}`, sandbox);
  vm.runInContext(`mode = "edit"; openItemEditor("${item}")`, sandbox);
  await settle();
};

(async () => {
  const out = {};
  if (scenario === "item-recommend") {
    // 「자동 추천」: in the editor of an accessory with no motion only; pressed, a plan is asked with the recommend request
    // put in the request box (asked first when something is written there)
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}; aiSettings = {mode: "api", keySet: false}', sandbox);
    const rec = () => ({ hidden: element("btn-items-recommend").hidden, disabled: element("btn-items-recommend").disabled });
    await openEditor();
    out.moving = rec().hidden;
    itemInfoOverride.backitem004 = { ...ITEM_INFO(), rules: {}, plan: { read: "", items: [], asks: [] } };
    await openEditor();
    out.shut = { ...rec(), title: element("btn-items-recommend").title };
    vm.runInContext('aiSettings = {mode: "claude-code", claudeFound: true}; renderItemsAsk()', sandbox);
    out.still = rec();
    element("items-request").value = "내가 쓴 글";
    confirmAnswer = false;
    await element("btn-items-recommend").onclick();
    out.kept = { request: element("items-request").value, plans: (seen.itemPlans || []).length };
    confirmAnswer = true;
    await element("btn-items-recommend").onclick();
    out.request = element("items-request").value;
    out.body = (seen.itemPlans || [])[0];
    out.recommend = vm.runInContext("ITEM_RECOMMEND", sandbox);
    while (vm.runInContext("itemsJob", sandbox)) await new Promise((r) => setImmediate(r));
    await settle();
    out.came = { fromAi: vm.runInContext("itemsCard.fromAi", sandbox), request: vm.runInContext("itemsCard.request", sandbox),
                 saves: (seen.itemSaves || []).length };
    await openEditor("hair017");
    out.hair = rec().hidden;
  } else if (scenario === "editor-still") {
    // the editor's preview while it is made: the still picture with the ring over it each time it is asked (opened, the
    // card changed, the view switched), the item alone cut to the area its last preview had; the ring gone when it plays
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    const busy = () => !element("frame-busy").hidden;
    const still = () => { const d = (seen.stillDraws || []).at(-1); return d ? { box: d.box, only: !!d.only } : null; };
    let open;
    itemPreviewGate = new Promise((r) => { open = r; });
    await openEditor();
    itemPreviewGate = null; open();
    await settle();
    itemPreviewGate = new Promise((r) => { open = r; });
    await openEditor();  // (opened again: the area its last preview had)
    out.opening = { busy: busy(), still: still(), mode: vm.runInContext("mode", sandbox), play: element("btn-itemedit-play").disabled };
    itemPreviewGate = null; open();
    await settle();
    out.opened = { busy: busy(), play: element("btn-itemedit-play").disabled };
    itemPreviewGate = new Promise((r) => { open = r; });
    vm.runInContext("renderItemsPreview()", sandbox);
    out.again = { busy: busy(), still: still() };  // (the area its last preview had)
    itemPreviewGate = null; open();
    await settle();
    itemPreviewGate = new Promise((r) => { open = r; });
    element("btn-itemedit-avatar").onclick();
    out.avatar = { busy: busy(), still: still() };
    itemPreviewGate = null; open();
    await settle();
    out.avatarPlayed = busy();
  } else if (scenario === "item-delete") {
    // the editor's 「삭제」 for an item that moves: asked first (no: nothing sent), yes: no settings saved for it (an
    // accessory: rules {}; a hair: every part off) and the item asked anew; none for one that does not move
    const del = () => !element("btn-itemedit-delete").hidden;
    await openEditor();
    out.moving = del();
    confirmAnswer = false;
    let confirms = seen.confirms;
    await element("btn-itemedit-delete").onclick();
    out.cancelled = { asked: seen.confirms - confirms, saves: (seen.itemSaves || []).length };
    confirmAnswer = true;
    const infos = seen.itemInfos.length;
    vm.runInContext("itemsAct", sandbox)({ act: "remove", item: "p1" });
    itemInfoOverride.backitem004 = { ...ITEM_INFO(), rules: {}, plan: { read: "", items: [], asks: [] } };
    await element("btn-itemedit-delete").onclick();
    await settle();
    out.deleted = { save: seen.itemSaves.at(-1), askedAgain: seen.itemInfos.length - infos, toast: seen.toasts.at(-1), del: del(),
                    parts: vm.runInContext("itemsCard.plan.items.length", sandbox), changed: vm.runInContext("itemsChangedSince()", sandbox),
                    saving: vm.runInContext("itemsSaving", sandbox) };
    // an effect alone (bubbles: no part on its card) moves
    itemInfoOverride.item023 = { ...ITEM_INFO(), item: "item023", slot: "bddeco", rules: { bubble: { layer: "bddeco" } },
                                 plan: { read: "", items: [], asks: [] } };
    await openEditor("item023");
    out.effect = del();
    await openEditor("hair017");
    out.hair = del();
    confirms = seen.confirms;
    const off = { ...HAIR_INFO("hair017"), saved: true,
                  settings: { front: { follow: "off", wind: null }, back: { follow: "off", wind: null } } };
    itemInfoOverride.hair017 = off;
    await element("btn-itemedit-delete").onclick();
    await settle();
    out.hairDeleted = { asked: seen.confirms - confirms, save: seen.itemSaves.at(-1), del: del() };
    // a hair too short to bend: nothing to delete, no plan to ask for (the AI is not paid for it)
    vm.runInContext('aiSettings = {mode: "claude-code", claudeFound: true}', sandbox);
    await openEditor("hair005");
    out.short = { del: del(), ask: element("btn-items-plan").disabled, title: element("btn-items-plan").title,
                  item: element("itemedit-item").innerHTML };
  } else if (scenario === "item-filter") {
    // the 아이템 grid's filter and badges (avatar.js draws them): moving, still, new in this catalog version, to realign
    vm.runInContext(`accessoryMotionText = (id) => (manifest.accessories?.[id]?.length ? "날개 파닥임" : "");
      manifest = {motions: {}, accessories: {backitem004: ["flap_L"]}, hairMotion: {hair017: {front: {follow: "normal", wind: null}}},
                  catalog: {added: ["bditem/backitem009"], realign: {"bditem/backitem004": "<b>그림</b>"}}}`, sandbox);
    const kept = (f) => vm.runInContext(`itemsFilter = "${f}"; [["bditem", "backitem004"], ["bditem", "backitem009"], ["hair", "hair017"], ["hair", "hair005"]]
      .filter(([s, i]) => itemsKept(s, i)).map((x) => x[1])`, sandbox);
    out.kept = Object.fromEntries(["all", "moving", "still", "new", "todo"].map((f) => [f, kept(f)]));
    out.todo = ["backitem004", "backitem009"].map((id) => vm.runInContext(`itemsTodo("bditem", "${id}")`, sandbox));
    vm.runInContext('itemsFilter = "new"; var bd = {key: "bditem", items: [{id: "backitem004"}, {id: "backitem009"}]}', sandbox);
    out.filters = vm.runInContext("itemsFilters(bd, () => {}).map((b) => [b.text, b.pressed])", sandbox);
    vm.runInContext("manifest.catalog = {}", sandbox);  // (nothing new left: 전체)
    out.none = vm.runInContext("itemsFilters(bd, () => {}).map((b) => [b.text, b.pressed])", sandbox);
  } else if (scenario === "hair-editor") {
    // the editor on a hair: the avatar by default, a motion to preview it in, the whole part (no boxes to pick), the
    // strength picked sent; then an accessory: the item alone, no motion box
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    selectLike(element("itemedit-motion"), [], { replaced: true });
    await openEditor("hair017");
    const preview = () => seen.itemPreviews[seen.itemPreviews.length - 1];
    const pick = element("itemedit-motion");
    out.opened = { tab: vm.runInContext("tabKey", sandbox), hidden: pick.hidden, value: pick.value,
                   options: pick.options().map(([v, text]) => [v, text]), alone: preview().alone, motion: preview().motion,
                   item: element("itemedit-item").innerHTML };
    const card = element("items-card").innerHTML;
    out.card = { whole: card.includes("앞머리 전체") && card.includes("뒷머리 전체"), pick: card.includes('data-act="pick"'),
                 side: card.includes('data-act="side"') };
    pick.value = "hop";
    pick.onchange();
    await settle();
    out.hop = preview().motion;
    vm.runInContext(`itemsCard.plan.items[1].options = [{id: "strong", label: "세게", about: "", on: true, move: {strength: "strong"},
      said: ""}]; itemsEdited()`, sandbox);
    await settle();
    await vm.runInContext("saveItemPlan()", sandbox);
    await settle();
    const saved = seen.itemSaves[seen.itemSaves.length - 1];
    out.saved = { item: saved.item, strength: saved.plan.items[1].options[0].move.strength };
    await vm.runInContext('openItemEditor("backitem004")', sandbox);
    await settle();
    out.accessory = { hidden: pick.hidden, alone: preview().alone, motion: "motion" in preview(), tab: vm.runInContext("tabKey", sandbox) };
  } else if (scenario === "item-card") {
    vm.runInContext('mode = "itemedit"', sandbox);
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    await vm.runInContext('pickItem("backitem004")', sandbox);
    await settle();
    out.title = element("itemedit-title").textContent;
    out.saved = element("items-card").innerHTML;
    out.button = element("btn-items-plan").textContent;
    // the AI's card: 핵심, its choices with the server's sentence, an ask; its words escaped
    vm.runInContext(`(() => { const p = ITEM_AI(); p.read = "<img src=x onerror=1>"; p.items[0].title = "<b>왼쪽</b>";
      p.items[0].options[1].about = "<i>크게</i>"; p.items[0].options[1].said = "<u>말</u>"; p.asks[0].asked = "<script>x</script>";
      itemsCard = newCard(p, {fromAi: true, request: "날개", fixes: ["<s>고침</s>"]}); renderItemsCard(); })()`, sandbox);
    out.ai = element("items-card").innerHTML;
    out.aiButton = element("btn-items-plan").textContent;
  } else if (scenario === "itemedit-open") {
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    await openEditor();
    const preview = () => seen.itemPreviews[seen.itemPreviews.length - 1];
    out.opened = { mode: vm.runInContext("mode", sandbox), tab: vm.runInContext("tabKey", sandbox), infos: seen.itemInfos,
                   title: element("itemedit-title").textContent, item: element("itemedit-item").innerHTML,
                   card: element("items-card").innerHTML, alone: preview().alone };
    vm.runInContext("itemsAct", sandbox)({ act: "pick", item: "p1" });
    out.overlayAlone = element("item-overlay").innerHTML.match(/viewBox="([^"]*)"/)?.[1];
    element("btn-itemedit-avatar").onclick();
    await settle();
    out.avatar = { alone: preview().alone, overlay: element("item-overlay").innerHTML.match(/viewBox="([^"]*)"/)?.[1] };
    const plays = seen.played;
    element("btn-itemedit-play").onclick();
    out.replayed = seen.played - plays;  // (not "played": seen's own count is printed under that name)
    // a face that does not move: 「아바타에 입혀 보기」 shut, the item drawn alone
    sandbox.selectedItemId = () => "faceexpression003-01";  // (편집's face: one with no motion)
    vm.runInContext("renderItemsPreview()", sandbox);
    await settle();
    out.faceless = { disabled: element("btn-itemedit-avatar").disabled, alone: preview().alone };
  } else if (scenario === "itemedit-leave") {
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    await openEditor();
    const leaveOk = () => vm.runInContext("itemEditLeaveOk()", sandbox);
    let confirms = seen.confirms;
    out.untouched = { ok: leaveOk(), asked: seen.confirms - confirms };
    vm.runInContext("itemsAct", sandbox)({ act: "remove", item: "p1" });
    confirmAnswer = false;
    confirms = seen.confirms;
    out.cancelled = { ok: leaveOk(), asked: seen.confirms - confirms };
    element("itemedit-back").onclick();
    out.stayed = vm.runInContext("mode", sandbox);
    confirmAnswer = true;
    out.agreed = leaveOk();
    element("itemedit-back").onclick();
    out.back = { mode: vm.runInContext("mode", sandbox), tab: vm.runInContext("[tabKey, leafKey]", sandbox) };
  } else if (scenario === "itemedit-save") {
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    await openEditor();
    element("items-request").value = "날개를 크게";
    await vm.runInContext("askItemPlan()", sandbox);
    while (vm.runInContext("itemsJob", sandbox)) await new Promise((r) => setImmediate(r));
    await settle();
    vm.runInContext("itemsAct", sandbox)({ act: "remove", item: "p2" });
    vm.runInContext("itemsAct", sandbox)({ act: "way", ask: "0", way: "body" });
    out.before = { saved: vm.runInContext("itemsSaved()", sandbox), save: element("btn-itemedit-save").disabled };
    await element("btn-itemedit-save").onclick();
    await settle();
    out.after = { body: seen.itemSaves[seen.itemSaves.length - 1], ids: vm.runInContext("itemsCard.plan.items.map((i) => i.id)", sandbox),
                  base: vm.runInContext("itemsCard.plan.items.every((i) => i.base)", sandbox),
                  changed: vm.runInContext("itemsChangedSince()", sandbox), saved: vm.runInContext("itemsSaved()", sandbox),
                  fromAi: vm.runInContext("itemsCard.fromAi", sandbox), infos: seen.itemInfos.length,
                  save: element("btn-itemedit-save").disabled, toast: seen.toasts.at(-1) };
  } else if (scenario === "itemedit-versions") {
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    await openEditor();
    const history = () => element("itemedit-history").innerHTML;
    const shown = () => vm.runInContext("itemVersionShown", sandbox);
    const itemIdle = async () => { while (vm.runInContext("itemsJob", sandbox)) await new Promise((r) => setImmediate(r)); await settle(); };
    out.start = history();
    element("items-request").value = "날개를 <b>크게</b>";
    await vm.runInContext("askItemPlan()", sandbox);
    await itemIdle();
    out.first = { body: seen.itemPlans[0], shown: shown(), history: history() };
    vm.runInContext("itemsAct", sandbox)({ act: "comment", item: "p2" }, { value: "더 천천히" });
    await vm.runInContext("askItemPlan({refine: true})", sandbox);
    await itemIdle();
    out.second = { from: seen.itemPlans[1].from, shown: shown(), count: vm.runInContext("itemVersions.length", sandbox) };
    // v1 pressed, the card not changed since v2 came: nothing asked
    let confirms = seen.confirms;
    vm.runInContext("showItemVersion(1)", sandbox);
    await settle();
    out.v1 = { shown: shown(), asked: seen.confirms - confirms, request: vm.runInContext("itemsCard.request", sandbox),
               fromAi: vm.runInContext("itemsCard.fromAi", sandbox), comment: vm.runInContext('itemsCard.plan.items[1].comment', sandbox) };
    // changed, then v2 pressed and 취소: v1 stays; 「저장된 움직임」 agreed
    vm.runInContext("itemsAct", sandbox)({ act: "remove", item: "p1" });
    confirmAnswer = false;
    confirms = seen.confirms;
    vm.runInContext("showItemVersion(2)", sandbox);
    out.kept = { shown: shown(), asked: seen.confirms - confirms };
    confirmAnswer = true;
    vm.runInContext("showItemVersion(0)", sandbox);
    out.saved = { shown: shown(), fromAi: vm.runInContext("itemsCard.fromAi", sandbox), savedCard: vm.runInContext("itemsSaved()", sandbox) };
    // a save from v2: from v2, a version of its own
    vm.runInContext("showItemVersion(2)", sandbox);
    vm.runInContext("itemsAct", sandbox)({ act: "way", ask: "0", way: "skip" });
    await element("btn-itemedit-save").onclick();
    await settle();
    out.save = { from: seen.itemSaves[0].from, shown: shown(), history: history() };
    element("itemedit-history").onclick({ target: { closest: () => ({ dataset: { v: "1" } }) } });
    out.pressed = shown();
    // 되돌리기: the saved settings' card, 이력 back on 「저장된 움직임」, and v1 opens again when pressed
    vm.runInContext("itemsAct", sandbox)({ act: "revert" });
    out.reverted = { shown: shown(), selected: /<li class="selected" data-v="0"/.test(history()) };
    vm.runInContext("showItemVersion(1)", sandbox);
    out.reopened = shown();
  } else if (scenario === "itemedit-export") {
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    const buttons = () => ({ lottie: element("btn-itemedit-export").disabled, gif: element("btn-itemedit-gif").disabled });
    sandbox.setMode = (m) => vm.runInContext(`mode = ${JSON.stringify(m)}`, sandbox);
    const opening = vm.runInContext('openItemEditor("backitem004")', sandbox);
    out.before = buttons();
    await opening;
    await settle();
    out.ready = buttons();
    let go;
    exportGate = new Promise((r) => { go = r; });
    const going = vm.runInContext('exportItem("lottie")', sandbox);
    await settle();
    out.going = buttons();
    go();
    await going;
    exportGate = null;
    out.lottie = { post: seen.exports[0], note: seen.notes[seen.notes.length - 1] };
    await vm.runInContext('exportItem("gif")', sandbox);
    out.gif = { post: seen.gifs[0], note: seen.notes[seen.notes.length - 1], buttons: buttons() };
    exportFails = true;
    await vm.runInContext('exportItem("gif")', sandbox);
    out.failed = { toast: seen.toasts[seen.toasts.length - 1], notes: seen.notes.length };
    exportFails = false;
    // a preview that fails: what was shown before is not exported as if it were the card's
    itemPreviewFails = true;
    await vm.runInContext("renderItemsPreview()", sandbox);
    await settle();
    out.previewFailed = { buttons: buttons(), status: element("items-status").textContent,
                          posts: seen.exports.length + seen.gifs.length };
    await vm.runInContext('exportItem("lottie")', sandbox);
    out.previewFailed.after = seen.exports.length + seen.gifs.length;
  } else if (scenario === "works-items") {
    vm.runInContext('mode = "edit"; selection = {faceexpression: "faceexpression001-01"}', sandbox);
    sandbox.setMode = (m) => vm.runInContext(`mode = ${JSON.stringify(m)}`, sandbox);
    element("item-works-list").hidden = true;
    // backitem004: saved (k3), then opened again (k4, a work of its own): listed with k4; headwear029: saved last, not listed
    itemHistoryAnswer = { kept: 50, works: [
      { drafts: [ITEM_VERSION("k4", HISTORY_T + 240, "다시 <b>크게</b>")] },
      { drafts: [ITEM_VERSION("k1", HISTORY_T + 60, "날개"), ITEM_VERSION("k2", HISTORY_T + 120, "더", "plan", { from: "k1" }),
                 ITEM_VERSION("k3", HISTORY_T + 180, "저장", "save", { from: "k2" })] },
      { drafts: [ITEM_VERSION("m1", HISTORY_T + 300, "귀", "save", { item: "headwear029", slot: "headwear", slotLabel: "헤드웨어" })] }] };
    await vm.runInContext("loadWorks()", sandbox);
    out.listed = vm.runInContext("itemWorks.map((w) => [w.slot, w.item, w.versions.map((d) => d.id), w.tail.map((d) => d.id)])", sandbox);
    out.working = vm.runInContext('[itemWorking("bditem", "backitem004"), itemWorking("headwear", "headwear029")]', sandbox);
    out.edits = seen.edits || 0;  // (the grid drawn anew: its 「작업 중」 changed)
    await vm.runInContext("loadWorks()", sandbox);
    out.editsAgain = seen.edits || 0;  // (nothing changed: not drawn again)
    out.button = element("btn-item-works").innerHTML;
    element("btn-item-works").onclick();
    await settle();
    out.html = element("item-works-list").innerHTML;
    // the row pressed: the editor on the item, every version of it read, the newest shown; k1 no longer kept
    historyGone.add("k1");
    await element("item-works-list").onclick({ target: { closest: () => ({ dataset: { open: "0" } }) } });
    await settle();
    out.opened = { mode: vm.runInContext("mode", sandbox), tab: vm.runInContext("tabKey", sandbox), asked: seen.itemOpened,
                   versions: vm.runInContext("itemVersions.map((x) => [x.v, x.id, x.kind, x.request])", sandbox),
                   shown: vm.runInContext("itemVersionShown", sandbox), read: vm.runInContext("itemsCard.plan.read", sandbox),
                   toast: seen.toasts[seen.toasts.length - 1], listClosed: element("item-works-list").hidden };
    // 「움직임」 on it: the versions in 이력 too, the saved settings shown
    seen.itemOpened = [];
    vm.runInContext('mode = "edit"', sandbox);
    await openEditor();
    out.plain = { versions: vm.runInContext("itemVersions.map((x) => x.id)", sandbox), shown: vm.runInContext("itemVersionShown", sandbox) };
  } else if (scenario === "item-acts") {
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    await openEditor();
    const act = (d) => vm.runInContext("itemsAct", sandbox)(d, null);
    const lastPreview = () => seen.itemPreviews[seen.itemPreviews.length - 1];
    vm.runInContext('itemsCard = newCard(ITEM_AI(), {fromAi: true, request: "날개를 크게"}); renderItemsCard()', sandbox);
    const previews = seen.itemPreviews.length;
    act({ act: "option", item: "p1", option: "now" });
    await settle();
    out.option = { previews: seen.itemPreviews.length - previews, body: lastPreview(), card: element("items-card").innerHTML };
    act({ act: "remove", item: "p2" });
    await settle();
    out.removed = { removed: lastPreview().plan.items[1].removed, card: element("items-card").innerHTML };
    act({ act: "restore", item: "p2" });
    act({ act: "side", item: "p1", side: "" });
    await settle();
    out.side = lastPreview().plan.items[0].side;
    // where it moves: the preview's boxes for the part picked; a press adds the box under it (the smallest), again drops it
    act({ act: "pick", item: "p1" });
    out.pick = { focus: vm.runInContext("itemsFocus", sandbox), overlay: element("item-overlay").hidden, boxes: element("item-overlay").innerHTML };
    vm.runInContext("itemsPickAt({x: 220, y: 170})", sandbox);
    await settle();
    out.picked = lastPreview().plan.items[0].elements;
    vm.runInContext("itemsPickAt({x: 120, y: 120}); itemsPickAt({x: 220, y: 170})", sandbox);
    await settle();
    // (no box left: the part moves nothing, left out of the preview; 저장 stopped)
    out.empty = { previewed: lastPreview().plan.items.map((i) => i.id), block: vm.runInContext("itemPlanBlock(itemsCard.plan)", sandbox) };
    const saves = (seen.itemSaves || []).length;
    await act({ act: "save" });
    out.emptySave = { posts: (seen.itemSaves || []).length - saves, toast: seen.toasts[seen.toasts.length - 1] };
    vm.runInContext("itemsPickAt({x: 120, y: 120})", sandbox);
    out.askBlock = vm.runInContext("itemPlanBlock(itemsCard.plan)", sandbox);
    act({ act: "way", ask: "0", way: "body" });
    out.wayBlock = vm.runInContext("itemPlanBlock(itemsCard.plan)", sandbox);
    // a comment: counted on 다시 다듬기, no card drawn again
    act({ act: "comment-open", item: "p2" });
    vm.runInContext("itemsAct", sandbox)({ act: "comment", item: "p2" }, { value: "더 천천히" });
    out.comment = vm.runInContext("itemRefineText(itemsCard.plan)", sandbox);
    await act({ act: "save" });
    out.save = (seen.itemSaves || []).slice(-1)[0];
    out.afterSave = { infos: seen.itemInfos.length, fromAi: vm.runInContext("itemsCard.fromAi", sandbox), saved: vm.runInContext("itemsSaved()", sandbox) };
    act({ act: "remove", item: "p1" });
    out.edited = vm.runInContext("itemsSaved()", sandbox);
    act({ act: "revert" });
    out.reverted = vm.runInContext("itemsSaved()", sandbox);
  } else if (scenario === "item-ask") {
    vm.runInContext('selection = {faceexpression: "faceexpression001-01"}', sandbox);
    await openEditor();
    const itemIdle = async () => { while (vm.runInContext("itemsJob", sandbox)) await new Promise((r) => setImmediate(r)); await settle(); };
    element("items-request").value = "날개를 크게";
    out.first = { took: await vm.runInContext("askItemPlan()", sandbox), yeses: seen.yeses.length };
    out.body = seen.itemPlans[0];
    await itemIdle();
    out.came = { fromAi: vm.runInContext("itemsCard.fromAi", sandbox), request: vm.runInContext("itemsCard.request", sandbox),
                 button: element("btn-items-plan").textContent, toast: seen.toasts[seen.toasts.length - 1], card: element("items-card").innerHTML };
    // 다시 연출안 생성하기: asked first; 취소 sends nothing
    yesAnswer = false;
    out.anew = { took: await vm.runInContext("askItemPlan()", sandbox), yes: seen.yeses[seen.yeses.length - 1], plans: seen.itemPlans.length };
    yesAnswer = true;
    // 다시 다듬기: the card as left with its comment, and the request it was asked with
    vm.runInContext("itemsAct", sandbox)({ act: "comment", item: "p2" }, { value: "더 천천히" });
    element("items-request").value = "";
    await vm.runInContext("itemsAct", sandbox)({ act: "refine" });
    out.refine = seen.itemPlans[seen.itemPlans.length - 1];
    await itemIdle();
    // the saved card changed, then 연출안 받기: asked first (its changes go); the saved card refined by its comments alone
    await vm.runInContext('pickItem("backitem004", {again: true})', sandbox);
    vm.runInContext("itemsAct", sandbox)({ act: "remove", item: "p1" });
    element("items-request").value = "날개";
    yesAnswer = false;
    await vm.runInContext("askItemPlan()", sandbox);
    out.savedEdited = { yes: seen.yeses[seen.yeses.length - 1].title, plans: seen.itemPlans.length };
    yesAnswer = true;
    await vm.runInContext('pickItem("backitem004", {again: true})', sandbox);
    element("items-request").value = "";
    vm.runInContext("itemsAct", sandbox)({ act: "comment", item: "p1" }, { value: "더 크게" });
    const confirmsBefore = seen.confirms;
    await vm.runInContext("itemsAct", sandbox)({ act: "refine" });
    out.byComments = seen.itemPlans[seen.itemPlans.length - 1];
    out.byCommentsAsked = seen.confirms - confirmsBefore;  // (nothing is lost: the server keeps what has no comment)
    await itemIdle();
  } else if (scenario === "works-trash") {
    itemHistoryAnswer = { kept: 50, works: [{ drafts: [ITEM_VERSION("k1", HISTORY_T, "날개"), ITEM_VERSION("k2", HISTORY_T + 60, "저장", "save"),
                                                       ITEM_VERSION("k3", HISTORY_T + 120, "더", "plan"), ITEM_VERSION("k4", HISTORY_T + 180, "또", "plan")] }] };
    await vm.runInContext("loadWorks()", sandbox);
    const bin = () => element("item-works-list").onclick({ target: { closest: () => ({ dataset: { trash: "0" } }) } });
    confirmAnswer = false;  // (said no: nothing deleted)
    await bin();
    out.declined = [seen.deletes || [], seen.confirmTexts.at(-1)];
    confirmAnswer = true;
    await bin();
    out.deleted = [seen.deletes, seen.toasts.at(-1)];
    deleteFails = Object.assign(new Error("<b>디스크</b>"), { status: 500 });
    await bin();
    out.refused = seen.toasts.at(-1);
  }
  Object.assign(out, { polls: seen.polls, stills: seen.stills, played: seen.played, toasts: seen.toasts, posts: seen.posts });
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e.stack || String(e)); process.exit(1); });
