// Avatar Studio: the header's 작업 ▾ (the designer's work going out to others and coming in from them).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use (it is loaded after items.js and itemedit.js, before main.js).
//   작업 내보내기    all of this studio's settings and work in one zip (POST api/export/work: output/work-<날짜_NN>.zip), shown
//                   in the Finder (POST api/export/reveal)
//   작업 불러오기…   a work zip picked: what is in it asked first (POST api/import/work/check: nothing written) and shown in
//                   #work-import, a group a box: how many come in new, take the place of mine, are the same, cannot be
//                   taken (each with why). 불러오기 takes all of it (POST api/import/work; my work as it was goes to a zip of
//                   its own first), then the sets, the manifest and the tab are read again and the items whose settings came
//                   in are followed as they are made again, and the replaced motions' pieces as they are deleted (pollJob)
//   메모 ▾           the memos listed (each copied, or all), the memos alone out in a zip ({only: "memos"}) and in from one, then listed
//   Lottie 다시 가져오기…  a motion Lottie the studio exported, edited in After Effects, picked: what it gives asked
//                   first (POST api/motion-reimport/check: nothing written) and shown in #reimport: what was read (bones,
//                   face shapes, opacity, colours), what was left and why, what was fitted to the rules; then kept as a
//                   new motion or in place of one of mine (asked first, mine to the trash: POST api/motion-reimport/save)
//   최근 내보낸 것   the newest exports (GET api/export/recent: the dated folders and the work zips), pressed: shown in
//                   the Finder
// What came from the zip (names, notes) only ever goes in by textContent.
"use strict";

  const WORK_ZIP_MAX = 32 << 20;  // studio_server.WORK_IMPORT_ZIP_MAX
  const WORK_GROUP_TITLES = { accessory: "악세사리·바디템 움직임 설정", hair: "헤어 움직임 설정", type: "스페셜 아이템 모션 타입", outfit: "의상 조정 · 조각 수정",
                              motion: "내가 만든 모션", release: "릴리즈 표시", set: "세트", draft: "올린 SVG 시안", memo: "메모",
                              kept: "모션 점검에서 괜찮다고 한 것", ignore: "문제 아님으로 숨긴 점검", history: "작업 기록" };
  const WORK_STATE_WORDS = { new: "새로 추가", differs: "파일의 내용으로 바뀜", same: "같아서 그대로", copy: "사본으로 추가", skip: "불러올 수 없음" };
  let workImport = null;  // {zip: base64, plan} of the zip being asked about (the dialog open)
  let reimport = null;    // {lottie, check, name} of the Lottie being asked about (#reimport open)
  const REIMPORT_MAX = 32 << 20;  // studio_server.REIMPORT_BODY_MAX
  const REIMPORT_READ_WORDS = { bones: "뼈", morphs: "얼굴 모양", opacity: "불투명도", tints: "색" };
  let workBusy = false;   // an export, a check or an import going: the menu's buttons wait

  const workPost = (body) => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  function workEl(tag, cls, text, attrs) {  // (textContent only: never markup)
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
    return el;
  }

  // ---------------------------------------------------------------- the menu
  function workMenuShut() {
    $("work-list").hidden = true;
    $("btn-work-menu").setAttribute("aria-expanded", "false");
  }
  async function workMenuOpen() {
    $("work-list").hidden = false;
    $("btn-work-menu").setAttribute("aria-expanded", "true");
    const list = $("work-recent");
    list.replaceChildren(workEl("p", "catalog-empty", "목록을 읽는 중…"));
    let exports;
    try { exports = (await fetchJson("api/export/recent")).exports; }
    catch (e) { list.replaceChildren(workEl("p", "catalog-empty", `목록을 읽지 못했습니다: ${e.message}`)); return; }
    if (!exports.length) { list.replaceChildren(workEl("p", "catalog-empty", "아직 내보낸 것이 없습니다")); return; }
    list.replaceChildren(...exports.map((e) => {
      const name = e.path.split("/").pop();
      const button = workEl("button", "catalog-pick work-recent-item", null, { type: "button", title: "Finder에서 엽니다" });
      button.append(workEl("span", "", e.kind === "work" ? `${name.startsWith("memo-") ? "메모" : "작업"} · ${name}` : `폴더 · ${name}`),
                    workEl("span", "catalog-when", catalogDate(e.at)));
      button.onclick = async () => {
        workMenuShut();
        try { await fetchJson("api/export/reveal", workPost({ path: e.path })); }
        catch (err) { toast(`Finder를 열지 못했습니다: ${err.message}`); }
      };
      return button;
    }));
  }
  $("work-menu").hidden = !SERVER;  // (the server writes and reads the zips)
  $("btn-work-menu").onclick = () => ($("work-list").hidden ? workMenuOpen() : workMenuShut());
  document.addEventListener("click", (e) => { if (!$("work-menu").contains(e.target)) workMenuShut(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") workMenuShut(); });

  // ---------------------------------------------------------------- 메모 (pipeline/memos.py): the designer's words to the
  // developer, an outfit's pose or a motion's frame each, in one list: opened where it was written, marked 처리함
  function memoMenuShow(open) {
    $("memo-list").hidden = !open;
    $("btn-memo-menu").setAttribute("aria-expanded", String(open));
  }
  $("memo-menu").hidden = !SERVER;
  $("btn-memo-menu").onclick = () => memoMenuShow($("memo-list").hidden);
  document.addEventListener("click", (e) => { if (!$("memo-menu").contains(e.target)) memoMenuShow(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") memoMenuShow(false); });
  // the button's count: those to do (also called by the 파츠 v2 motions' page as it saves one: motion_check.js)
  const showMemoCount = (list) => { const n = list.filter((m) => !m.done).length; $("btn-memo-menu").textContent = n ? `메모 ${n}` : "메모"; };
  async function countMemos() {
    if (!SERVER) return;
    try { showMemoCount(await fetchJson("api/memos")); } catch { /* the count as it was */ }
  }
  countMemos();
  $("btn-memo-export").onclick = () => { memoMenuShow(false); workExport({ only: "memos" }, "메모를"); };
  $("btn-memo-import").onclick = () => {
    if (workBusy) return;
    memoMenuShow(false);
    $("memo-import-file").value = "";
    $("memo-import-file").click();
  };
  $("memo-import-file").onchange = async (e) => {
    const file = e.target.files?.[0];
    if (!file || workBusy) return;
    if (file.size > WORK_ZIP_MAX) return toast(`파일이 너무 큽니다 (${WORK_ZIP_MAX >> 20} MB까지)`);
    workBusy = true;
    let got;
    try { got = await fetchJson("api/import/work", workPost({ zip: await workBase64(file), only: "memos" })); }
    catch (err) { toast(`메모를 불러오지 못했습니다: ${err.message}`); return; }
    finally { workBusy = false; }
    const of = got.plan.entries.filter((x) => x.group === "memo"), skips = of.filter((x) => x.state === "skip").length;
    toast(!of.length ? "이 파일에는 메모가 없습니다" : (got.added.memo ? `메모 ${got.added.memo}개를 불러왔습니다` : "새로 들어온 메모가 없습니다") +
      (skips ? ` · 읽지 못한 메모 ${skips}개` : "") + (got.backup ? `. 바뀌기 전 메모는 ${got.backup.split("/").pop()}에 저장했습니다` : ""));
    readDrafts();
    if (of.length) openMemos(got.added.memo);
  };
  // a memo's place and what it was worn with, in words: 「상의 top001 · 한 다리 들기」; copied, with the name the files use
  const memoOutfit = (id) => `${POSE_SLOTS[id.slice(0, -3)] || "옷"} ${id}`;
  const memoWorn = (m) => m.worn.map((w) => memoOutfit(w.split("/").pop())).join(", ") || "샘플";
  const memoTitle = (m) => (m.kind === "motion" ? `모션 ${m.label} · ${(m.place / 30).toFixed(1)}초` : `${memoOutfit(m.target)} · ${poseLabel(m.place)}`);
  const memoText = (m) => [
    m.kind === "motion" ? `[모션 ${m.label} (${m.target})] ${(m.place / 30).toFixed(1)}초 (${m.place}프레임)`
      : `[${memoOutfit(m.target)}] ${poseLabel(m.place)}${poseLabel(m.place) === m.place ? "" : ` (${m.place})`}`,
    `입은 것: ${memoWorn(m)}`, `메모: ${m.memo}`, ...(m.answer ? [`답: ${m.answer}`] : []), ...(m.done ? ["상태: 처리함"] : [])].join("\n");
  async function memoCopy(list) {
    try { await navigator.clipboard.writeText(list.map(memoText).join("\n\n")); toast(`메모 ${list.length}개를 복사했습니다`); }
    catch { toast("복사하지 못했습니다"); }
  }
  let memosBrought = null;  // how many the file just loaded brought in: said in the window it opens, until opened again
  async function openMemos(brought = null) {
    memosBrought = brought;
    workMenuShut();
    memoMenuShow(false);
    try { renderMemos(await fetchJson("api/memos")); $("memos").hidden = false; }
    catch (e) { toast(`메모를 읽지 못했습니다: ${e.message}`); }
  }
  function renderMemos(list) {
    const open = list.filter((m) => !m.done).length, shown = $("memos-body").querySelector(".memo-done")?.open;
    showMemoCount(list);
    $("memos-copy").hidden = !list.length;
    $("memos-copy").onclick = () => memoCopy(list);
    $("memos-meta").textContent = list.length ? (memosBrought === null ? "" : `불러온 메모 ${memosBrought}개 · `) + `할 것 ${open}개 · 처리함 ${list.length - open}개` : "아직 메모가 없습니다. 아이템의 「포즈별 보기 · 메모」나 모션(파츠 v2)의 「메모」에서 남깁니다.";
    const typed = new Map([...$("memos-body").querySelectorAll("input")].filter((i) => i.value !== i.defaultValue).map((i) => [i.dataset.id, i.value]));  // (answers not saved yet)
    const rows = list.map((m) => {
      const row = workEl("div", "memo-row" + (m.done ? " done" : ""), null, { "data-id": m.id }), acts = workEl("form", "memo-acts");
      const go = workEl("button", "", "열기", { type: "button" }), done = workEl("button", "", m.done ? "다시 할 것으로" : "처리함", { type: "button" });
      const head = workEl("div", "memo-head"), copy = workEl("button", "memo-copy", "복사하기", { type: "button" });
      copy.onclick = () => memoCopy([m]);
      head.append(workEl("b", "", memoTitle(m)), copy);
      go.onclick = () => { if (mode === "itemedit" && !itemEditLeaveOk()) return; $("memos").hidden = true; if (m.kind === "motion") openMotionMemo(m); else openDraft(m.target, null, "poses"); };
      const answer = workEl("input", "", null, { type: "text", maxlength: 200, value: m.answer, placeholder: "개발자의 답 한 줄", "aria-label": "개발자의 답", "data-id": m.id });
      if (typed.has(m.id)) answer.value = typed.get(m.id);
      const keep = async (to) => {
        answer.defaultValue = answer.value;
        try { renderMemos(await fetchJson("api/memos/done", workPost({ id: m.id, done: to, answer: answer.value }))); readDrafts(); }
        catch (e) { answer.defaultValue = m.answer; toast(`저장하지 못했습니다: ${e.message}`); }
      };
      done.onclick = () => keep(!m.done);
      acts.onsubmit = (e) => { e.preventDefault(); keep(m.done); };
      acts.append(go, done, answer, workEl("button", "", "답 저장", { type: "submit" }));
      row.append(head, workEl("div", "note", `입은 것: ${memoWorn(m)}`), workEl("p", "", m.memo), ...(m.answer ? [workEl("p", "memo-answer", `답: ${m.answer}`)] : []), acts);
      return row;
    });
    const done = workEl("details", "memo-done");  // (those done folded away, after those to do: the server's order)
    done.open = !!shown;
    done.append(workEl("summary", "", `처리함 ${list.length - open}개`), ...rows.slice(open));
    $("memos-body").replaceChildren(...rows.slice(0, open), ...(open < list.length ? [done] : []));
  }
  // (the page of the 파츠 v2 motions may not be loaded yet: shown once it is)
  function openMotionMemo(m) {
    if (partsSystem !== "v2") setParts("v2");
    setMode("motion");
    const frame = $("motionv2-frame"), show = () => frame.contentWindow.showMotionAt?.(m.target, m.place, m.memo);
    if (frame.contentWindow?.showMotionAt) show(); else frame.addEventListener("load", show, { once: true });
  }
  $("btn-memos").onclick = () => openMemos();
  $("memos-close").onclick = () => { $("memos").hidden = true; };
  $("memos").addEventListener("keydown", (e) => { if (e.key === "Escape") $("memos").hidden = true; });

  // ---------------------------------------------------------------- 작업 내보내기
  $("btn-export-work").onclick = () => { workMenuShut(); workExport({}, "작업을"); };
  async function workExport(body, what) {
    if (workBusy) return;
    workBusy = true;
    try {
      const { path } = await fetchJson("api/export/work", workPost(body));
      try {
        await fetchJson("api/export/reveal", workPost({ path }));
        toast(`${what} 내보냈습니다: ${path}`);
      } catch (e) {
        toast(`${what} ${path}에 내보냈지만 Finder를 열지 못했습니다: ${e.message}`);
      }
    } catch (e) {
      toast(`${what} 내보내지 못했습니다: ${e.message}`);
    } finally {
      workBusy = false;
    }
  };

  // ---------------------------------------------------------------- 작업 불러오기
  $("btn-import-work").onclick = () => {
    if (workBusy) return;
    workMenuShut();
    $("work-import-file").value = "";
    $("work-import-file").click();
  };
  $("work-import-file").onchange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > WORK_ZIP_MAX) return toast(`작업 파일이 너무 큽니다 (${WORK_ZIP_MAX >> 20} MB까지)`);
    workBusy = true;
    let zip, plan;
    try {
      zip = await workBase64(file);
      plan = await fetchJson("api/import/work/check", workPost({ zip }));
    } catch (err) {
      toast(`작업을 읽지 못했습니다: ${err.message}`);
      return;
    } finally {
      workBusy = false;
    }
    workImport = { zip, plan, name: file.name };
    renderWorkImport();  // (after workBusy is down: 불러오기 is pressed only while nothing goes)
    $("work-import").hidden = false;
  };
  function workBase64(file) {  // (the file's bytes in base64, as the server takes them in JSON)
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).replace(/^data:[^,]*,/, ""));
      reader.onerror = () => reject(new Error("파일을 읽지 못했습니다"));
      reader.readAsDataURL(file);
    });
  }
  // the counts said of a group's pieces: 「새로 추가 2 · 같아서 건너뜀 1」 (none said: nothing)
  function workCounts(entries) {
    return ["new", "differs", "copy", "same", "skip"].map((s) => [s, entries.filter((e) => e.state === s).length])
      .filter(([, n]) => n).map(([s, n]) => `${WORK_STATE_WORDS[s]} ${n}`).join(" · ");
  }
  function renderWorkImport() {
    const { plan, name } = workImport;
    const made = plan.manifest.made ? plan.manifest.made.replace("T", " ").slice(0, 16) : "모름";
    $("work-import-meta").textContent = `${name} · 만든 때 ${made}` + (plan.manifest.app ? ` · ${plan.manifest.app}` : "");
    const body = $("work-import-body");
    body.replaceChildren();
    if (!plan.catalog.same && plan.entries.some((e) => e.group === "accessory" || e.group === "hair")) {
      body.append(workEl("div", "warn work-import-warn",
        `카탈로그 버전이 달라 아이템 움직임 설정은 불러오지 않습니다 (파일 ${plan.catalog.zip || "모름"}, 지금 ` +
        `${plan.catalog.current || "모름"}). 상단 「카탈로그 ▾」에서 파일과 같은 버전으로 바꾼 뒤 다시 불러오면 들어옵니다.`));
    }
    for (const [group, title] of Object.entries(WORK_GROUP_TITLES)) {
      const entries = plan.entries.filter((e) => e.group === group);
      if (!entries.length) continue;
      const box = workEl("fieldset", "work-import-group", null, { "data-group": group });
      box.append(workEl("legend", "", title), workEl("div", "note", workCounts(entries)));
      const changed = entries.filter((e) => e.state === "differs" || e.state === "copy");
      if (changed.length) {
        const more = workEl("details", "work-import-skips");
        more.append(workEl("summary", "", `바뀌는 것 ${changed.length}개`), workEl("div", "note", changed.map((e) => e.name).join(", ")));
        box.append(more);
      }
      const skips = entries.filter((e) => e.state === "skip");
      if (skips.length) {
        const more = workEl("details", "work-import-skips");
        more.append(workEl("summary", "", `불러올 수 없는 것 ${skips.length}개`));
        for (const e of skips) more.append(workEl("div", "note", `${e.name}: ${e.note}`));
        box.append(more);
      }
      body.append(box);
    }
    if (plan.skipped.length) body.append(workEl("div", "note", `작업 파일이 아니어서 건너뜀: ${plan.skipped.join(", ")}`));
    if (!plan.entries.length) body.append(workEl("div", "note", "이 파일에는 불러올 작업이 없습니다."));
    workImportFail("");
    workImportReady();
  }
  const workImportSome = () => workImport.plan.entries.some((e) => ["new", "differs", "copy"].includes(e.state));
  function workImportReady() {
    $("work-import-ok").disabled = !workImportSome() || workBusy;
    $("work-import-ok").textContent = workImportSome() ? "불러오기" : "모두 같습니다";
  }
  function workImportFail(text) {
    const box = $("work-import-fail");
    box.hidden = !text;
    box.querySelector(".need-text").textContent = text;
  }
  function workImportShut() {
    $("work-import").hidden = true;
    workImport = null;
  }
  $("work-import-cancel").onclick = () => { if (!workBusy) workImportShut(); };
  $("work-import").addEventListener("keydown", (e) => { if (e.key === "Escape" && !workBusy) workImportShut(); });
  $("work-import-form").onsubmit = async (e) => {
    e.preventDefault();
    if (workBusy || !workImport) return;
    workBusy = true;
    $("work-import-ok").disabled = true;
    $("work-import-ok").textContent = "불러오는 중…";
    let got;
    try {
      got = await fetchJson("api/import/work", workPost({ zip: workImport.zip }));
    } catch (err) {
      workBusy = false;
      workImportFail(`불러오지 못했습니다: ${err.message}`);
      workImportReady();
      return;
    }
    workBusy = false;
    workImportShut();
    toast(workImportedText(got));
    await workAfterImport(got);
  };
  // 「불러왔습니다: 모션 2 · 세트 1. 이전 작업은 work-….zip에 저장했습니다」
  function workImportedText(got) {
    const words = { accessory: "악세사리·바디템 설정", hair: "헤어 설정", type: "모션 타입", outfit: "의상 조정", motion: "모션", release: "릴리즈 표시", set: "세트", draft: "SVG 시안",
                    memo: "메모", kept: "괜찮다고 한 점검 결과", ignore: "숨긴 점검", history: "작업 기록" };
    const said = Object.entries(got.added).filter(([, n]) => n).map(([g, n]) => `${words[g]} ${n}`);
    if (!said.length) return "이미 모두 같습니다";
    return `불러왔습니다: ${said.join(" · ")}. 이전 작업은 ${got.backup.split("/").pop()}에 저장했습니다`;
  }
  // what came in shown: the sets, the manifest (the motions made, the items' settings and motion types), the tab open
  async function workAfterImport(got) {
    if (got.added.set) { await loadServerSets(); renderSaved(); if (mode === "saved") renderSets(); }
    try { await refreshManifest(); } catch { /* the lists show it next time */ }
    if (mode === "motion") renderMotion();
    if (got.added.memo || got.added.draft) readDrafts();
    if (got.added.memo) openMemos(got.added.memo);
    if (got.added.motion) $("motionv2-frame").contentWindow?.refreshMade?.();  // (the 파츠 v2 list, when it was opened)
    if (mode === "edit") renderEdit();
    if (mode === "history") renderHistoryTab();
    if (got.job) pollJob(got.job.id);  // (the items whose settings came in, made again: its progress and its end toasted)
    if (got.deleteJob) pollJob(got.deleteJob.id);  // (the pieces of the motions replaced, deleted)
  }

  // ---------------------------------------------------------------- Lottie 다시 가져오기
  $("btn-reimport").onclick = () => {
    if (workBusy) return;
    workMenuShut();
    $("reimport-file").value = "";
    $("reimport-file").click();
  };
  $("reimport-file").onchange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > REIMPORT_MAX) return toast(`Lottie가 너무 큽니다 (${REIMPORT_MAX >> 20} MB까지)`);
    workBusy = true;
    let lottie, check;
    try {
      try { lottie = JSON.parse(await file.text()); } catch { throw new Error("JSON 파일이 아닙니다"); }
      check = await fetchJson("api/motion-reimport/check", workPost({ lottie }));
    } catch (err) {
      toast(`Lottie를 읽지 못했습니다: ${err.message}`);
      return;
    } finally {
      workBusy = false;
    }
    reimport = { lottie, check, name: file.name };
    renderReimport();
    $("reimport").hidden = false;
  };
  // 「뼈 1개 · 얼굴 모양 2개」 (none read: nothing)
  function reimportReadText(read) {
    return Object.entries(REIMPORT_READ_WORDS).filter(([k]) => read[k]).map(([k, w]) => `${w} ${read[k]}개`).join(" · ");
  }
  function renderReimport() {
    const { check, name } = reimport;
    $("reimport-meta").textContent = `${name} · ${check.label} · ${check.frames}프레임`;
    const body = $("reimport-body");
    body.replaceChildren();
    const read = reimportReadText(check.read);
    body.append(workEl("div", "note reimport-read", read ? `읽은 것: ${read}` : "읽은 것이 없습니다"));
    if (!check.changed) body.append(workEl("div", "warn reimport-unchanged", "바뀐 것이 없습니다"));
    for (const [key, title] of [["skipped", "반영 안 함"], ["fixes", "고친 곳"], ["notes", "알림"]]) {
      if (!check[key].length) continue;
      const box = workEl("div", "reimport-list", null, { "data-list": key });
      box.append(workEl("b", "", title));
      const list = workEl("ul");
      for (const line of check[key]) list.append(workEl("li", "", line));
      box.append(list);
      body.append(box);
    }
    const target = $("reimport-target");
    target.replaceChildren(...check.replaceable.map((r) => workEl("option", "", `${r.label} · ${r.name}`, { value: r.name })));
    const mine = check.replaceable.some((r) => r.name === check.name);
    $("reimport-as").querySelector('option[value="replace"]').disabled = !check.replaceable.length;
    $("reimport-as").value = mine ? "replace" : "new";
    reimportFail("");
    reimportReady();
  }
  function reimportReady() {
    const replace = $("reimport-as").value === "replace";
    $("reimport-target").hidden = !replace;
    $("reimport-ok").disabled = workBusy || !reimport?.check.changed;
    $("reimport-ok").textContent = reimport?.check.changed ? (replace ? "대체" : "등록") : "바뀐 것이 없습니다";
  }
  function reimportFail(text) {
    const box = $("reimport-fail");
    box.hidden = !text;
    box.querySelector(".need-text").textContent = text;
  }
  $("reimport-as").onchange = reimportReady;
  function reimportShut() {
    $("reimport").hidden = true;
    reimport = null;
  }
  $("reimport-cancel").onclick = () => { if (!workBusy) reimportShut(); };
  $("reimport").addEventListener("keydown", (e) => { if (e.key === "Escape" && !workBusy) reimportShut(); });
  $("reimport-form").onsubmit = async (e) => {
    e.preventDefault();
    if (workBusy || !reimport || !reimport.check.changed) return;
    const how = $("reimport-as").value, target = $("reimport-target").value;
    if (how === "replace") {
      const label = reimport.check.replaceable.find((r) => r.name === target)?.label || target;
      const since = reimport.check.changedSince && target === reimport.check.name
        ? "내보낸 뒤 이 모션이 바뀌었습니다. 대체하면 그 사이의 수정이 사라집니다. " : "";
      if (!(await askYes("내 모션 대체", `${since}「${label}」을 대체합니다. 지금 모션은 휴지통으로 갑니다.`,
                         { ok: "대체", cancel: "취소" }))) return;
      if (workBusy || !reimport) return;
    }
    workBusy = true;
    $("reimport-ok").disabled = true;
    $("reimport-ok").textContent = "저장하는 중…";
    let got;
    try {
      got = await fetchJson("api/motion-reimport/save", workPost({ lottie: reimport.lottie, as: how,
                                                                    ...(how === "replace" ? { target } : {}) }));
    } catch (err) {
      workBusy = false;
      reimportFail(`저장하지 못했습니다: ${err.message}`);
      reimportReady();
      return;
    }
    workBusy = false;
    reimportShut();
    toast(`가져왔습니다: ${got.label}` + (got.trashId ? " (내 것은 휴지통)" : ""));
    try { await refreshManifest(); } catch { /* the list shows it next time */ }
    if (mode === "motion") renderMotion();
    if (got.deleteJob) pollJob(got.deleteJob.id);  // (the pieces of the motion replaced, deleted)
  };
