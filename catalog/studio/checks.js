// Avatar Studio (the 점검 tab; the 모션 page has a check of its own: pose_rig_lab/motion_check.js).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // ---------------------------------------------------------------- 점검 tab: every check at once
  // (tools/check_all.py as a job, POST api/check-runs): the motions, the outfits' outlines and joins in the poses; each run
  // kept, its issues new or not against the last, dismissible
  // (as the 점검 항목 list says them; the logs and docs/check-checklist.md keep check_all.py's names)
  const CHECK_GROUPS = { move: "모션 움직임", outline: "옷 외곽선", combo: "옷 사이 틈", same: "레퍼런스와 비교", diff: "모션 전후 비교" };
  const CHECK_ORDER = Object.keys(CHECK_GROUPS);  // (as the rows)
  const ALL_KINDS = { pop: "깜빡임", jump: "급변", rest: "시작·끝 자세", speed: "관절이 튐", swap: "앞뒤가 튐", hand: "숨은 손이 보임", foot: "발이 들뜸", ankle: "발목 길이가 바뀜", shape: "모양이 튐", clasp: "두 손이 겹침", hat: "손이 모자 뒤로 감", fxmany: "효과를 앱에서 못 그림", fxhid: "효과가 안 보임", hat_wide: "모자가 기준보다 넓음", hat_low: "모자가 팔꿈치를 가림", kink: "꺾임", step: "턱", gap: "틈", speck: "조각", facet: "각진 곡선", apart: "끊김", seam: "맨살 선", inner: "안쪽 꺾임", lost: "무늬 빠짐", added: "없던 띠", skin: "피부 비침", legslit: "맨다리 틈", waist_gap: "허리 틈", shoe_gap: "신발 틈", top_out: "상의 조각", bottom_out: "하의 조각", shoe_out: "신발 조각", skin_out: "살 조각", belly_out: "배 위 하의", arm_out: "팔 비침", side_step: "옆선 턱", changed: "기준과 다름", nobase: "기준 없음", redrawn: "전과 다름" };
  const FOLD_SHOWN = 20;  // an outfit's cards at first and with each 더 보기; more than this in all: every outfit starts folded
  let checkFolds = { run: null };  // {run, <outfit>: {open, shown}}: as left, until another run is shown
  // 보기: what of a run to show (an issue's level: check_all.level_of). What is new may be small: shown all the same
  const LEVELS = { fix: "꼭 고칠 것", look: "눈으로 볼 것", small: "작은 것", base: "기준 그림 없음" };
  const SHOWS = { open: ["볼 것", (i) => i.level === "fix" || i.level === "look"], new: ["새로 생긴 것", (i) => i.new && i.level !== "base"],
                  ...Object.fromEntries(Object.entries(LEVELS).map(([k, text]) => [k, [text, (i) => i.level === k]])) };
  // an outline's findings as the eye sees them (the measure after: check_all.outline_message)
  const PLAIN = { kink: "옷 가장자리가 꺾여 보임", step: "가장자리에 작은 턱이나 혹이 보임", facet: "둥글어야 할 곳이 각져 보임", gap: "조각 사이로 배경이 보임",
                  speck: "떨어져 나온 작은 조각이 보임", apart: "몸에서 떨어져 보임", seam: "맨살에 없어야 할 선이 보임", inner: "옷 안쪽 선이 꺾여 보임",
                  lost: "무늬가 줄어듦", added: "원본에 없는 가는 띠가 보임", skin: "옷 가장자리로 피부가 비침", legslit: "맨다리에 가는 틈이 보임" };
  const sideOf = (it) => (!it.at ? "" : it.at[0] < 97 ? "화면 왼쪽 · " : it.at[0] > 103 ? "화면 오른쪽 · " : "가운데 · ");
  // 열기 · 메모로 남기기: a motion's stopped at its frame with the outfit on (work.js), a pose's with the place circled (drafts.js)
  const WEARS = ["top", "bottom", "setup", "spitem", "shoes", "socks"];
  function openIssue(it, memo = false) {
    const items = (issueOne(it) ? [it.target] : it.items || []).filter((i) => WEARS.includes(i.split("/")[0])), says = `[${ALL_KINDS[it.kind] || it.kind}] ${it.message}`.slice(0, 200);
    if (it.mode === "move") return openMotionMemo({ target: it.motion, place: it.frame, worn: items, says: memo ? says : "" });
    openDraft(items[0].split("/")[1], null, "poses", { pose: it.pose, with: items[1] || "", at: it.at ? [it.at] : [], says: [says], memo });
  }
  const ALSO_SHOWN = 12;  // (a combination's: hundreds)
  let checkRuns = [], checkRun = null, checkFilter = { group: null, show: "open", slots: new Set(), items: new Set() };
  const checkSize = (r) => (r.quick ? "빠른 점검" : r.types ? "대표 점검" : r.changed ? "바뀐 것만 점검" : "전체 점검");
  const checkKnown = (g) => g in CHECK_GROUPS;  // (a run kept from before may hold parts v1's groups: left out)
  if (window.AVATAR_APP) $("check-size").querySelector('[value="changed"]').remove();  // (it needs Node)
  if (window.AVATAR_APP) document.querySelector('.check-group[value="diff"]').closest("label").remove();  // (... and git)
  function showCheckRows() {
    const all = [...document.querySelectorAll(".check-group")], on = all.filter((b) => b.checked).length, diff = all.find((b) => b.value === "diff");
    // (모션 전후 비교 tells what changed, no fault: not one of 전체)
    const usual = all.filter((b) => b !== diff), whole = usual.every((b) => b.checked);
    $("btn-check-menu").textContent = `점검 항목 ${whole ? `전체${diff?.checked ? " + 전후 비교" : ""}` : on ? `${on}개` : "없음"}`;
    $("check-before").hidden = !diff?.checked;
    if (diff?.checked && !$("check-before").options.length) listCommits();
  }
  const shortDay = (t) => new Date(t * 1000).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
  async function listCommits() {  // what 모션 전후 비교 can compare with
    try {
      const list = await fetchJson("api/page-commits");
      $("check-before").innerHTML = list.map((c, i) => `<option value="${esc(c.id)}">${i ? "" : "마지막 커밋 · "}${esc(shortDay(c.at))} · ${esc(c.title.slice(0, 60))}</option>`).join("");
    } catch (e) { noteBox("check-fail", "비교할 커밋을 읽지 못했습니다: " + e.message); }
  }
  function checkMenuShow(open) {
    $("check-list").hidden = !open;
    $("btn-check-menu").setAttribute("aria-expanded", String(open));
  }
  $("btn-check-menu").onclick = () => checkMenuShow($("check-list").hidden);
  $("check-list").onchange = showCheckRows;
  document.addEventListener("click", (e) => { if (!$("check-menu").contains(e.target)) checkMenuShow(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") checkMenuShow(false); });
  async function renderCheckTab(pick = checkRun?.id) {  // (the one shown stays till the one picked is read)
    showCheckRows();
    $("check-offline").hidden = SERVER;
    if (!SERVER) return;
    followGoingCheck();
    try { checkRuns = await fetchJson("api/check-runs"); } catch (e) { noteBox("check-fail", "점검 기록을 받지 못했습니다: " + e.message); return; }
    // the latest run (the one going, while a check runs), or the one picked in 기록
    const id = checkRuns.some((r) => r.id === pick) ? pick : checkRuns[0]?.id;
    checkRun = id ? await fetchJson(`api/check-runs/${encodeURIComponent(id)}`) : null;
    renderCheckRuns();
    renderCheckIssues();
  }
  // 기록: every run and every kept one, newest first (a kept one by its name), and the one shown: kept or not
  function renderCheckRuns() {
    const when = (t) => new Date(t * 1000).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
    const pick = $("check-run");
    pick.replaceChildren(...checkRuns.map((r) => {
      const shown = Object.keys(r.groups || {}).filter(checkKnown), groups = shown.map((g) => r.groups[g]);
      const n = groups.reduce((a, g) => a + (g.issues || 0), 0), fresh = groups.reduce((a, g) => a + (g.new || 0), 0);
      const text = [r.kept ? `★ ${r.kept.name || "보관"}` : "", when(r.started), checkSize(r),
        shown.sort((a, b) => CHECK_ORDER.indexOf(a) - CHECK_ORDER.indexOf(b)).map((g) => CHECK_GROUPS[g]).join("·") || "지금 점검 항목 없음", `문제 ${n}${fresh ? ` (새 ${fresh})` : ""}`,
        r.running ? "점검 중" : r.finished ? "" : "중단됨"].filter(Boolean).join(" · ");
      return new Option(text, r.id, false, r.id === checkRun?.id);
    }));
    pick.disabled = !checkRuns.length;
    const btn = $("btn-check-keep");
    btn.disabled = !checkRun || checkRuns.find((r) => r.id === checkRun.id)?.running;
    btn.textContent = checkRun?.kept ? "보관 해제" : "보관";
    $("btn-check-unkeep-all").disabled = !checkRuns.some((r) => r.kept);
  }
  $("btn-check-unkeep-all").onclick = async () => {
    const n = checkRuns.filter((r) => r.kept).length;
    if (!n || !confirm(`보관한 기록 ${n}개를 모두 지웁니다. 되돌릴 수 없습니다.`)) return;
    try {
      await fetchJson("api/check-kept", { method: "DELETE" });
      toast("보관한 기록을 모두 지웠습니다");
      await renderCheckTab();
    } catch (e) { toast("지우지 못했습니다: " + e.message); }
  };
  $("check-run").onchange = () => renderCheckTab($("check-run").value);
  $("btn-check-keep").onclick = async () => {
    const run = checkRun;
    if (!run) return;
    let name = "";
    if (run.kept) {
      if (!confirm(`보관한 기록${run.kept.name ? ` 「${run.kept.name}」` : ""}을 지웁니다.`)) return;
    } else {
      // offered: when the run was made, to the second, what it checked and how many problems it found
      const d = new Date(run.started * 1000), two = (n) => String(n).padStart(2, "0");
      const open = (run.issues || []).filter((i) => !i.ignored && i.level !== "base").length;
      const offered = `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}_${two(d.getHours())}-${two(d.getMinutes())}-${two(d.getSeconds())}` +
        `_${checkSize(run).replaceAll(" ", "")}_문제${open}`;
      name = await askText("보관할 이름", offered);
      if (name === null) return;  // (cancelled)
    }
    try {
      await fetchJson(`api/check-runs/${encodeURIComponent(run.id)}/keep`, run.kept ? { method: "DELETE" } :
        { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
      toast(run.kept ? "보관을 해제했습니다" : "보관했습니다");
      await renderCheckTab();
    } catch (e) { toast((run.kept ? "해제하지 못했습니다: " : "보관하지 못했습니다: ") + e.message); }
  };
  // the items an issue is about ([slot, item]): one item (the target), or a combination's
  const issueOne = (it) => ["move", "outline", "same", "diff"].includes(it.group) && it.target.includes("/");
  const issueParts = (it) => (issueOne(it) ? [it.target.split("/")] : (it.items || []).map((i) => i.split("/")));
  // 부위 · 의상 (multi): an issue shows when one of its items is of a part picked (none picked: any) and is one of the
  // outfits picked (none picked: any). Each chip counts the issues it would show among those shown otherwise
  function partFilter(list, { slots = checkFilter.slots, items = checkFilter.items } = {}) {
    return list.filter((it) => {
      const parts = issueParts(it);
      return (!slots.size || parts.some(([s]) => slots.has(s))) && (!items.size || parts.some(([s, i]) => items.has(`${s}/${i}`)));
    });
  }
  function renderPartFilter(base) {
    const toggle = (set, k) => { if (set.has(k)) set.delete(k); else set.add(k); renderCheckIssues(); };
    const count = (list, f) => list.filter(f).length;
    const slotsSeen = new Map();
    for (const it of base) for (const [s] of issueParts(it)) slotsSeen.set(s, (slotsSeen.get(s) || 0));
    for (const s of checkFilter.slots) if (!slotsSeen.has(s)) slotsSeen.set(s, 0);
    const bySlot = partFilter(base, { slots: new Set() });  // (the outfits picked held: what each part would show)
    const slotKeys = [...slotsSeen.keys()].sort((a, b) => Object.keys(slots).indexOf(a) - Object.keys(slots).indexOf(b));
    const chip = (text, on, n, click) => { const b = button("", on, click); b.innerHTML = `${esc(text)} <span class="n">${n}</span>`; return b; };
    $("check-parts").replaceChildren(
      button("전체", !checkFilter.slots.size, () => { checkFilter.slots.clear(); renderCheckIssues(); }),
      ...slotKeys.map((s) => chip(slotLabel(s) || s, checkFilter.slots.has(s), count(bySlot, (it) => issueParts(it).some(([q]) => q === s)),
        () => toggle(checkFilter.slots, s))));
    // 의상: the items of the parts picked (all, none picked) that the issues shown name, and those picked
    const byItem = partFilter(base, { items: new Set() }), seen = new Map();
    for (const it of byItem) for (const [s, i] of issueParts(it))
      if (!checkFilter.slots.size || checkFilter.slots.has(s)) seen.set(`${s}/${i}`, (seen.get(`${s}/${i}`) || 0) + 1);
    for (const k of checkFilter.items) if (!seen.has(k)) seen.set(k, 0);
    const order = Object.keys(slots), keys = [...seen.keys()].sort((a, b) => {
      const [sa, ia] = a.split("/"), [sb, ib] = b.split("/");
      return order.indexOf(sa) - order.indexOf(sb) || ia.localeCompare(ib);
    });
    $("check-outfits").replaceChildren(
      button("전체", !checkFilter.items.size, () => { checkFilter.items.clear(); renderCheckIssues(); }),
      ...keys.map((k) => { const [s, i] = k.split("/"), b = chip(itemLabel(i), checkFilter.items.has(k), seen.get(k), () => toggle(checkFilter.items, k));
        b.title = itemName(s, i); return b; }));
    $("check-outfits-line").hidden = !keys.length;
  }
  function renderCheckIssues() {
    const run = checkRun, issues = (run?.issues || []).filter((i) => checkKnown(i.group));
    const open = issues.filter((i) => !i.ignored), inGroup = (i) => !checkFilter.group || i.group === checkFilter.group;
    const ofShow = (k) => (k === "ignored" ? issues.filter((i) => i.ignored) : open.filter(SHOWS[k][1])).filter(inGroup);
    $("check-filter").replaceChildren(...[...Object.keys(SHOWS), "ignored"].filter((k) => k !== "base" || checkFilter.show === k || ofShow(k).length).map((k) => {
      const n = ofShow(k).length, b = button("", checkFilter.show === k, () => { checkFilter.show = k; renderCheckIssues(); });
      b.dataset.show = k; b.innerHTML = `${SHOWS[k]?.[0] || "숨긴 것"} <span class="n${n && (k === "new" || k === "fix") ? " bad" : ""}">${n}</span>`;
      return b;
    }));
    // 확인된 그림: every open one's pictures kept as right at once
    const toKeep = issues.filter((i) => i.group === "same" && !i.ignored);
    $("btn-check-base-all").hidden = !run?.finished || !toKeep.length || (checkFilter.group !== "same" && checkFilter.show !== "base");
    $("btn-check-base-all").onclick = async () => {
      if (confirm(`v2 옷 ${toKeep.length}벌의 지금 그림을 모두 기준으로 저장합니다. 전에 저장한 기준은 바뀝니다.`)) saveBase(run, null);
    };
    if (!run) { $("check-sum").innerHTML = ""; $("check-issues").innerHTML = ""; $("check-parts").innerHTML = ""; $("check-outfits").innerHTML = ""; return; }
    $("check-sum").replaceChildren(
      button(`전체`, !checkFilter.group, () => { checkFilter.group = null; renderCheckIssues(); }),
      ...Object.entries(run.groups).filter(([g]) => checkKnown(g)).sort(([a], [b]) => CHECK_ORDER.indexOf(a) - CHECK_ORDER.indexOf(b)).map(([g, info]) => {
        const mine = open.filter((i) => i.group === g), n = mine.filter(SHOWS.open[1]).length, fresh = mine.filter(SHOWS.new[1]).length;
        const b = button("", checkFilter.group === g, () => { checkFilter.group = g; renderCheckIssues(); });
        b.classList.toggle("bad", n > 0);
        b.innerHTML = `${CHECK_GROUPS[g]} <span class="note" style="margin:0">${info.checked}개 점검</span><span class="n">${n ? `⚠ ${n}` : "✓"}</span>` +
          (fresh ? ` <span class="note" style="margin:0;color:var(--danger)">새 ${fresh}</span>` : "");
        return b;
      }),
      ...(run.failed?.length ? [Object.assign(document.createElement("span"), { className: "note",
        textContent: `실패 ${run.failed.length}개: ${run.failed.slice(0, 3).map((f) => f.target).join(", ")}${run.failed.length > 3 ? " …" : ""}` })] : []));
    // the worst first: how much it matters, then how big; one hidden before last (faded: docs/check-checklist.md)
    const rank = (i) => (i.hiddenBefore ? 4 : Object.keys(LEVELS).indexOf(i.level));
    const worst = (a, b) => rank(a) - rank(b) || b.size - a.size;
    const base = ofShow(checkFilter.show);
    renderPartFilter(base);
    const shown = partFilter(base).sort(worst);
    const day = (t) => new Date(t * 1000).toLocaleDateString("ko-KR", { month: "numeric", day: "numeric" });
    if (checkFolds.run !== run.id) checkFolds = { run: run.id };
    const few = (all, name) => `${all.slice(0, 5).map(name).join(", ")}${all.length > 5 ? ` 외 ${all.length - 5}개` : ""}`;
    const card = (it) => {
      const one = issueOne(it), inMotion = it.mode === "move" && it.group === "outline";
      const where = it.mode === "move" ? `${it.label} · ${it.frame}프레임${it.kind.startsWith("hat_") || inMotion ? "" : it.group === "diff" ? (it.image ? " (왼쪽이 고치기 전, 오른쪽이 지금)" : "") : " (왼쪽이 바로 앞 프레임)"}${it.times > 1 ? ` · 이 모션의 ${it.times}프레임에서` : ""}` : it.mode === "pose" ? `리깅 테스트 · ${poseLabel(it.pose)} 포즈` : it.label || "";
      const named = (i) => (one ? itemName(...i.target.split("/")) : i.items ? i.items.map((x) => itemName(...x.split("/"))).join(" · ") : i.target);
      // (the outline's: one outfit at the same place in other poses, or in other motions)
      const alsoName = (a) => (inMotion ? `${a.label} ${a.frame}프레임` : it.mode === "pose" && !it.items ? `${poseLabel(a.pose)} 포즈` : named(a));
      // the same problem on other targets (check_all.fold): listed under the one shown
      const also = it.also?.length ? `<div class="where also">같은 문제: ${it.also.slice(0, ALSO_SHOWN).map((a) =>
        `<span title="${esc(a.message)}">${esc(alsoName(a))}</span>`).join(", ")}${it.also.length > ALSO_SHOWN ? ` 외 ${it.also.length - ALSO_SHOWN}곳` : ""}</div>` : "";
      return `<div class="check-issue${it.ignored || it.hiddenBefore ? " ignored" : ""}" data-id="${esc(it.id)}">` +
        `<div class="what"><div class="tags">` +
        (it.fixedBefore ? `<span class="new" title="${esc(`${it.fixedBefore.date} 고침: ${it.fixedBefore.fix}`)}">전에 고친 문제가 다시 생김</span>` : "") +
        (it.hiddenBefore ? `<span class="was">이전에 숨김 · ${esc(day(it.hiddenBefore.at))}${it.hiddenBefore.note ? ` · ${esc(it.hiddenBefore.note)}` : ""}</span>` : "") +
        `${it.new ? `<span class="new">새로 생김</span>` : ""}<span>${esc(CHECK_GROUPS[it.group])}</span>` +
        `<span${it.level === "fix" ? ` class="new"` : ""}>${LEVELS[it.level]}</span>` +
        `<span>${esc(ALL_KINDS[it.kind] || it.kind)}</span>${it.also?.length ? `<span>같은 문제 ${it.also.length + 1}곳</span>` : ""}</div>` +
        `<div><b>${esc(PLAIN[it.kind] && it.group === "outline" ? sideOf(it) + PLAIN[it.kind] : it.message)}</b></div><div class="where">${esc(where)}</div>` +
        (PLAIN[it.kind] && it.group === "outline" ? `<div class="where measure">${esc(it.message)}</div>` : "") + also +
        (it.changed ? `<div class="where also">달라진 옷: ${esc(few(it.changed, (i) => itemName(...i.split("/"))))}</div>` : "") +
        `<div class="acts">${it.mode ? `<button type="button" class="open">열기</button><button type="button" class="memo">메모로 남기기</button>` : ""}` +
        (it.group === "diff" ? "" : it.group !== "same" ? `<button type="button" class="dismiss">${it.ignored ? "다시 보이기" : "문제 아님 (숨기기)"}</button>` :
          it.approved ? `<span class="note" style="margin:0">기준으로 저장함</span>` : run.finished ? `<button type="button" class="keep-base">기준으로 저장</button>` : "") + `</div></div>` +
        (it.image ? `<a class="shot" href="check-runs/${esc(run.id)}/${esc(it.image)}" target="_blank" title="크게 보기">` +
          `<img src="check-runs/${esc(run.id)}/${esc(it.image)}" alt="" loading="lazy"></a>` : "") + `</div>`;
    };
    // an outfit (or those of a combination) a line, the one with the worst first; its cards made as it is opened
    const byOutfit = [...Map.groupBy(shown, (it) => issueParts(it).map((p) => p.join("/")).join(" ") || it.target)];
    const line = ([key, list]) => {
      const parts = issueParts(list[0]), first = list[0], fold = checkFolds[key] ||= { shown: FOLD_SHOWN }, unfolded = fold.open ?? shown.length <= FOLD_SHOWN;  // (till it is pressed: open where few are shown)
      const thumbs = parts.map(([s, i]) => (THUMBS[`${s}/${i}`] ? `<img src="${esc(THUMBS[`${s}/${i}`])}" alt="" loading="lazy">` : "")).join("");
      const counts = Object.entries(LEVELS).map(([k, text]) => [k, text, list.filter((i) => i.level === k).length]).filter(([, , n]) => n);
      const left = list.length - fold.shown;
      return `<details class="check-fold" data-key="${esc(key)}"${unfolded ? " open" : ""}><summary><span class="part${parts.length > 1 ? " combo" : ""}">${thumbs}</span>` +
        `<span class="who"><b>${esc(parts.map(([s, i]) => itemName(s, i)).join(" · ") || first.target)}</b><span class="where">${esc(first.group === "outline" ? PLAIN[first.kind] || first.message : first.message)}${list.length > 1 ? ` 외 ${list.length - 1}개` : ""}</span></span>` +
        `<span class="tags">${list.some((i) => i.new) ? `<span class="new">새로 생김</span>` : ""}${counts.map(([k, text, n]) => `<span${k === "fix" ? ` class="new"` : ""}>${text} ${n}</span>`).join("")}</span></summary>` +
        `<div>${unfolded ? list.slice(0, fold.shown).map(card).join("") + (left > 0 ? `<button type="button" class="more">더 보기 (남은 ${left}개)</button>` : "") : ""}</div></details>`;
    };
    // 바뀐 것만 점검: what it looked at
    const { outfits = [], motions = [] } = run.changed || {};
    const looked = !run.changed ? "" : `<p class="note check-changed">${esc([motions.length ? `바뀐 모션 ${motions.length}개는 모든 옷에서 봤습니다: ${few(motions, (m) => m)}.` : "",
      outfits.length ? `바뀐 옷 ${outfits.length}벌은 모든 모션에서 봤습니다: ${few(outfits, (i) => itemName(...i.split("/")))}.` : ""].filter(Boolean).join(" ") || (run.finished ? "지난 점검 뒤로 바뀐 모션과 옷이 없습니다." : ""))}</p>`;
    const beside = run.before?.at ? `<p class="note check-before">모션 전후 비교는 ${esc(shortDay(run.before.at))}의 그림(${esc(run.before.title)})과 비교했습니다. 달라진 것이 모두 문제는 아닙니다.</p>` : "";
    $("check-issues").innerHTML = looked + beside + (shown.length ? byOutfit.map(line).join("") : `<p class="note">${checkFilter.slots.size || checkFilter.items.size ? "고른 부위·의상에 문제가 없습니다"
      : !Object.keys(run.groups).some(checkKnown) ? "이 기록에는 지금 점검 항목의 결과가 없습니다" : `${checkFilter.show === "ignored" ? "숨긴 문제" : SHOWS[checkFilter.show][0]}: 없습니다`}</p>`);
    $("check-issues").querySelectorAll(".check-fold").forEach((el) => {
      const fold = checkFolds[el.dataset.key];
      el.querySelector("summary").onclick = (e) => { e.preventDefault(); fold.open = !el.open; renderCheckIssues(); document.querySelector(`.check-fold[data-key="${CSS.escape(el.dataset.key)}"] summary`)?.focus({ preventScroll: true }); };
      if (el.querySelector(".more")) el.querySelector(".more").onclick = () => { fold.shown += FOLD_SHOWN; renderCheckIssues(); };
    });
    $("check-issues").querySelectorAll(".check-issue").forEach((card) => {
      const it = run.issues.find((i) => i.id === card.dataset.id);
      card.querySelector(".open")?.addEventListener("click", () => openIssue(it));
      card.querySelector(".memo")?.addEventListener("click", () => openIssue(it, true));
      card.querySelector(".keep-base")?.addEventListener("click", () => saveBase(run, it.id));
      if (card.querySelector(".dismiss")) card.querySelector(".dismiss").onclick = async () => {
        // hidden with why (optional): kept in the checklist, shown when the same case comes back
        const note = it.ignored ? "" : await askText("문제가 아닌 이유 (비워 둬도 됩니다)", it.hiddenBefore?.note || "");
        if (note === null) return;  // (cancelled)
        try {
          await fetchJson("api/check-ignores", { method: "PUT", headers: { "Content-Type": "application/json" },
                                                 body: JSON.stringify({ id: it.id, ignored: !it.ignored, note, run: run.id }) });
          it.ignored = !it.ignored;
          if (it.ignored) it.hiddenBefore = null;
          renderCheckIssues();
        } catch (e) { toast("저장하지 못했습니다: " + e.message); }
      };
    });
  }
  async function saveBase(run, id) {  // (id null: every open one)
    try {
      const { saved } = await fetchJson("api/check-base", { method: "PUT", headers: { "Content-Type": "application/json" },
                                                            body: JSON.stringify({ run: run.id, ...(id ? { id } : {}) }) });
      toast(`${saved}벌의 그림을 기준으로 저장했습니다`);
      await renderCheckTab();
    } catch (e) { toast("저장하지 못했습니다: " + e.message); }
  }
  // a check-all job followed to its end: the bar item by item (the job's "fraction"), the last lines it logged, each
  // group's issues shown as it is done. Started here, or found going when the tab is opened (a page opened again).
  let checkFollowing = null;
  async function followCheck(jobId) {
    if (checkFollowing === jobId) return;
    checkFollowing = jobId;
    const btn = $("btn-check-all"), box = $("check-progress");
    btn.disabled = true;
    box.hidden = false; box.classList.remove("failed");
    noteBox("check-fail", "");
    try {
      let shownGroups = -1, logged = null, run = null;
      for (;;) {
        const now = await fetchJson(`api/jobs/${jobId}`);
        if (now.run && now.done !== shownGroups && mode === "check") {  // a group done: its issues shown already
          shownGroups = now.done;
          renderCheckTab(now.run);
        }
        const share = now.fraction ?? (now.total ? now.done / now.total : 0);
        $("check-bar").style.width = (now.state === "done" ? 100 : Math.round(share * 100)) + "%";
        $("check-msg").textContent = { queued: "대기 중(다른 작업 뒤)", running: "점검 중", done: "완료", failed: "실패" }[now.state] +
          (now.state === "running" ? ` ${Math.round(share * 100)}%` : "") + ` · ${now.message}`;
        const lines = now.log || [];
        if (lines.at(-1) !== logged) {  // the newest at the bottom, scrolled to it (the server keeps the last 200)
          logged = lines.at(-1);
          const log = $("check-log");
          log.textContent = lines.slice(-40).join("\n");
          log.scrollTop = log.scrollHeight;
        }
        if (now.state === "done") { run = now.result.run; break; }
        if (now.state === "failed") { box.classList.add("failed"); throw new Error(now.message); }
        await new Promise((r) => setTimeout(r, 1500));
      }
      checkFilter = { group: null, show: "open", slots: new Set(), items: new Set() };
      if (mode === "check") await renderCheckTab(run); else checkRun = null;
      toast("전체 점검이 끝났습니다");
      window.studioCheckAllDone = (window.studioCheckAllDone || 0) + 1;  // tests/viewer_check_all.js
    } catch (e) {
      noteBox("check-fail", "점검하지 못했습니다: " + e.message);
    } finally { btn.disabled = false; checkFollowing = null; }
  }
  async function followGoingCheck() {  // a check-all this server is running: followed as if started here
    if (checkFollowing) return;
    let listed;
    try { listed = await fetchJson("api/jobs"); } catch { return; }
    const going = listed.find((j) => j.action === "checkall" && (j.state === "queued" || j.state === "running"));
    if (going) followCheck(going.id);
  }
  $("btn-check-all").onclick = async () => {
    checkMenuShow(false);
    const groups = [...document.querySelectorAll(".check-group:checked")].map((b) => b.value);
    if (!groups.length) { toast("점검할 것을 고르세요"); return; }
    try {
      const job = await fetchJson("api/check-runs", { method: "POST", headers: { "Content-Type": "application/json" },
                                                     body: JSON.stringify({ groups, ...Object.fromEntries(["quick", "types", "changed"].map((k) => [k, $("check-size").value === k])), ...(groups.includes("diff") && $("check-before").value ? { before: $("check-before").value } : {}) }) });
      followCheck(job.id);
    } catch (e) { noteBox("check-fail", "점검하지 못했습니다: " + e.message); }
  };
