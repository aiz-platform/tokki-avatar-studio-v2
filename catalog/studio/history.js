// Avatar Studio (작업 내역: the works not saved yet, of 모션 만들기 (파츠 v1) and of the items' 움직임, opened again).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // ---------------------------------------------------------------- 작업 내역 ▾ (the 모션 tab's and the 아이템 tab's)
  // As the 파츠 v2 maker's 작업 내역 (tools/pose_rig_lab/page.html drawWorks): a button left of the list, its count, a list
  // under it of the works not saved yet, newest first; a row opens the work, its red bin deletes it (asked first). Here the
  // works are what the server keeps (build/motion_drafts, build/item_drafts: the newest 50 each), read anew each time the
  // tab or the list opens:
  // - 모션 (api/motion-drafts): a work a first draft and every draft gone on from it (studio_server.works_of); listed
  //   while its newest draft is not saved (no "savedAs"). It opens in the maker: its drafts in 이력 as v1…vN, the newest
  //   shown and played. The bin deletes the drafts after its newest saved one (all of them when none was saved).
  // - 아이템 (api/item-drafts): a work an item (one item = one work, whatever the openings); listed while its newest version
  //   is not a save. It opens the item editor (itemedit.js openItemEditor: its versions in 이력, the newest shown). The
  //   bin deletes the versions after its newest save. Its cell in the grid says 「작업 중」 (itemWorking).
  // The words (requests) are the designer's and the AI's: escaped
  let motionWorks = [];  // [{drafts (make order), tail: those not saved}]
  let itemWorks = [];    // [{item, slot, slotLabel, versions (make order), tail: those after the newest save}]
  const worksFailed = { motion: "", item: "" };  // why a list could not be read ("" when it was)
  let worksToken = 0;          // the lists asked last (an answer to an older ask is dropped)
  let worksOpening = false;    // a motion work being opened (its drafts asked)

  const WORKS = { motion: { button: "btn-motion-works", list: "motion-works-list" },
                  item: { button: "btn-item-works", list: "item-works-list" } };
  const WORKS_BIN = `<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.6 8.5h5.8l.6-8.5M6.8 7v4M9.2 7v4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  const WORKS_EMPTY = "만들던 작업이 없습니다";
  // (a server started before 작업 내역 has no delete: 404. It is started again to have one)
  const WORKS_RESTART = "스튜디오 서버가 이 기능보다 먼저 켜졌습니다. 스튜디오를 다시 켜 주세요(./studio.sh --open)";
  const worksWhy = (what, e) => (e?.status === 404 ? `${what}. ${WORKS_RESTART}` : `${what}: ${e?.message ?? e}`);

  const historyPad = (n) => String(n).padStart(2, "0");
  // a draft's time (seconds) in this Mac's time: {date: "YYYY-MM-DD", time: "HH:MM"}, "" each when it is none
  function historyWhen(seconds) {
    const d = new Date(Number(seconds) * 1000);
    if (!Number.isFinite(d.getTime())) return { date: "", time: "" };
    return { date: `${d.getFullYear()}-${historyPad(d.getMonth() + 1)}-${historyPad(d.getDate())}`,
             time: `${historyPad(d.getHours())}:${historyPad(d.getMinutes())}` };
  }
  // a draft left out of a work opened, as the toast says it: 「HH:MM 시안(요청 앞부분)」
  const HISTORY_MISSED_CHARS = 12;
  function historyMissed(d) {
    const request = typeof d.request === "string" ? d.request : "";
    const start = request.length > HISTORY_MISSED_CHARS ? request.slice(0, HISTORY_MISSED_CHARS) + "…" : request;
    return `${historyWhen(d.created).time} 시안${start ? `(${start})` : ""}`;
  }
  // how long ago (seconds) as the list says it: 방금, N분 전, N시간 전, else the day (12월 26일)
  function worksAgo(seconds, now = Date.now()) {
    const m = Math.floor((now - Number(seconds) * 1000) / 60000);
    if (!Number.isFinite(m)) return "";
    return m < 1 ? "방금" : m < 60 ? `${m}분 전` : m < 1440 ? `${Math.floor(m / 60)}시간 전`
      : new Date(Number(seconds) * 1000).toLocaleDateString("ko-KR", { month: "long", day: "numeric" });
  }
  // the ones after the newest that `saved` says is saved (all when none is)
  function unsavedTail(list, saved) {
    let k = -1;
    list.forEach((x, i) => { if (saved(x)) k = i; });
    return list.slice(k + 1);
  }
  const worksCreated = (d) => Number(d?.created) || 0;

  // the motion works to list of api/motion-drafts' answer: those whose newest draft is not saved, newest first (as listed)
  function motionWorksOf(got) {
    return (Array.isArray(got?.works) ? got.works : [])
      .filter((w) => Array.isArray(w?.drafts) && w.drafts.length && w.drafts.every((d) => typeof d?.id === "string"))
      .map((w) => ({ drafts: w.drafts, tail: unsavedTail(w.drafts, (d) => typeof d.savedAs === "string" && d.savedAs) }))
      .filter((w) => w.tail.length);
  }
  // the item works to list of api/item-drafts' answer: every version of an item together (its works joined, make order),
  // those whose newest is not a save, the newest first
  function itemWorksOf(got) {
    const by = new Map();
    for (const w of Array.isArray(got?.works) ? got.works : []) {
      for (const d of Array.isArray(w?.drafts) ? w.drafts : []) {
        if (typeof d?.id !== "string" || typeof d.item !== "string" || typeof d.slot !== "string") continue;
        const key = `${d.slot}/${d.item}`;
        if (!by.has(key)) by.set(key, { item: d.item, slot: d.slot, slotLabel: typeof d.slotLabel === "string" ? d.slotLabel : d.slot, versions: [] });
        by.get(key).versions.push(d);
      }
    }
    return [...by.values()].map((w) => {
      const versions = [...w.versions].sort((a, b) => worksCreated(a) - worksCreated(b) || String(a.id).localeCompare(String(b.id)));
      return { ...w, versions, tail: unsavedTail(versions, (d) => d.kind === "save") };
    }).filter((w) => w.tail.length)
      .sort((a, b) => worksCreated(b.versions.at(-1)) - worksCreated(a.versions.at(-1)));
  }
  // whether the item has a work not saved (its grid cell says 「작업 중」)
  const itemWorking = (slot, item) => itemWorks.some((w) => w.slot === slot && w.item === item);
  const itemWorksKey = () => itemWorks.map((w) => `${w.slot}/${w.item}`).join(" ");

  // both lists asked again (one that cannot be read leaves the other shown, and says why in its list); the grid drawn
  // anew when the items with a work changed (its 「작업 중」)
  async function loadWorks() {
    if (!SERVER) return;
    const token = ++worksToken;
    const [motions, items] = await Promise.allSettled([PARTS_ONLY === "v2" ? null : fetchJson("api/motion-drafts"), fetchJson("api/item-drafts")]);
    if (token !== worksToken) return;
    const was = itemWorksKey();
    motionWorks = motions.status === "fulfilled" ? motionWorksOf(motions.value) : [];
    itemWorks = items.status === "fulfilled" ? itemWorksOf(items.value) : [];
    worksFailed.motion = motions.status === "rejected" ? worksWhy("작업 내역을 불러오지 못했습니다", motions.reason) : "";
    worksFailed.item = items.status === "rejected" ? worksWhy("작업 내역을 불러오지 못했습니다", items.reason) : "";
    drawWorks("motion");
    drawWorks("item");
    if (mode === "edit" && itemWorksKey() !== was) renderEdit();
  }

  function motionWorkRow(w, i) {
    const first = w.drafts[0], last = w.drafts[w.drafts.length - 1];
    const base = first.base ? (typeof first.baseLabel === "string" && first.baseLabel ? first.baseLabel : first.base) : "";
    const title = first.request || base || "요청 없음";
    return `<div class="work" role="menuitem" tabindex="0" data-open="${i}"><span class="wt"><b>${esc(title)}</b>` +
      `<span class="wk">${base ? esc(base) : "새 모션"}</span></span>` +
      `<span class="ws">시안 ${w.tail.length}개 · ${esc(worksAgo(last.created))}</span>` +
      `<button type="button" class="trash" data-trash="${i}" aria-label="${esc(title)} 작업 삭제" title="작업 삭제">${WORKS_BIN}</button></div>`;
  }
  function itemWorkRow(w, i) {
    const name = itemLabel(w.item), last = w.versions[w.versions.length - 1];
    return `<div class="work" role="menuitem" tabindex="0" data-open="${i}"><span class="wt"><span class="slot">${esc(w.slotLabel)} · </span>` +
      `<b>${esc(name)}</b><span class="wk">${itemMotionText(w.slot, w.item) ? "편집" : "새 움직임"}</span></span>` +
      `<span class="ws">시안 ${w.tail.length}개 · ${esc(worksAgo(last.created))}</span>` +
      `<button type="button" class="trash" data-trash="${i}" aria-label="${esc(w.slotLabel)} ${esc(name)} 작업 삭제" title="작업 삭제">${WORKS_BIN}</button></div>`;
  }
  // the button (its count) and, while open, the list: the rows, or why there are none
  function drawWorks(kind) {
    const rows = kind === "motion" ? motionWorks : itemWorks, button = $(WORKS[kind].button), list = $(WORKS[kind].list);
    button.innerHTML = `작업 내역${rows.length ? ` <span class="count">${rows.length}</span>` : ""}`;
    button.title = rows.length ? `만들던 ${kind === "motion" ? "모션" : "아이템 움직임"} 작업을 엽니다` : WORKS_EMPTY;
    if (list.hidden) return;
    const failed = worksFailed[kind];
    list.innerHTML = rows.length ? rows.map((w, i) => (kind === "motion" ? motionWorkRow(w, i) : itemWorkRow(w, i))).join("")
      : `<p class="works-empty">${esc(failed || WORKS_EMPTY)}</p>`;
  }
  function showWorks(kind, open) {
    $(WORKS[kind].list).hidden = !open;
    $(WORKS[kind].button).setAttribute("aria-expanded", String(open));
    if (open) { drawWorks(kind); loadWorks(); }
  }
  // a press in a list: a red bin deletes that work (asked first), elsewhere on a row opens it
  function worksAct(kind, el) {
    if (!el) return;
    if (el.dataset.trash !== undefined) return trashWork(kind, Number(el.dataset.trash));
    if (el.dataset.open !== undefined) return openWork(kind, Number(el.dataset.open));
  }
  for (const kind of Object.keys(WORKS)) {
    $(WORKS[kind].button).onclick = () => showWorks(kind, $(WORKS[kind].list).hidden);
    $(WORKS[kind].list).onclick = (e) => worksAct(kind, e.target?.closest?.("[data-trash], [data-open]"));
    $(WORKS[kind].list).onkeydown = (e) => {
      if ((e.key !== "Enter" && e.key !== " ") || e.target?.dataset?.open === undefined) return;
      e.preventDefault?.();
      worksAct(kind, e.target);
    };
  }
  // (a press outside a list, or Escape, closes it; by the press's path: the button's count is drawn anew under it)
  document.addEventListener("click", (e) => {
    for (const kind of Object.keys(WORKS)) {
      if (!$(WORKS[kind].list).hidden && !e.composedPath().some((x) => x.classList?.contains("works"))) showWorks(kind, false);
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    for (const kind of Object.keys(WORKS)) if (!$(WORKS[kind].list).hidden) { showWorks(kind, false); $(WORKS[kind].button).focus(); }
  });

  function openWork(kind, i) {
    const work = (kind === "motion" ? motionWorks : itemWorks)[i];
    if (!work) return;
    showWorks(kind, false);
    if (kind === "item") return openItemEditor(work.item, { latest: true });  // (itemedit.js: its versions in 이력)
    return openMotionWork(work);
  }

  // the red bin: asked first, then the drafts not saved deleted on the server (studio_server.delete_drafts) and the lists
  // read again; a draft the maker's 이력 holds goes from it too (it could not be played any more)
  async function trashWork(kind, i) {
    const work = (kind === "motion" ? motionWorks : itemWorks)[i];
    if (!work) return;
    const title = kind === "motion" ? (work.drafts[0].request || "요청 없음") : `${work.slotLabel} · ${itemLabel(work.item)}`;
    const kept = kind === "motion" ? "저장한 모션" : "저장된 움직임";
    if (!confirm(`「${title}」 작업을 삭제할까요?\n저장하지 않은 시안 ${work.tail.length}개가 지워지며 되돌릴 수 없습니다.\n(${kept}은 지워지지 않습니다)`)) return;
    const ids = work.tail.map((d) => d.id);
    try {
      await fetchJson(kind === "motion" ? "api/motion-drafts/delete" : "api/item-drafts/delete",
                      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ids }) });
    } catch (e) {
      toast(worksWhy("작업을 삭제하지 못했습니다", e));
      return;
    }
    if (kind === "motion" && createDrafts.some((d) => ids.includes(d.draftId))) {
      const left = createDrafts.filter((d) => !ids.includes(d.draftId));
      createDrafts.splice(0, createDrafts.length, ...left);
      if (!left.some((d) => d.v === createShown)) createShown = 0;
      if (createContinuing && ids.includes(createContinuing.draftId)) clearContinuing();  // (the server would refuse to go on from it)
    }
    toast(`「${title}」 작업을 삭제했습니다`);
    await loadWorks();
  }

  // a motion work opened in the maker: its drafts asked again (all at once), those read put in 이력 as v1…vN in make order
  // (a draft that can no longer be read left out, and said), its `from` kept as the draft's id (the row's 「vK에서」 finds
  // it by that); the newest shown and played. Asked first only when 이력 holds a draft of another work (they are in the
  // list, to open again). A make going on meanwhile lands after them
  async function openMotionWork(work) {
    if (worksOpening) return;
    const ids = work.drafts.map((d) => d.id);
    if (createDrafts.some((d) => !ids.includes(d.draftId)) &&
        !confirm("지금 이력의 시안은 작업 내역에서 다시 열 수 있습니다. 이 작업을 열까요?")) return;
    worksOpening = true;
    let got;
    try {
      got = await Promise.allSettled(ids.map((id) => fetchJson(`api/motion-drafts/${encodeURIComponent(id)}`)));
    } finally {
      worksOpening = false;
    }
    if (mode !== "motion") return;  // (another tab opened meanwhile: the designer is not taken away from it)
    const read = [], missed = [];
    got.forEach((r, k) => {
      if (r.status === "fulfilled" && r.value && r.value.draftId === ids[k]) read.push(r.value);
      else missed.push(work.drafts[k]);
    });
    if (!read.length) {
      toast(`이 작업의 시안을 읽지 못했습니다${got[0]?.reason?.message ? `: ${got[0].reason.message}` : ""}`);
      return;
    }
    // (said by its time and the start of its request: its number in the list is not the one it would have had in 이력)
    if (missed.length) toast(`${missed.map(historyMissed).join(", ")}은 더 읽을 수 없어 뺐습니다`);
    const entries = read.map((result, k) => ({
      ...result, v: k + 1, request: typeof result.request === "string" ? result.request : "", images: 0,
      savedAs: typeof result.savedAs === "string" ? result.savedAs : null }));
    const shown = entries[entries.length - 1];
    // the maker as a draft picked in 이력: no card, nothing going on from, the boxes the draft's
    closePlan();
    clearContinuing(false);
    createDrafts.splice(0, createDrafts.length, ...entries);
    createShown = shown.v;
    setMode("create");  // (as the '+' card: the maker drawn, the draft shown played)
    setCreateBase(shown.base);
    const mark = typeof shown.mark === "string" ? shown.mark : "";
    setCreateMark(mark);
    if (mark && !createMarks) createMarkWanted = mark;  // (the marks not had yet: picked when they come)
    $("create-style").value = CREATE_STYLES.has(shown.style) ? shown.style : "reuse";
    renderCreateScope();
    renderCreateHistory();
  }
