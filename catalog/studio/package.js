// Avatar Studio (출시: the motions picked exported of every item, and the engine built for iOS and Android).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // ---------------------------------------------------------------- 출시 tab: 엔진 빌드
  // (tools/engine_package.py as a job, POST api/engine-package): the engine built for iOS and Android and collected
  // into one folder; the bar a step at a time (item by item within the bundle), the builds' last lines under it
  const PACKAGE_PLATFORMS = { ios: "iOS", android: "Android" };
  const megabytes = (bytes) => bytes >= 1e6 ? (bytes / 1e6).toFixed(1) + " MB" : Math.max(1, Math.round(bytes / 1e3)) + " KB";
  // 엔진 빌드 is shown only when the server was started for it (window.AVATAR_ENGINE_BUILD, app-mode.js: ./studio.sh
  // --engine-build or AVATAR_ENGINE_BUILD=1 in .env.local; never in the app); else the tab is 모든 아이템으로 내보내기 alone
  const ENGINE_BUILD = window.AVATAR_ENGINE_BUILD === true;
  // the files the engine is compared with in its tests: said while they are older than their sources, or not made on this Mac
  async function renderEngineReferences() {
    let engine;
    try { ({ engine } = await fetchJson("api/rig/reflect")); } catch { return; }  // (not known: as it was)
    const { checked, changed } = engine, box = $("package-references");
    box.hidden = checked && !changed.length;
    box.innerHTML = `<b>엔진 기준 파일을 다시 만들어야 합니다.</b> ${checked
      ? `기준 파일을 만든 뒤 바뀐 원본 ${changed.length}개: ${changed.slice(0, 8).map(esc).join(", ")}${changed.length > 8 ? ` 외 ${changed.length - 8}개` : ""}.`
      : "기준 파일(<code>engine/fixtures/out/sources.json</code>)이 이 맥에 없습니다."}
      개발자가 터미널에서 <code>engine/scripts/fixtures.sh</code> → <code>cd engine &amp;&amp; cargo test</code>로 다시 만들어 엔진과 어긋나지 않았는지 봅니다(기준 파일은 git에서 빠져 있어 맥마다 만듭니다).`;
  }
  // 모든 아이템으로 내보내기: the motions picked, a card each as on the 모션 tab, of every item: as Lotties or as the engine's
  // data (a job: POST api/item-lottie, kind lottie or data). 운동 · 춤 and 시험 샘플 are for the 리깅 테스트 and the checks
  const RELEASE_GROUPS = ["내가 만든 모션", "동작", "감정"];
  const RELEASE_SAYS = { itemlottie: "Lottie", itemdata: "데이터" };  // (the job's action -> what it makes)
  const itemLottiePicked = new Map();  // name -> label
  const motionPictures = new Map();  // name -> the picture the 모션 tab's page drew of it, on the avatar 편집 has on
  let itemLottieGoing = false;
  window.addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.data?.type !== "rig-test:picture" || e.source !== $("motionv2-frame").contentWindow) return;
    const { motion, picture } = e.data, was = motionPictures.get(motion);
    motionPictures.set(motion, URL.createObjectURL(picture));
    showMotionPicture(document.querySelector(`#item-lottie-motions button[data-motion="${CSS.escape(motion)}"]`));
    if (was) URL.revokeObjectURL(was);
  });
  function showMotionPicture(card) {
    const src = card && motionPictures.get(card.dataset.motion);
    if (src) card.querySelector("span").innerHTML = `<img alt="" src="${src}">`;
  }
  function releasePick(open) { $("release-list").hidden = !open; $("btn-release-pick").setAttribute("aria-expanded", String(open)); }
  function updateItemLottie() {
    const names = [...itemLottiePicked.values()], n = names.length;
    $("item-lottie-count").textContent = !n ? "내보낼 모션을 고르세요" : n === 1 ? names[0] : `모션 ${n}개 · ${names.join(", ")}`;
    $("btn-release-pick").disabled = !n || itemLottieGoing;
    if ($("btn-release-pick").disabled) releasePick(false);
    if (!itemLottieGoing) $("btn-release-pick").textContent = "내보내기 ▾";
  }
  async function renderItemLottie() {
    const box = $("item-lottie-motions");
    if (!box.firstChild) box.textContent = "모션 목록을 읽는 중…";
    let motions;
    try { motions = (await fetchJson("api/item-lottie")).filter((m) => RELEASE_GROUPS.includes(m.group)); } catch (e) { box.textContent = e.message; return; }
    for (const name of itemLottiePicked.keys()) if (!motions.some((m) => m.name === name)) itemLottiePicked.delete(name);
    box.innerHTML = RELEASE_GROUPS.map((group) => {
      const list = motions.filter((m) => m.group === group);
      return list.length ? `<h4 class="motion-group">${group}</h4><div class="release-tiles">${list.map((m) =>
        `<button type="button" data-motion="${esc(m.name)}" title="${esc(m.label)}" aria-pressed="${itemLottiePicked.has(m.name)}"><span></span><b>${esc(m.label)}</b></button>`).join("")}</div>` : "";
    }).join("");
    box.querySelectorAll("button").forEach((b) => {
      showMotionPicture(b);
      b.onclick = () => {
        const name = b.dataset.motion, on = !itemLottiePicked.has(name);
        on ? itemLottiePicked.set(name, b.title) : itemLottiePicked.delete(name);
        b.setAttribute("aria-pressed", String(on));
        updateItemLottie();
      };
    });
    updateItemLottie();
  }
  async function followItemLottie(job) {
    const what = RELEASE_SAYS[job.action];
    itemLottieGoing = true;
    updateItemLottie();
    try {
      while (job.state !== "done") {
        if (job.state === "failed") throw new Error((job.message || "").replace(/^실패: /, ""));
        $("btn-release-pick").textContent = `${what} 내보내는 중 · ${job.message || "대기 중"}`;
        await new Promise((r) => setTimeout(r, 1000));
        job = await fetchJson(`api/jobs/${job.id}`);
      }
      noteSaved(`아이템 ${job.result.items}개의 ${what}를 모션 ${job.result.motions}개로 내보냈습니다`, job.result.folder);
    } catch (e) {
      noteBox("item-lottie-note", `${what}를 내보내지 못했습니다: ${e.message}`);
    } finally {
      itemLottieGoing = false;
      updateItemLottie();
    }
  }
  $("btn-release-pick").onclick = () => releasePick($("release-list").hidden);
  document.addEventListener("click", (e) => { if (!e.target.closest(".release-pick")) releasePick(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("release-list").hidden) { releasePick(false); $("btn-release-pick").focus(); } });
  async function exportItems(kind) {
    const motions = [...itemLottiePicked.keys()];
    releasePick(false);
    if (kind === "lottie" && !confirm(`모션 ${motions.length}개를 모든 아이템의 Lottie로 내보낼까요?\n모션 하나에 몇 분 걸립니다. 그동안 다른 생성과 점검은 기다립니다.`)) return;
    noteBox("item-lottie-note", "");
    try {
      followItemLottie(await fetchJson("api/item-lottie", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ motions, kind }) }));
    } catch (e) { noteBox("item-lottie-note", `내보내지 못했습니다: ${e.message}`); }
  }
  $("btn-item-lottie").onclick = () => exportItems("lottie");
  $("btn-item-data").onclick = () => exportItems("data");
  async function followGoingItemLottie() {  // (one going when the page is opened again)
    if (itemLottieGoing) return;
    const going = (await fetchJson("api/jobs").catch(() => [])).find((j) => RELEASE_SAYS[j.action] && (j.state === "queued" || j.state === "running"));
    if (going && !itemLottieGoing) followItemLottie(going);
  }
  async function renderPackageTab() {
    $("package-offline").hidden = SERVER;
    $("release-engine").hidden = !ENGINE_BUILD;
    if (!SERVER) return;
    renderItemLottie(); followGoingItemLottie();
    if (!ENGINE_BUILD) return;
    renderEngineReferences();
    followGoingPackage();
    let made;
    try { made = await fetchJson("api/engine-package"); } catch (e) { noteBox("package-fail", "패키지를 읽지 못했습니다: " + e.message); return; }
    $("package-path").textContent = made.path;
    // the designer motions tagged 릴리즈 on the 모션 tab (the bundle holds them)
    const released = made.released || [];
    $("package-user-motions").textContent = (released.length
      ? `엔진에 넣을 디자이너 모션 ${released.length}개: ${released.map((m) => m.label).join(", ")}`
      : "엔진에 넣을 디자이너 모션이 없습니다. 모션 탭에서 「출시에 넣기」를 누르세요");
    const when = (t) => new Date(t * 1000).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
    const took = (s) => s >= 60 ? `${Math.floor(s / 60)}분 ${s % 60}초` : `${s}초`;
    $("package-result").innerHTML = Object.keys(PACKAGE_PLATFORMS).filter((p) => made.platforms[p]).map((p) => {
      const m = made.platforms[p];
      const about = [when(m.at), m.commit && `커밋 ${m.commit}`, `아이템 ${m.items}개`,
                     m.userMotions && `디자이너 모션 ${m.userMotions.length}개`, took(m.seconds),
                     m.model && (m.modelFile ? "연기 모델 사용(파일 포함)" : "연기 모델 사용(모델 파일은 앱에서 따로)")].filter(Boolean);
      return `<section class="package-platform"><h3>${PACKAGE_PLATFORMS[p]}</h3><div class="note" style="margin:0">${esc(about.join(" · "))}</div>
        <table>${m.files.map((f) => `<tr><td>${esc(p + "/" + f.path)}</td><td>${megabytes(f.bytes)}</td></tr>`).join("")}</table></section>`;
    }).join("") || `<div class="note">아직 만든 패키지가 없습니다.</div>`;
  }
  // a package job followed to its end. Started here, or found going when the tab is opened (a page opened again).
  let packageFollowing = null;
  async function followPackage(jobId) {
    if (packageFollowing === jobId) return;
    packageFollowing = jobId;
    const btn = $("btn-package"), box = $("package-progress");
    btn.disabled = true;
    box.hidden = false; box.classList.remove("failed");
    noteBox("package-fail", "");
    try {
      let logged = null;
      for (;;) {
        const now = await fetchJson(`api/jobs/${jobId}`);
        const pct = now.state === "done" ? 100 : Math.round((now.fraction ?? 0) * 100);
        $("package-bar").style.width = pct + "%";
        const step = now.state === "running" && now.step ? ` · ${Math.min(now.done + 1, now.total)}/${now.total} ${now.step}` : "";
        $("package-msg").textContent = { queued: "대기 중(다른 작업 뒤)", running: `빌드 중 ${pct}%`, done: "완료", failed: "실패" }[now.state] +
          step + (now.message !== now.step ? ` · ${now.message}` : "");
        const lines = now.log || [];
        if (lines.at(-1) !== logged) {  // the newest at the bottom, scrolled to it (the server keeps the last 200)
          logged = lines.at(-1);
          const log = $("package-log");
          log.textContent = lines.slice(-40).join("\n");
          log.scrollTop = log.scrollHeight;
        }
        if (now.state === "done") break;
        if (now.state === "failed") { box.classList.add("failed"); throw new Error(now.message); }
        await new Promise((r) => setTimeout(r, 1000));
      }
      toast("엔진을 빌드했습니다");
    } catch (e) {
      noteBox("package-fail", "엔진을 빌드하지 못했습니다: " + e.message);
    } finally {
      btn.disabled = false; packageFollowing = null;
      if (mode === "package") renderPackageTab();
    }
  }
  async function followGoingPackage() {  // a package this server is building: followed as if started here
    if (packageFollowing) return;
    let listed;
    try { listed = await fetchJson("api/jobs"); } catch { return; }
    const going = listed.find((j) => j.action === "package" && (j.state === "queued" || j.state === "running"));
    if (going) followPackage(going.id);
  }
  // the acting model is iOS's, and its file goes with the model (ticked with it: the model runs only with both; unticked
  // for an app that brings the file itself): a box is off and unticked without the one over it
  function packageModelBoxes(modelChanged) {
    const model = $("package-model"), file = $("package-model-file");
    model.disabled = !$("package-ios").checked;
    if (model.disabled) model.checked = false;
    file.disabled = !model.checked;
    if (file.disabled) file.checked = false;
    else if (modelChanged) file.checked = true;
  }
  $("package-ios").onchange = () => packageModelBoxes(false);
  $("package-model").onchange = () => packageModelBoxes(true);
  $("btn-package").onclick = async () => {
    const platforms = Object.keys(PACKAGE_PLATFORMS).filter((p) => $(`package-${p}`).checked);
    if (!platforms.length) { toast("만들 플랫폼을 고르세요"); return; }
    try {
      const job = await fetchJson("api/engine-package", { method: "POST", headers: { "Content-Type": "application/json" },
                                                         body: JSON.stringify({ platforms, model: $("package-model").checked,
                                                                                modelFile: $("package-model-file").checked }) });
      followPackage(job.id);
    } catch (e) { noteBox("package-fail", "엔진 빌드를 시작하지 못했습니다: " + e.message); }
  };
