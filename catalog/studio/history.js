// Avatar Studio (작업 내역: the works not saved yet of the items' 움직임, opened again).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // ---------------------------------------------------------------- 작업 내역 ▾ (the 아이템 tab's)
  // As the motion maker's 작업 내역 (tools/pose_rig_lab/page.html drawWorks): a button left of the list, its count, a list
  // under it of the works not saved yet, newest first; a row opens the work, its red bin deletes it (asked first). The
  // works are what the server keeps (build/item_drafts: the newest 50), read anew each time the tab or the list opens:
  // a work an item (one item = one work, whatever the openings), listed while its newest version is not a save. It opens
  // the item editor (itemedit.js openItemEditor: its versions in 이력, the newest shown). The bin deletes the versions
  // after its newest save. The words (requests) are the designer's and the AI's: escaped
  let itemWorks = [];          // [{item, slot, slotLabel, versions (make order), tail: those after the newest save}]
  let worksFailed = "";        // why the list could not be read ("" when it was)
  let worksToken = 0;          // the list asked last (an answer to an older ask is dropped)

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
  // a version left out of a work opened (itemedit.js), as the toast says it: 「HH:MM 시안(요청 앞부분)」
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

  // the list asked again; the grid drawn anew when the items with a work changed (its 「작업 중」)
  async function loadWorks() {
    if (!SERVER) return;
    const token = ++worksToken, was = itemWorksKey();
    let got = null, failed = "";
    try { got = await fetchJson("api/item-drafts"); } catch (e) { failed = worksWhy("작업 내역을 불러오지 못했습니다", e); }
    if (token !== worksToken) return;
    itemWorks = itemWorksOf(got);
    worksFailed = failed;
    drawWorks();
    if (mode === "edit" && itemWorksKey() !== was) renderEdit();
  }

  function itemWorkRow(w, i) {
    const name = itemLabel(w.item), last = w.versions[w.versions.length - 1];
    return `<div class="work" role="menuitem" tabindex="0" data-open="${i}"><span class="wt"><span class="slot">${esc(w.slotLabel)} · </span>` +
      `<b>${esc(name)}</b><span class="wk">${itemMotionText(w.slot, w.item) ? "편집" : "새 움직임"}</span></span>` +
      `<span class="ws">시안 ${w.tail.length}개 · ${esc(worksAgo(last.created))}</span>` +
      `<button type="button" class="trash" data-trash="${i}" aria-label="${esc(w.slotLabel)} ${esc(name)} 작업 삭제" title="작업 삭제">${WORKS_BIN}</button></div>`;
  }
  // the button (its count) and, while open, the list: the rows, or why there are none
  function drawWorks() {
    const button = $("btn-item-works"), list = $("item-works-list");
    button.innerHTML = `작업 내역${itemWorks.length ? ` <span class="count">${itemWorks.length}</span>` : ""}`;
    button.title = itemWorks.length ? "만들던 아이템 움직임 작업을 엽니다" : WORKS_EMPTY;
    if (list.hidden) return;
    list.innerHTML = itemWorks.length ? itemWorks.map(itemWorkRow).join("") : `<p class="works-empty">${esc(worksFailed || WORKS_EMPTY)}</p>`;
  }
  function showWorks(open) {
    $("item-works-list").hidden = !open;
    $("btn-item-works").setAttribute("aria-expanded", String(open));
    if (open) { drawWorks(); loadWorks(); }
  }
  // a press in the list: a red bin deletes that work (asked first), elsewhere on a row opens it
  function worksAct(el) {
    if (!el) return;
    if (el.dataset.trash !== undefined) return trashWork(itemWorks[Number(el.dataset.trash)]);
    const work = itemWorks[Number(el.dataset.open)];
    if (!work) return;
    showWorks(false);
    return openItemEditor(work.item, { latest: true });  // (itemedit.js: its versions in 이력)
  }
  $("btn-item-works").onclick = () => showWorks($("item-works-list").hidden);
  $("item-works-list").onclick = (e) => worksAct(e.target?.closest?.("[data-trash], [data-open]"));
  $("item-works-list").onkeydown = (e) => {
    if ((e.key !== "Enter" && e.key !== " ") || e.target?.dataset?.open === undefined) return;
    e.preventDefault?.();
    worksAct(e.target);
  };
  // (a press outside the list, or Escape, closes it; by the press's path: the button's count is drawn anew under it)
  document.addEventListener("click", (e) => {
    if (!$("item-works-list").hidden && !e.composedPath().some((x) => x.classList?.contains("works"))) showWorks(false);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("item-works-list").hidden) { showWorks(false); $("btn-item-works").focus(); }
  });

  // the red bin: asked first, then the versions not saved deleted on the server (studio_server.delete_drafts), the list read again
  async function trashWork(work) {
    if (!work) return;
    const title = `${work.slotLabel} · ${itemLabel(work.item)}`;
    if (!confirm(`「${title}」 작업을 삭제할까요?\n저장하지 않은 시안 ${work.tail.length}개가 지워지며 되돌릴 수 없습니다.\n(저장된 움직임은 지워지지 않습니다)`)) return;
    try {
      await fetchJson("api/item-drafts/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ids: work.tail.map((d) => d.id) }) });
    } catch (e) {
      toast(worksWhy("작업을 삭제하지 못했습니다", e));
      return;
    }
    toast(`「${title}」 작업을 삭제했습니다`);
    await loadWorks();
  }
