// Avatar Studio (the 점검 tab; the 모션 page has a check of its own: pose_rig_lab/motion_check.js).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // ---------------------------------------------------------------- 점검 tab: every check at once
  // (tools/check_all.py as a job, POST api/check-runs): the motions, the outfits' outlines and joins in the poses; each run
  // kept, its issues new or not against the last, dismissible
  // (as the 점검 항목 list says them; the logs and docs/check-checklist.md keep check_all.py's names)
  const CHECK_GROUPS = { move: "모션 움직임", outline: "옷 외곽선", combo: "옷 사이 틈", same: "레퍼런스와 비교" };
  const CHECK_ORDER = Object.keys(CHECK_GROUPS);  // (as the rows)
  const ALL_KINDS = { pop: "깜빡임", jump: "급변", rest: "시작·끝 자세", speed: "관절이 튐", swap: "앞뒤가 튐", hand: "숨은 손이 보임", foot: "발이 들뜸", ankle: "발목 길이가 바뀜", shape: "모양이 튐", clasp: "두 손이 겹침", hat: "손이 모자 뒤로 감", hat_wide: "모자가 기준보다 넓음", hat_low: "모자가 팔꿈치를 가림", kink: "꺾임", step: "턱", gap: "틈", speck: "조각", facet: "각진 곡선", apart: "끊김", seam: "맨살 선", inner: "안쪽 꺾임", lost: "무늬 빠짐", skin: "피부 비침", legslit: "맨다리 틈", waist_gap: "허리 틈", shoe_gap: "신발 틈", top_out: "상의 조각", bottom_out: "하의 조각", shoe_out: "신발 조각", skin_out: "살 조각", belly_out: "배 위 하의", arm_out: "팔 비침", side_step: "옆선 턱", changed: "기준과 다름", nobase: "기준 없음" };
  const FOLD_SHOWN = 20;  // a group's cards at first and with each 더 보기; a group of more starts folded
  let checkFolds = { run: null };  // {run, <group>: {open, shown}}: as left, until another run is shown
  const ALSO_SHOWN = 12;  // (a combination's: hundreds)
  let checkRuns = [], checkRun = null, checkFilter = { group: null, show: "open", slots: new Set(), items: new Set() };
  const checkKnown = (g) => g in CHECK_GROUPS;  // (a run kept from before may hold parts v1's groups: left out)
  function showCheckRows() {
    const all = [...document.querySelectorAll(".check-group")], on = all.filter((b) => b.checked).length;
    $("btn-check-menu").textContent = `점검 항목 ${on === all.length ? "전체" : on ? `${on}개` : "없음"}`;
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
      const text = [r.kept ? `★ ${r.kept.name || "보관"}` : "", when(r.started), r.quick ? "빠른 점검" : r.types ? "대표 점검" : "전체 점검",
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
      const open = (run.issues || []).filter((i) => !i.ignored).length;
      const offered = `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}_${two(d.getHours())}-${two(d.getMinutes())}-${two(d.getSeconds())}` +
        `_${run.quick ? "빠른점검" : run.types ? "대표점검" : "전체점검"}_문제${open}`;
      name = prompt("보관할 이름", offered);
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
  const issueOne = (it) => ["move", "outline", "same"].includes(it.group) && it.target.includes("/");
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
    const shows = [["open", "열린 문제"], ["new", "새로 생긴 것"], ["ignored", "숨긴 것"]];
    $("check-filter").replaceChildren(...shows.map(([k, text]) => button(text, checkFilter.show === k, () => {
      checkFilter.show = k; renderCheckIssues();
    })));
    // 확인된 그림: every open one's pictures kept as right at once
    const toKeep = issues.filter((i) => i.group === "same" && !i.ignored);
    $("btn-check-base-all").hidden = !run?.finished || !toKeep.length || checkFilter.group !== "same";
    $("btn-check-base-all").onclick = async () => {
      if (confirm(`v2 옷 ${toKeep.length}벌의 지금 그림을 모두 기준으로 저장합니다. 전에 저장한 기준은 바뀝니다.`)) saveBase(run, null);
    };
    if (!run) { $("check-sum").innerHTML = ""; $("check-issues").innerHTML = ""; $("check-parts").innerHTML = ""; $("check-outfits").innerHTML = ""; return; }
    const open = issues.filter((i) => !i.ignored);
    $("check-sum").replaceChildren(
      button(`전체`, !checkFilter.group, () => { checkFilter.group = null; renderCheckIssues(); }),
      ...Object.entries(run.groups).filter(([g]) => checkKnown(g)).sort(([a], [b]) => CHECK_ORDER.indexOf(a) - CHECK_ORDER.indexOf(b)).map(([g, info]) => {
        const n = open.filter((i) => i.group === g).length, fresh = open.filter((i) => i.group === g && i.new).length;
        const b = button("", checkFilter.group === g, () => { checkFilter.group = g; renderCheckIssues(); });
        b.classList.toggle("bad", n > 0);
        b.innerHTML = `${CHECK_GROUPS[g]} <span class="note" style="margin:0">${info.checked}개 점검</span><span class="n">${n ? `⚠ ${n}` : "✓"}</span>` +
          (fresh ? ` <span class="note" style="margin:0;color:var(--danger)">새 ${fresh}</span>` : "");
        return b;
      }),
      ...(run.failed?.length ? [Object.assign(document.createElement("span"), { className: "note",
        textContent: `실패 ${run.failed.length}개: ${run.failed.slice(0, 3).map((f) => f.target).join(", ")}${run.failed.length > 3 ? " …" : ""}` })] : []));
    // against the checklist (docs/check-checklist.md): a case once fixed back first, one hidden before last (faded)
    // (모션 v2's: what must be mended before what a person should look at)
    const rank = (i) => (i.fixedBefore ? 0 : i.hiddenBefore ? 3 : i.level === "look" ? 2 : 1);
    const base = issues.filter((i) => (!checkFilter.group || i.group === checkFilter.group) &&
      (checkFilter.show === "ignored" ? i.ignored : !i.ignored && (checkFilter.show !== "new" || i.new)));
    renderPartFilter(base);
    const shown = partFilter(base).sort((a, b) => rank(a) - rank(b));
    const day = (t) => new Date(t * 1000).toLocaleDateString("ko-KR", { month: "numeric", day: "numeric" });
    if (checkFolds.run !== run.id) checkFolds = { run: run.id };
    const card = (it) => {
      const where = it.mode === "move" ? `${it.label} · ${it.frame}프레임${it.kind.startsWith("hat_") ? "" : " (왼쪽이 바로 앞 프레임)"}` : it.mode === "pose" ? `리깅 테스트 · ${poseLabel(it.pose)} 포즈` : "";
      const one = issueOne(it), parts = issueParts(it);
      const thumbs = parts.map(([s, i]) => {
        const src = THUMBS[`${s}/${i}`];
        return src ? `<img src="${esc(src)}" alt="" title="${esc(itemName(s, i))}" loading="lazy">` : "";
      }).join("");
      const named = (i) => (one ? itemName(...i.target.split("/")) : i.items ? i.items.map((x) => itemName(...x.split("/"))).join(" · ") : i.target);
      const name = named(it);
      // (the outline's: one outfit at the same place in other poses)
      const alsoName = (a) => (it.mode === "pose" && !it.items ? `${poseLabel(a.pose)} 포즈` : named(a));
      // the same problem on other targets (check_all.fold): listed under the one shown
      const also = it.also?.length ? `<div class="where">같은 문제: ${it.also.slice(0, ALSO_SHOWN).map((a) =>
        `<span title="${esc(a.message)}">${esc(alsoName(a))}</span>`).join(", ")}${it.also.length > ALSO_SHOWN ? ` 외 ${it.also.length - ALSO_SHOWN}곳` : ""}</div>` : "";
      return `<div class="check-issue${it.ignored || it.hiddenBefore ? " ignored" : ""}${one ? "" : " combo"}" data-id="${esc(it.id)}">` +
        `<div class="part">${thumbs || `<div class="none">미리보기 없음</div>`}</div>` +
        `<div class="what"><div class="tags">` +
        (it.fixedBefore ? `<span class="new" title="${esc(`${it.fixedBefore.date} 고침: ${it.fixedBefore.fix}`)}">전에 고친 문제가 다시 생김</span>` : "") +
        (it.hiddenBefore ? `<span class="was">이전에 숨김 · ${esc(day(it.hiddenBefore.at))}${it.hiddenBefore.note ? ` · ${esc(it.hiddenBefore.note)}` : ""}</span>` : "") +
        `${it.new ? `<span class="new">새로 생김</span>` : ""}<span>${esc(CHECK_GROUPS[it.group])}</span>` +
        (it.level ? `<span${it.level === "fix" ? ` class="new"` : ""}>${it.level === "fix" ? "꼭 고칠 것" : "눈으로 볼 것"}</span>` : "") +
        `<span>${esc(ALL_KINDS[it.kind] || it.kind)}</span>${it.also?.length ? `<span>같은 문제 ${it.also.length + 1}곳</span>` : ""}</div>` +
        `<div><b>${esc(name)}</b></div><div>${esc(it.message)}</div><div class="where">${esc(where)}</div>${also}` +
        `<div class="acts">` +
        (it.group !== "same" ? `<button type="button" class="dismiss">${it.ignored ? "다시 보이기" : "문제 아님 (숨기기)"}</button>` :
          it.approved ? `<span class="note" style="margin:0">기준으로 저장함</span>` : run.finished ? `<button type="button" class="keep-base">기준으로 저장</button>` : "") + `</div></div>` +
        (it.image ? `<a class="shot" href="check-runs/${esc(run.id)}/${esc(it.image)}" target="_blank" title="크게 보기">` +
          `<img src="check-runs/${esc(run.id)}/${esc(it.image)}" alt="" loading="lazy"></a>` : "") + `</div>`;
    };
    $("check-issues").innerHTML = shown.length ? CHECK_ORDER.map((g) => {
      const list = shown.filter((it) => it.group === g);
      if (!list.length) return "";
      // (one that came back after it was fixed is not left folded away)
      const fold = checkFolds[g] ||= { open: list.length <= FOLD_SHOWN || list.some((it) => it.fixedBefore), shown: FOLD_SHOWN };
      const left = list.length - fold.shown;
      return `<details class="check-fold" data-group="${g}"${fold.open || checkFilter.group === g ? " open" : ""}><summary>${CHECK_GROUPS[g]} <span class="n">${list.length}</span></summary><div>` +
        list.slice(0, fold.shown).map(card).join("") +
        (left > 0 ? `<button type="button" class="more">더 보기 (남은 ${left}개)</button>` : "") + `</div></details>`;
    }).join("") : `<p class="note">${checkFilter.slots.size || checkFilter.items.size ? "고른 부위·의상에 문제가 없습니다" : checkFilter.show === "ignored" ? "숨긴 문제가 없습니다" : Object.keys(run.groups).some(checkKnown) ? "문제가 없습니다" : "이 기록에는 지금 점검 항목의 결과가 없습니다"}</p>`;
    $("check-issues").querySelectorAll(".check-fold").forEach((el) => {
      const fold = checkFolds[el.dataset.group];
      el.querySelector("summary").onclick = () => { fold.open = !el.open; };
      if (el.querySelector(".more")) el.querySelector(".more").onclick = () => { fold.open = true; fold.shown += FOLD_SHOWN; renderCheckIssues(); };
    });
    $("check-issues").querySelectorAll(".check-issue").forEach((card) => {
      const it = run.issues.find((i) => i.id === card.dataset.id);
      card.querySelector(".keep-base")?.addEventListener("click", () => saveBase(run, it.id));
      if (card.querySelector(".dismiss")) card.querySelector(".dismiss").onclick = async () => {
        // hidden with why (optional): kept in the checklist, shown when the same case comes back
        const note = it.ignored ? "" : prompt("문제가 아닌 이유 (비워 둬도 됩니다)", it.hiddenBefore?.note || "");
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
                                                     body: JSON.stringify({ groups, quick: $("check-size").value === "quick", types: $("check-size").value === "types" }) });
      followCheck(job.id);
    } catch (e) { noteBox("check-fail", "점검하지 못했습니다: " + e.message); }
  };
