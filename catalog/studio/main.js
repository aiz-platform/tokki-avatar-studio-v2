// Avatar Studio (the tabs, the toolbar, 모아보기, and the page put up).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // ---------------------------------------------------------------- modes + toolbar
  // a tab's button (data-mode) and the page's mode it opens, where they differ: 모션 and 리깅 are the 리깅 테스트's page
  const TAB_MODE = { motion: "motionv2", rig: "rigtest" };
  // what each tab is for, a line beside the tabs (none in the maker and the item editor: their own titles say it)
  const TAB_NOTES = {
    edit: "아이템을 골라 아바타에 입혀 보고, 헤어 · 악세사리 · 바디템의 움직임을 만듭니다. 여기서 만든 아바타를 다른 탭에서도 씁니다.",
    saved: "지금 아바타의 조합을 저장하고 다시 불러옵니다.",
    motion: "모션을 보고, 말로 부탁해 새로 만들고, 내보냅니다.",
    lab: "여러 옷을 고른 포즈로 한 번에 봅니다.",
    check: "모든 옷과 모션에서 이상한 곳을 찾습니다.",
    package: "고른 모션을 모든 아이템의 Lottie나 엔진 데이터로 내보냅니다.",
    rig: "포즈를 바꿔 보며 확인합니다. 관절 규칙을 바꾸면 모든 옷에 적용됩니다.",
  };
  // a designer pose as the screens name it: its own name (동작01) is what the records and memos keep. The 리깅 테스트's page
  // has the same list (POSE_LABEL, tests/test_lab.py)
  const POSE_LABEL = { 동작01: "한 다리 들기", 동작02: "턱 괴고 다리 차기", 동작03: "위로 찌르기", 동작04: "쪼그려 앉기", 동작05: "옆으로 깊이 앉기", 동작06: "손 들고 다리 꼬기" };
  const poseLabel = (n) => POSE_LABEL[n] || n;
  const menuTab = {};  // menu -> its tab used last
  const tabOf = (m) => Object.keys(TAB_MODE).find((t) => TAB_MODE[t] === m) || m;
  // the line of the tab open is read aloud (#tab-note) and is each tab's tooltip, a menu's with one tab
  function renderTabNote() {
    $("tab-note").textContent = ["itemedit", "draft"].includes(mode) ? "" : TAB_NOTES[tabOf(mode)];
    document.querySelectorAll("#modes .mode-group").forEach((g) => {
      const tabs = [...g.querySelectorAll("button")];
      tabs.forEach((b) => { b.title = TAB_NOTES[b.dataset.mode]; });
      document.querySelector(`#menus button[data-menu="${g.dataset.menu}"]`).title = tabs.length === 1 ? tabs[0].title : "";
    });
  }
  function setMode(next) {
    next = TAB_MODE[next] || next;
    const was = mode;
    mode = next;
    // the item editor ("itemedit") is the 아이템 tab's: its button stays pressed. Leaving the item editor drops its state (itemedit.js asked first: the tab buttons below)
    if (mode !== "itemedit" && was === "itemedit") dropItem();
    const tab = ["itemedit", "draft"].includes(mode) ? "edit" : tabOf(mode);
    document.querySelectorAll("#modes button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === tab)));
    const menu = document.querySelector(`#modes button[data-mode="${tab}"]`).parentElement.dataset.menu;
    menuTab[menu] = tab;
    document.querySelectorAll("#modes .mode-group").forEach((g) => { g.hidden = g.dataset.menu !== menu || g.querySelectorAll("button").length < 2; });
    document.querySelectorAll("#menus button").forEach((b) => b.setAttribute("aria-current", String(b.dataset.menu === menu)));
    $("panel-edit").hidden = mode !== "edit";
    $("panel-draft").hidden = mode !== "draft";
    $("panel-saved").hidden = mode !== "saved";
    $("panel-motionv2").hidden = mode !== "motionv2";
    $("panel-lab").hidden = mode !== "lab";
    $("panel-rigtest").hidden = mode !== "rigtest";
    $("panel-itemedit").hidden = mode !== "itemedit";
    itemEditPlaceStage(mode === "itemedit");  // the preview and its player in the item editor's left column, or back
    if (mode !== "itemedit") leaveItems();
    frameBusy(false);  // (the tab opened puts the ring back while it makes what it plays)
    $("panel-check").hidden = mode !== "check";
    $("panel-package").hidden = mode !== "package";
    renderTabNote();
    $("player").hidden = mode !== "itemedit";
    $("toolbar").hidden = ["motionv2", "itemedit", "rigtest", "draft"].includes(mode);  // these tabs play the avatar, not the editor
    $("layers-box").hidden = $("selection-box").hidden = mode !== "edit";  // what the avatar is made of: for editing it
    // no preview column where the avatar is not what the tab is about (세트 saves the one shown; the item editor has
    // the preview in its left column)
    document.querySelector("main.layout").classList.toggle("wide", ["check", "lab", "package", "itemedit", "rigtest", "motionv2", "draft"].includes(mode));
    $("save-form").classList.remove("open");
    // thumbnails hold lottie players: free them when their panel is hidden
    if (mode !== "saved") ["saved-cards", "random-cards"].forEach((id) => $(id).querySelectorAll(".frame").forEach(destroyAvatar));
    if (mode === "edit") renderEdit();
    if (mode === "saved") renderSets();
    if (mode === "check") renderCheckTab();
    if (mode === "package") renderPackageTab();
    if (mode === "lab") openLab();
    // 리깅 테스트: the pose rig lab (tools/pose_rig_lab, built into catalog/rig_test/index.html), a page of its own beside
    // this one (also from a file: it needs no server); loaded the first time the tab is opened (5 MB)
    if (mode === "rigtest" && !$("rigtest-frame").getAttribute("src")) $("rigtest-frame").src = "rig_test/index.html";
    if (["motionv2", "package"].includes(mode) && !$("motionv2-frame").getAttribute("src")) $("motionv2-frame").src = "rig_test/index.html?view=motions";
    document.querySelector("main.layout").classList.toggle("fill", mode === "motionv2");
    fitMotionV2Frame();
    if (mode === "edit") loadWorks();  // 작업 내역 read anew (history.js: the item editor keeps versions meanwhile)
    renderPreview();
  }
  // the 파츠 v2 motions' page as tall as the window below its top: to the window's bottom edge, the studio's page not
  // scrolled (a window too short for MOTION_V2_MIN scrolls it); again when the window changes
  const MOTION_V2_MIN = 400;
  function fitMotionV2Frame() {
    if (mode !== "motionv2") return;
    const frame = $("motionv2-frame");
    frame.style.height = `${Math.max(MOTION_V2_MIN, innerHeight - (frame.getBoundingClientRect().top + scrollY))}px`;
  }
  window.addEventListener("resize", fitMotionV2Frame);
  // (out of the item editor only with its card's changes given up: itemedit.js's itemEditLeaveOk)
  function openTab(tab) {
    if (mode === "itemedit" && !itemEditLeaveOk()) return;
    setMode(tab);
  }
  document.querySelectorAll("#modes button").forEach((b) => { b.onclick = () => openTab(b.dataset.mode); });
  // a menu opens the tab of it used last, its first at first
  document.querySelectorAll("#menus button").forEach((b) => { b.onclick = () =>
    openTab(menuTab[b.dataset.menu] || document.querySelector(`#modes [data-menu="${b.dataset.menu}"] button`).dataset.mode); });
  renderTabNote();  // (the studio opens on 아이템 without setMode: the menu's own markup says so)

  // ---------------------------------------------------------------- 모아보기
  // the 리깅 테스트's page as a grid: the outfits in its poses; it needs no server and is sent nothing
  function openLab() {
    if (!$("lab-frame").getAttribute("src")) $("lab-frame").src = "rig_test/index.html?view=grid";
  }
  // the 리깅 테스트 and 모션 (the one on show): told the top, bottom and set 편집 has on (a slot's default, the inner wear, as none), when it
  // says it is ready and each time the avatar changes; it puts on their v2 conversions where it has them. The whole
  // selection too: its face, hair and accessories (POST /api/rig-test/avatar)
  // (출시's cards have the pictures the 모션 tab's page draws: package.js)
  const V2_FRAMES = { rigtest: "rigtest-frame", motionv2: "motionv2-frame", package: "motionv2-frame" };
  function rigTestSend() {
    const frame = $(V2_FRAMES[mode]);
    if (frame.contentWindow && frame.getAttribute("src")) tellAvatar(frame, effectiveSelection(selection));
  }
  function tellAvatar(frame, sel) {
    const worn = (k) => (sel[k] && sel[k] !== slots[k]?.defaultItemId ? sel[k] : null);
    frame.contentWindow.postMessage({ type: "rig-test:avatar", top: worn("top"), bottom: worn("bottom"), shoes: worn("shoes"), socks: worn("socks"), setup: worn("setup"), selection: sel, background: resolveAvatar(sel).background || "#ffffff", moves: itemMovesSaved }, location.origin);
  }
  window.addEventListener("message", (e) => {
    if (e.origin === location.origin && e.data?.type === "rig-test:ready" && V2_FRAMES[mode] && e.source === $(V2_FRAMES[mode]).contentWindow) rigTestSend();
  });
  window.addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.source !== $("lab-frame").contentWindow) return;
    const type = e.data?.type;
    if (type === "joint-lab:height" && e.data.height > 0) $("lab-frame").style.height = `${Math.ceil(e.data.height)}px`;
    else if (type === "rig-test:add-set") addSetFromLab(e.data);
  });
  // 모아보기's 크게 보기 → 「세트에 추가」: the avatar 편집 has on with that cell's top, bottom or one-piece outfit put on (a set worn
  // taken off first: the top or bottom shows), named as asked, kept as 세트's 저장 keeps one. The page is told how it went
  async function addSetFromLab(data) {
    const reply = (msg) => $("lab-frame").contentWindow?.postMessage({ type: "rig-test:set-added", ...msg }, location.origin);
    const slot = data?.slot, item = data?.item;
    if (!["top", "bottom", "setup"].includes(slot) || typeof item !== "string" || !findItem(slot, item)) return reply({ error: "카탈로그에 없는 옷입니다" });
    let sel = effectiveSelection(selection);
    if (slots.setup && sel.setup && sel.setup !== slots.setup.defaultItemId) sel = applySelection(sel, "setup", slots.setup.defaultItemId ?? null);
    sel = effectiveSelection(applySelection(sel, slot, item));
    const name = ((await askText("세트 이름", `${item} 조합`, { maxLength: 40 })) || "").trim().slice(0, 40);
    if (!name) return reply({ cancelled: true });
    const set = { id: newId(), name, createdAt: Date.now(), catalogVersion: catalog.version, selection: sel };
    sets = [...sets, set];
    if (!(await keepSet(set))) { sets = sets.filter((x) => x !== set); return reply({ error: "저장하지 못했습니다" }); }
    renderSaved();
    toast(`'${name}' 세트에 추가됨`);
    reply({ name });
  }

  $("btn-settings").hidden = !SERVER;  // (the AI connection is the server's)
  $("btn-settings").onclick = openSettings;
  $("btn-logout").hidden = !window.avatarShell?.logout;  // (the Mac app that asked for the sign-in gives it: app/preload.js)
  $("btn-logout").onclick = async () => {
    if (await askYes("로그아웃할까요?", "저장하지 않은 작업은 사라지고, 돌고 있는 작업은 멈춥니다.", { ok: "로그아웃" })) window.avatarShell.logout();
  };
  let guide = null;  // (the user guide's window; in the app the shell opens its own and this stays null, app/main.js)
  $("btn-help").onclick = () => {
    if (guide && !guide.closed) guide.focus();
    else guide = window.open("guide.html", "studio-guide", "width=1100,height=800");
  };
  // (작업 ▾: work.js)
  $("btn-save").onclick = openSaveForm;
  $("btn-random").onclick = () => setSelection(randomSelection());
  $("btn-reroll").onclick = reroll;
  $("btn-default").onclick = () => setSelection(defaultSelection());
  $("btn-undo").onclick = () => {
    if (!history.length) return;
    const prev = history[history.length - 1];
    history = history.slice(0, -1);
    setSelection(prev, { remember: false });
  };
  $("btn-motion").onclick = (e) => { motion = !motion; e.currentTarget.setAttribute("aria-pressed", String(motion)); renderPreview(); };
  $("btn-emoji").onclick = (e) => { showEmoji = !showEmoji; e.currentTarget.setAttribute("aria-pressed", String(showEmoji)); renderPreview(); };
  $("btn-copy").onclick = async () => {
    try { await navigator.clipboard.writeText($("selection").textContent); toast("복사했습니다"); }
    catch { toast("복사하지 못했습니다. 직접 선택해 복사하세요"); }
  };

  const fromHash = selectionFromHash();
  if (fromHash) selection = fromHash;
  renderPreview();
  renderSaved();
  renderEdit();
  // the manifest marks the items that move on their own: draw the grid again once it is here
  // (and the preview plays those items)
  if (SERVER) refreshManifest().then(() => { if (mode === "edit") renderEdit(); renderPreview(); })
    .catch(() => {});
  // the saved sets from sets/ (tests/viewer_sets.js waits on it)
  window.studioSetsReady = SERVER ? loadServerSets().then(() => { renderSaved(); renderPreview(); }) : Promise.resolve();
